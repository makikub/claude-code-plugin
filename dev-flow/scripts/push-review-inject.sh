#!/bin/bash
# push-review-inject.sh
# 裏で完了したレビュー結果のうち、現在のリポジトリの未読分を Claude に提示する。
# 対象は push-review（Claude）と devin-pr-review（Devin、PR 作成時）の2系統。
#
# 使用イベント: UserPromptSubmit
# 入力: JSON (stdin) - cwd を参照
# 出力: Claude へのコンテキスト（未読があるときだけ）

set -uo pipefail

if [ "${PUSH_REVIEW_RUNNING:-}" = "1" ]; then
  exit 0
fi

STATE_DIR="$HOME/.claude/push-reviews"
[ -d "$STATE_DIR" ] || exit 0
command -v jq >/dev/null 2>&1 || exit 0

INPUT=$(cat)
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // empty' 2>/dev/null)
[ -n "$CWD" ] && [ -d "$CWD" ] || exit 0
ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) || exit 0

# 1レビューあたりの提示上限（コンテキストを食い潰さないため）
MAX_CHARS=6000

emit_section() {
  local title=$1 file=$2
  printf '\n### %s\n\n' "$title"
  if [ -s "$file" ]; then
    # head -c はマルチバイト文字を途中で切るため、文字数で切り詰める
    if command -v python3 >/dev/null 2>&1; then
      python3 -c 'import sys
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
limit = int(sys.argv[2])
sys.stdout.write(text[:limit])
if len(text) > limit:
    sys.stdout.write("\n…(以降は %s を参照)\n" % sys.argv[1])' "$file" "$MAX_CHARS"
    else
      head -c "$MAX_CHARS" "$file"
    fi
  else
    printf '(出力なし)\n'
  fi
}

FOUND=0
for dir in "$STATE_DIR"/*/; do
  [ -f "$dir/.unread" ] || continue
  [ "$(cat "$dir/repo" 2>/dev/null)" = "$ROOT" ] || continue

  if [ "$FOUND" -eq 0 ]; then
    printf '[push-review] 裏で走らせたコードレビューが完了しています。\n'
    printf 'ユーザーの依頼への回答を優先しつつ、以下の指摘を確認し、対応が必要なものだけ簡潔に伝えてください。\n'
    printf '所見が無い、または既に対応済みのものは触れなくて構いません。\n'
    FOUND=1
  fi

  BASE=$(jq -r '.base // ""' "$dir/meta.json" 2>/dev/null)
  HEAD_SHA=$(jq -r '.head // ""' "$dir/meta.json" 2>/dev/null)
  BRANCH=$(jq -r '.branch // ""' "$dir/meta.json" 2>/dev/null)
  KIND=$(jq -r '.kind // "push"' "$dir/meta.json" 2>/dev/null)

  if [ "$KIND" = "devin-pr" ]; then
    PR=$(jq -r '.pr // ""' "$dir/meta.json" 2>/dev/null)
    printf '\n---\n## Devin による PR レビュー: %s (%s...%s)\n' "$PR" "$BRANCH" "${HEAD_SHA:0:7}"
    printf '結論と High/Medium の指摘を要約してユーザーに伝え、原文の所在 %s を添えてください。\n' "${dir%/}/devin.md"
    printf 'PR へのコメント投稿は、ユーザーが明示的に求めるまで行わないでください。\n'
    emit_section "Devin (devin -p)" "$dir/devin.md"
  else
    printf '\n---\n## レビュー対象: %s (%s..%s)\n' "$BRANCH" "${BASE:0:7}" "${HEAD_SHA:0:7}"
    emit_section "Claude (/code-review)" "$dir/claude.md"
  fi

  rm -f "$dir/.unread"
done

# 7日より古い結果ディレクトリを掃除する
find "$STATE_DIR" -maxdepth 1 -type d -name '*__*__*' -mtime +7 -exec rm -rf {} + 2>/dev/null

exit 0
