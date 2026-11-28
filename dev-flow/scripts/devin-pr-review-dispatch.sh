#!/bin/bash
# devin-pr-review-dispatch.sh
# `gh pr create` の成功を検知し、Devin CLI による読み取り専用レビューを裏で起動する。
#
# 使用イベント: PostToolUse (matcher: Bash)
# 入力: JSON (stdin) - tool_input.command / tool_response.stdout / cwd を参照
# 出力: Claude への1行フィードバック（起動した旨）
#
# 発火条件:
#   - コマンドに `gh pr create` を含み、出力に PR の URL があること
#   - opt-out されていないこと（環境変数 DEVIN_PR_REVIEW=0 / リポジトリの .claude/no-devin-review）
#   - 同じ PR を二重にレビューしていないこと
#
# 終了コード:
#   0 = 起動した、または対象外
#   1 = 対象だが起動できなかった（非ブロック。stderr がユーザーに表示される）
#
# 設計上の注意:
#   - prompt と diff は Cognition のサーバーへ送られる。機密リポジトリでは opt-out する
#   - hook はブロッキングなので、起動だけして即 exit する（実処理は devin-pr-review-run.sh）
#   - 裏で起動したレビューやpush-review 内の claude から再帰しないよう環境変数で防ぐ

set -uo pipefail

# --- 再帰防止・opt-out ---
[ "${DEVIN_PR_REVIEW_RUNNING:-}" = "1" ] && exit 0
[ "${PUSH_REVIEW_RUNNING:-}" = "1" ] && exit 0
case "${DEVIN_PR_REVIEW:-}" in 0|off|false|no) exit 0 ;; esac

INPUT=$(cat)
if ! command -v jq >/dev/null 2>&1; then
  echo "[devin-pr-review] jq が無いため PR 作成の検知をスキップしました" >&2
  exit 1
fi

# --- gh pr create かどうか判定 ---
printf '%s' "$INPUT" \
  | jq -e '(.tool_input.command // "") | test("(^|[;&|(]\\s*)gh\\s+pr\\s+create(\\s|$)")' >/dev/null 2>&1 || exit 0

OUTPUT=$(printf '%s' "$INPUT" | jq -r '[.tool_response.stdout // "", .tool_response.stderr // ""] | join("\n")' 2>/dev/null)
PR_URL=$(printf '%s' "$OUTPUT" | grep -oE 'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/pull/[0-9]+' | tail -1)
# 失敗した gh pr create や run_in_background（出力なし）は対象外
[ -n "$PR_URL" ] || exit 0

# --- リポジトリの特定 ---
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')
# `git -C <dir>` 相当の `cd <dir> &&` を伴うコマンドは cwd が実際の場所とずれ得るので、
# PR の owner/repo と remote URL を突き合わせて取り違えを防ぐ
NWO=$(printf '%s' "$PR_URL" | sed -E 's#https://github\.com/([^/]+/[^/]+)/pull/[0-9]+#\1#')
# 引用符付き（"..." / '...'）と裸のパスの両方を拾い、外側の引用符を外す
CD_FILTER=$(cat <<'JQ'
(.tool_input.command // "")
| capture("(^|[;&|]\\s*)cd\\s+(?<d>\"[^\"]+\"|'[^']+'|[^ ;&|]+)\\s*&&") .d // empty
| if test("^[\"']") then .[1:-1] else . end
JQ
)
CD_DIR=$(printf '%s' "$INPUT" | jq -r "$CD_FILTER" 2>/dev/null)
ROOT=""
for dir in "$CD_DIR" "$CWD"; do
  [ -n "$dir" ] || continue
  case "$dir" in "~"*) dir="$HOME${dir#\~}" ;; /*) ;; *) dir="$CWD/$dir" ;; esac
  [ -d "$dir" ] || continue
  cand=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || continue
  if git -C "$cand" remote -v 2>/dev/null | grep -qiF "$NWO"; then
    ROOT=$cand
    break
  fi
done
if [ -z "$ROOT" ]; then
  echo "[devin-pr-review] $PR_URL に対応するローカルリポジトリを特定できず、Devin レビューを起動しませんでした" >&2
  exit 1
fi

[ -e "$ROOT/.claude/no-devin-review" ] && exit 0

# アカウントを使い分けている環境で、このリポジトリのプロファイルが決まらなければ起動しない
. "$(cd "$(dirname "$0")" && pwd)/lib/devin-profile.sh"
devin_profile_apply "$ROOT"
rc=$?
if [ "$rc" -ne 0 ]; then
  echo "[devin-pr-review] $(devin_profile_error "$rc")ため、Devin レビューを起動しませんでした（PR 作成は完了しています）" >&2
  exit 1
fi

if ! command -v devin >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/devin" ]; then
  echo "[devin-pr-review] devin コマンドが見つからないため、Devin レビューを起動しませんでした（PR 作成は完了しています）" >&2
  exit 1
fi

HEAD_SHA=$(git -C "$ROOT" rev-parse --verify --quiet HEAD 2>/dev/null)
if [ -z "$HEAD_SHA" ]; then
  echo "[devin-pr-review] HEAD を解決できず、Devin レビューを起動しませんでした" >&2
  exit 1
fi

# --- 二重起動の抑止（PR 単位） ---
STATE_DIR="$HOME/.claude/push-reviews"
if ! mkdir -p "$STATE_DIR"; then
  echo "[devin-pr-review] $STATE_DIR を作成できませんでした" >&2
  exit 1
fi
PR_NUM=${PR_URL##*/}
SLUG=$(printf '%s' "$(basename "$ROOT")" | tr -c 'A-Za-z0-9._-' '-')
LAST_FILE="$STATE_DIR/.devin-last-$SLUG-pr$PR_NUM"
[ "$(cat "$LAST_FILE" 2>/dev/null)" = "$HEAD_SHA" ] && exit 0
printf '%s\n' "$HEAD_SHA" > "$LAST_FILE"

OUT_DIR="$STATE_DIR/${SLUG}__$(date +%Y%m%d-%H%M%S)__devin-pr${PR_NUM}"
RUNNER="$(cd "$(dirname "$0")" && pwd)/devin-pr-review-run.sh"
if [ ! -x "$RUNNER" ] || ! mkdir -p "$OUT_DIR"; then
  echo "[devin-pr-review] $RUNNER を実行できず、Devin レビューを起動しませんでした" >&2
  exit 1
fi

# nohup + サブシェルで二重フォークし、親セッションの終了に巻き込まれないようにする
(
  nohup "$RUNNER" "$ROOT" "$HEAD_SHA" "$PR_URL" "$OUT_DIR" \
    >"$OUT_DIR/run.log" 2>&1 &
) </dev/null >/dev/null 2>&1 &

echo "[devin-pr-review] $PR_URL の Devin レビュー（読み取り専用）を裏で開始しました。数分後、次のプロンプトで結果を提示します。原文: $OUT_DIR/devin.md"
exit 0
