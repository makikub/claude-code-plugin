#!/bin/bash
# push-review-dispatch.sh
# git push を検知し、Claude によるコードレビューを裏で起動する。
#
# 使用イベント: PostToolUse (matcher: Bash)
# 入力: JSON (stdin) - tool_response.gitOperation / tool_response.stdout を参照
# 出力: Claude への1行フィードバック（起動した旨）
#
# 発火条件:
#   - push 先リポジトリのルートに .claude/push-review マーカーがあること
#   - 同一 sha を二重にレビューしていないこと
#
# 設計上の注意:
#   - hook はブロッキングなので、起動だけして即 exit する（実処理は push-review-run.sh）
#   - クラウド（CLAUDE_CODE_REMOTE=true）では起動せず、レビューする範囲を additionalContext で渡す
#   - レビュー用に spawn した claude 内の push で再帰しないよう PUSH_REVIEW_RUNNING で防ぐ

set -uo pipefail

# --- 再帰防止 ---
if [ "${PUSH_REVIEW_RUNNING:-}" = "1" ]; then
  exit 0
fi

INPUT=$(cat)
command -v jq >/dev/null 2>&1 || exit 0

# --- git push かどうか判定 ---
# 構造化フィールドを優先する。コマンド文字列の正規表現は `&&` 連結や
# `git -C <dir> push` を取りこぼしやすいのでフォールバックに留める。
BRANCH=$(printf '%s' "$INPUT" | jq -r '.tool_response.gitOperation.push.branch // empty' 2>/dev/null)
if [ -z "$BRANCH" ]; then
  printf '%s' "$INPUT" \
    | jq -e '(.tool_input.command // "") | test("(^|[;&|(]\\s*)git\\s+(-[^ ]+ +)*push(\\s|$)")' >/dev/null 2>&1 || exit 0
fi

# --- リポジトリの特定とオプトイン確認 ---
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty')
[ -n "$CWD" ] && [ -d "$CWD" ] || exit 0
ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) || exit 0
[ -f "$ROOT/.claude/push-review" ] || exit 0

[ -n "$BRANCH" ] || BRANCH=$(git -C "$ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null)

# --- push した範囲を求める ---
# git push の出力例:
#   518be36..c62433e  main -> main            (通常)
#   + abc1234...def5678 main -> main (forced) (強制)
#   * [new branch]      feature -> feature    (新規ブランチ)
PUSH_OUT=$(printf '%s' "$INPUT" | jq -r '[.tool_response.stdout // "", .tool_response.stderr // ""] | join("\n")')
RANGE=$(printf '%s' "$PUSH_OUT" | grep -oE '[0-9a-f]{7,40}\.\.\.?[0-9a-f]{7,40}' | head -1)

BASE_SHA=""
HEAD_SHA=""
if [ -n "$RANGE" ]; then
  BASE_SHA=$(git -C "$ROOT" rev-parse --verify --quiet "${RANGE%%.*}^{commit}" 2>/dev/null)
  HEAD_SHA=$(git -C "$ROOT" rev-parse --verify --quiet "${RANGE##*.}^{commit}" 2>/dev/null)
fi

if [ -z "$BASE_SHA" ] || [ -z "$HEAD_SHA" ]; then
  # 新規ブランチの push など範囲が読めない場合は、既定ブランチとの分岐点を base にする
  HEAD_SHA=$(git -C "$ROOT" rev-parse --verify --quiet HEAD 2>/dev/null) || exit 0
  DEFAULT_REF=$(git -C "$ROOT" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null)
  [ -n "$DEFAULT_REF" ] || DEFAULT_REF="origin/main"
  BASE_SHA=$(git -C "$ROOT" merge-base "$DEFAULT_REF" "$HEAD_SHA" 2>/dev/null) || exit 0
fi
[ -n "$BASE_SHA" ] && [ "$BASE_SHA" != "$HEAD_SHA" ] || exit 0

# --- 二重起動の抑止 ---
STATE_DIR="$HOME/.claude/push-reviews"
mkdir -p "$STATE_DIR" || exit 0
SLUG=$(printf '%s' "$(basename "$ROOT")" | tr -c 'A-Za-z0-9._-' '-')
LAST_FILE="$STATE_DIR/.last-$SLUG"
[ "$(cat "$LAST_FILE" 2>/dev/null)" = "$HEAD_SHA" ] && exit 0
printf '%s\n' "$HEAD_SHA" > "$LAST_FILE"

# クラウドのコンテナでは裏の claude が未サインインで失敗するので、起動せずセッション内のレビューに回す
if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  jq -n --arg msg "[push-review] ${BRANCH} を push した。クラウドでは裏でレビューを起動できないため、dev-flow:code-reviewer サブエージェントに ${ROOT} の ${BASE_SHA}..${HEAD_SHA} のレビューを任せ、結果を要約して伝える。" \
    '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $msg}}'
  exit 0
fi

# 同じリポジトリで前のレビューが走っていれば止める（新しい push の方が有用なため）
LOCK_FILE="$STATE_DIR/.pid-$SLUG"
OLD_PID=$(cat "$LOCK_FILE" 2>/dev/null)
if [ -n "${OLD_PID:-}" ] && kill -0 "$OLD_PID" 2>/dev/null; then
  kill -TERM "$OLD_PID" 2>/dev/null
fi

# --- バックグラウンドで起動して即 return ---
OUT_DIR="$STATE_DIR/${SLUG}__$(date +%Y%m%d-%H%M%S)__${HEAD_SHA:0:7}"
mkdir -p "$OUT_DIR" || exit 0
RUNNER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/push-review-run.sh"
[ -x "$RUNNER" ] || exit 0

# nohup + サブシェルで二重フォークし、親セッションの終了に巻き込まれないようにする
(
  nohup "$RUNNER" "$ROOT" "$BASE_SHA" "$HEAD_SHA" "$BRANCH" "$OUT_DIR" \
    >"$OUT_DIR/run.log" 2>&1 &
  printf '%s\n' "$!" > "$LOCK_FILE"
) </dev/null >/dev/null 2>&1 &

echo "[push-review] ${BASE_SHA:0:7}..${HEAD_SHA:0:7} のレビュー（Claude）を裏で開始しました。結果は完了後に自動で提示されます。"
exit 0
