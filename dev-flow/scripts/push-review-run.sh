#!/bin/bash
# push-review-run.sh <repo-root> <base-sha> <head-sha> <branch> <out-dir>
#
# push-review-dispatch.sh からバックグラウンド起動され、
# Claude (/code-review) を実行して結果を out-dir に保存する。
# 完了したら .unread マーカーを置き、push-review-inject.sh が次のプロンプトで拾う。
#
# 安全設計:
#   - spawn する claude は Write/Edit を deny した専用 settings で動かす。
#     裏で作業ツリーを書き換えられると、ユーザーの編集と衝突するため。
#   - PUSH_REVIEW_RUNNING=1 を子へ export し、レビュー中の git 操作で再帰しないようにする。

set -uo pipefail

ROOT=$1
BASE=$2
HEAD_SHA=$3
BRANCH=$4
OUT=$5

export PUSH_REVIEW_RUNNING=1

CLAUDE_PID=""
terminate() {
  [ -n "$CLAUDE_PID" ] && kill -TERM "$CLAUDE_PID" 2>/dev/null
  exit 143
}
trap terminate TERM INT

printf '%s\n' "$ROOT" > "$OUT/repo"
cat > "$OUT/meta.json" <<EOF
{"repo":"$ROOT","branch":"$BRANCH","base":"$BASE","head":"$HEAD_SHA","started":"$(date -Iseconds)"}
EOF

# --- Claude 用の読み取り専用 settings ---
SETTINGS="$OUT/review-settings.json"
cat > "$SETTINGS" <<'JSON'
{
  "permissions": {
    "allow": [
      "Read(**)",
      "Bash(git diff:*)",
      "Bash(git log:*)",
      "Bash(git show:*)",
      "Bash(git status:*)",
      "Bash(git blame:*)",
      "Bash(git rev-parse:*)",
      "Bash(git merge-base:*)",
      "Bash(rg:*)"
    ],
    "deny": ["Write(**)", "Edit(**)", "Bash(git push:*)", "Bash(git commit:*)"]
  }
}
JSON

# --- Claude: /code-review を headless で実行 ---
# 所見は --output-format json の .result に Markdown テキストで入る
# （ReportFindings ツールは headless では使われない）
run_claude() {
  printf '%s\n' "/code-review medium ${BASE}..${HEAD_SHA}" \
    | claude -p --output-format json --settings "$SETTINGS" \
    > "$OUT/claude.json" 2>"$OUT/claude.err"

  if [ -s "$OUT/claude.json" ]; then
    jq -r '.result // empty' "$OUT/claude.json" > "$OUT/claude.md" 2>/dev/null
  fi
  if [ ! -s "$OUT/claude.md" ]; then
    printf '(Claude レビューの結果を取得できませんでした。%s を参照)\n' "$OUT/claude.err" > "$OUT/claude.md"
  fi
}

cd "$ROOT" || exit 1

run_claude &
CLAUDE_PID=$!

wait "$CLAUDE_PID"

touch "$OUT/.unread"

if command -v terminal-notifier >/dev/null 2>&1; then
  terminal-notifier -title "push review 完了" \
    -message "$(basename "$ROOT") ${BASE:0:7}..${HEAD_SHA:0:7} / Claude" \
    -activate com.mitchellh.ghostty 2>/dev/null
fi

exit 0
