#!/bin/bash
# devin-pr-review-run.sh <repo-root> <head-sha> <pr-url|-> <out-dir> [--base <ref>] [--decided <file>]
#
# devin-pr-review-dispatch.sh からバックグラウンド起動され、Devin CLI で PR を読み取り専用レビューする。
# 結果は out-dir/devin.md に保存し、.unread マーカーを置く。push-review-inject.sh が次のプロンプトで拾う。
#
# 手動実行（PR を作らないドライランや、判断済み事項を足した再レビュー）:
#   devin-pr-review-run.sh "$(git rev-parse --show-toplevel)" "$(git rev-parse HEAD)" - /tmp/out --base origin/main
#   devin-pr-review-run.sh <root> <head> <pr-url> <out-dir> --decided ./decided.md
#
# 安全設計:
#   - devin は devin-readonly 経由で動かす（--sandbox + Write 拒否）。exec は自動承認され、書き込みは OS レベルで拒否される
#   - diff は事前に out-dir へ書き出して渡す。Devin が git diff を組み立て直す手間と、base の取り違えを避けるため
#   - 作業ツリーにも .git にも書き込まない（fetch もしない。origin/<base> は手元の値を使う）
#   - prompt・diff・Devin が読んだファイルは Cognition のサーバーへ送られる

set -uo pipefail

ROOT=$1
HEAD_SHA=$2
PR_URL=$3
OUT=$4
shift 4

BASE_ARG=""
DECIDED_FILE=""
while [ $# -gt 0 ]; do
  case "$1" in
    --base) BASE_ARG=$2; shift 2 ;;
    --decided) DECIDED_FILE=$2; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

export DEVIN_PR_REVIEW_RUNNING=1
export PUSH_REVIEW_RUNNING=1

BIN_DIR="$(cd "$(dirname "$0")" && pwd)"
TEMPLATE="$BIN_DIR/lib/devin-pr-review-prompt.md"
TIMEOUT=${DEVIN_PR_REVIEW_TIMEOUT:-1200}
# これを超える diff は prompt に埋め込まず、ファイルパスだけを渡す
INLINE_LIMIT=${DEVIN_PR_REVIEW_INLINE_LIMIT:-60000}

mkdir -p "$OUT" || exit 1
printf '%s\n' "$ROOT" > "$OUT/repo"
# 失敗時も inject が Devin の結果として扱えるよう、kind だけ先に書いておく（base は後で上書き）
write_meta() {
  jq -n --arg repo "$ROOT" --arg pr "$PR_URL" --arg head "$HEAD_SHA" \
    --arg branch "${BASE_REF:-}" --arg base "${BASE_SHA:-}" --arg started "$(date -Iseconds)" \
    '{kind:"devin-pr", repo:$repo, pr:$pr, branch:$branch, base:$base, head:$head, started:$started}' \
    > "$OUT/meta.json"
}
write_meta

finish() {
  touch "$OUT/.unread"
  if command -v terminal-notifier >/dev/null 2>&1; then
    terminal-notifier -title "Devin PR review" -message "$(basename "$ROOT") $1" \
      -activate com.mitchellh.ghostty 2>/dev/null
  fi
}

fail() {
  printf '(Devin レビューを実行できませんでした: %s。PR 作成には影響ありません。詳細: %s)\n' "$1" "$OUT/run.log" > "$OUT/devin.md"
  echo "failed: $1" >&2
  finish "失敗: $1"
  exit 1
}

# アカウントの使い分け（認証の XDG_DATA_HOME と設定）をこのリポジトリに合わせる
. "$BIN_DIR/lib/devin-profile.sh"
devin_profile_apply "$ROOT"
rc=$?
[ "$rc" -eq 0 ] || fail "$(devin_profile_error "$rc")"

DEVIN=$(command -v devin 2>/dev/null || true)
[ -n "$DEVIN" ] || { [ -x "$HOME/.local/bin/devin" ] && DEVIN="$HOME/.local/bin/devin"; }
[ -n "$DEVIN" ] || fail "devin コマンドが見つからない"
"$DEVIN" auth status 2>/dev/null | grep -q '^Logged in' || fail "devin が未ログイン（devin auth login が必要）"
command -v python3 >/dev/null 2>&1 || fail "python3 が見つからない"

cd "$ROOT" || fail "リポジトリ $ROOT に移動できない"

# --- PR 情報（base ブランチ・タイトル・本文） ---
TITLE="(ドライラン)"
printf '(PR 本文なし)\n' > "$OUT/pr-body.md"
if [ "$PR_URL" != "-" ]; then
  if PR_JSON=$(gh pr view "$PR_URL" --json baseRefName,title,body 2>"$OUT/gh.err"); then
    [ -n "$BASE_ARG" ] || BASE_ARG=$(printf '%s' "$PR_JSON" | jq -r '.baseRefName // empty')
    TITLE=$(printf '%s' "$PR_JSON" | jq -r '.title // ""')
    printf '%s' "$PR_JSON" | jq -r '.body // ""' > "$OUT/pr-body.md"
  fi
fi
[ -n "$BASE_ARG" ] || fail "base ブランチを特定できない（gh pr view の失敗: $OUT/gh.err）"

BASE_REF=""
for ref in "origin/$BASE_ARG" "$BASE_ARG"; do
  if git rev-parse --verify --quiet "$ref^{commit}" >/dev/null; then
    BASE_REF=$ref
    break
  fi
done
[ -n "$BASE_REF" ] || fail "base ref $BASE_ARG が手元に無い"
BASE_SHA=$(git rev-parse "$BASE_REF")

write_meta

git diff "$BASE_REF...$HEAD_SHA" > "$OUT/pr.diff" || fail "git diff に失敗"
[ -s "$OUT/pr.diff" ] || fail "$BASE_REF...${HEAD_SHA:0:7} に差分が無い"
git diff --stat "$BASE_REF...$HEAD_SHA" > "$OUT/pr.stat"

# --- prompt の組み立て ---
# 差し込む値は任意のテキストなので、sed ではなく python で置換する
OUT="$OUT" ROOT="$ROOT" PR_URL="$PR_URL" TITLE="$TITLE" BASE_REF="$BASE_REF" HEAD_SHA="$HEAD_SHA" \
  DECIDED_FILE="$DECIDED_FILE" INLINE_LIMIT="$INLINE_LIMIT" \
  python3 - "$TEMPLATE" "$OUT/prompt.md" <<'PY' || fail "prompt の組み立てに失敗"
import os, sys
tmpl_path, out_path = sys.argv[1], sys.argv[2]
env = os.environ
def read(path, default):
    if not path:
        return default
    try:
        text = open(path, encoding="utf-8", errors="replace").read().strip()
        return text or default
    except OSError:
        return default
diff_path = os.path.join(env["OUT"], "pr.diff")
diff = read(diff_path, "")
inline = len(diff) <= int(env["INLINE_LIMIT"])
values = {
    "REPO": os.path.basename(env["ROOT"]),
    "PR_URL": env["PR_URL"] if env["PR_URL"] != "-" else "(ドライラン。PR は未作成)",
    "TITLE": env["TITLE"],
    "BASE": env["BASE_REF"],
    "HEAD": env["HEAD_SHA"][:12],
    "DIFF_FILE": diff_path + ("（全文を末尾の「diff 全文」にも埋め込んである）" if inline else "（大きいため prompt には埋め込んでいない。read で分割して読む）"),
    "STAT": read(os.path.join(env["OUT"], "pr.stat"), "(取得できず)"),
    "BODY": read(os.path.join(env["OUT"], "pr-body.md"), "(PR 本文なし)"),
    "REPO_CONTEXT": read(os.path.join(env["ROOT"], ".claude", "devin-review.md"), "(なし)"),
    # devin-readonly は Claude Code の設定取り込みを止めているため、リポの CLAUDE.md はここで渡す
    "REPO_CLAUDE_MD": read(os.path.join(env["ROOT"], "CLAUDE.md"), "(なし)"),
    "DECIDED": read(env["DECIDED_FILE"], "(特になし)"),
}
text = open(tmpl_path, encoding="utf-8").read()
for key, value in values.items():
    text = text.replace("{{" + key + "}}", value)
if inline:
    text += "\n## diff 全文\n\n```diff\n" + diff + "\n```\n"
open(out_path, "w", encoding="utf-8").write(text)
PY

# --- Devin 実行（タイムアウト付き） ---
DEVIN_READONLY_CONFIG_OUT="$OUT/devin-config.json" "$BIN_DIR/devin-readonly" "$OUT/prompt.md" \
  --export "$OUT/devin.json" \
  > "$OUT/devin.raw.md" 2> "$OUT/devin.err" &
DEVIN_PID=$!
trap 'kill -TERM "$DEVIN_PID" 2>/dev/null; exit 143' TERM INT

elapsed=0
while kill -0 "$DEVIN_PID" 2>/dev/null; do
  if [ "$elapsed" -ge "$TIMEOUT" ]; then
    kill -TERM "$DEVIN_PID" 2>/dev/null
    fail "${TIMEOUT} 秒でタイムアウト"
  fi
  sleep 5
  elapsed=$((elapsed + 5))
done
wait "$DEVIN_PID"
RC=$?

REJECTED=$(grep -c 'rejected a tool call' "$OUT/devin.err" "$OUT/devin.raw.md" 2>/dev/null | awk -F: '{s+=$NF} END{print s+0}')
MODEL=$(jq -r '.agent.model_name // "不明"' "$OUT/devin.json" 2>/dev/null || echo 不明)
SESSION=$(jq -r '.session_id // ""' "$OUT/devin.json" 2>/dev/null || echo "")

# devin は拒否されたツール呼び出しで中断しても exit 0 で終わる。
# 本文が短い、または報告形式の目印（重大度 / 問題なし）が無いものは失敗として扱う
SIZE=$(wc -c < "$OUT/devin.raw.md" | tr -d ' ')
if [ "$RC" -ne 0 ] || [ "$SIZE" -lt 200 ] || ! grep -qE '重大度|問題なし' "$OUT/devin.raw.md"; then
  fail "レビュー本文が得られなかった（終了コード $RC、出力 ${SIZE} バイト、拒否されたツール呼び出し ${REJECTED} 件）"
fi

{
  printf '> Devin (%s) / %s / %s...%s / 拒否されたツール呼び出し %s 件 / session %s\n\n' \
    "$MODEL" "$PR_URL" "$BASE_REF" "${HEAD_SHA:0:7}" "$REJECTED" "${SESSION:-不明}"
  if [ "$REJECTED" -gt 0 ]; then
    printf '> 注意: ツール呼び出しが %s 件拒否された。拒否された調査の分だけレビューが不完全な可能性がある\n\n' "$REJECTED"
  fi
  cat "$OUT/devin.raw.md"
} > "$OUT/devin.md"

finish "完了 ${PR_URL##*/}"
exit 0
