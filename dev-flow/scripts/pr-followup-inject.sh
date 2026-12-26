#!/bin/bash
# pr-followup-inject.sh
# PR の作成を検知し、レビューコメントの確認と対応までを同じ作業として続けるよう Claude に伝える。
#
# 使用イベント: PostToolUse (matcher: Bash)
# 入力: JSON (stdin) - tool_input.command / tool_response.stdout / tool_response.stderr を参照
# 出力: hookSpecificOutput.additionalContext（PR 作成を検知したときだけ）
#
# 発火条件:
#   - コマンドが `gh pr create` か `gh stack submit` を含む（区切り文字の直後に限る。
#     コミットメッセージ中の文字列での誤発火を避けるため）
#   - クラウド（CLAUDE_CODE_REMOTE=true）では、`gh pr` が使えないので `gh api repos/…/pulls` への作成も拾う
#   - PR の作成は出力に PR の URL があること（失敗時に発火させない）
#
# 手順の本文は babysit（dev-flow プラグインの skills/babysit/SKILL.md と agents/babysit.md）が唯一の真実。
# ここには書き写さず、参照だけを渡す。

set -uo pipefail

# push-review が spawn した claude 内では発火させない
if [ "${PUSH_REVIEW_RUNNING:-}" = "1" ]; then
  exit 0
fi

command -v jq >/dev/null 2>&1 || exit 0
INPUT=$(cat)

CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // ""' 2>/dev/null)
# gh api は `\` での複数行が多いので、継続行をつないだ版でも照合する
FLAT=${CMD//$'\\\n'/ }
# grep は行単位で照合するので、改行区切りのコマンドは ^ で拾える
SEP='(^|[;&|(])[[:space:]]*'
# `gh -R owner/repo pr create` のように gh と pr の間に値付きフラグが入る形も拾う
if printf '%s' "$CMD" | grep -Eq "${SEP}gh[[:space:]]+([^;&|]*[[:space:]])?pr[[:space:]]+create([[:space:]]|$)"; then
  KIND=pr
elif printf '%s' "$CMD" | grep -Eq "${SEP}gh[[:space:]]+stack[[:space:]]+submit([[:space:]]|$)"; then
  KIND=stack
elif [ "${CLAUDE_CODE_REMOTE:-}" = "true" ] \
  && printf '%s' "$FLAT" | grep -Eq "${SEP}gh[[:space:]]+api[[:space:]]([^;&|]*[[:space:]])?[\"']?/?repos/[^/[:space:]]+/[^/[:space:]]+/pulls[\"']?([[:space:]]|\$)" \
  && printf '%s' "$FLAT" | grep -Eq "[[:space:]](-f|-F|--field|--raw-field)[[:space:]]+[\"']?head=|[[:space:]]--input([[:space:]=])"; then
  KIND=api
else
  exit 0
fi

OUT=$(printf '%s' "$INPUT" | jq -r '[.tool_response.stdout // "", .tool_response.stderr // ""] | join("\n")' 2>/dev/null)
URLS=$(printf '%s' "$OUT" | grep -oE 'https://github\.com/[^/[:space:]]+/[^/[:space:]]+/pull/[0-9]+' | awk '!seen[$0]++')

# gh api の出力（JSON 全体）には本文中の別 PR の URL も混ざる。作成した PR の URL は先頭に出る
[ "$KIND" = api ] && URLS=$(printf '%s\n' "$URLS" | head -1)

[ "$KIND" = stack ] || [ -n "$URLS" ] || exit 0

if [ -n "$URLS" ]; then
  LIST=$(printf '%s' "$URLS" | tr '\n' ' ')
else
  LIST="(URL を出力から取れなかった。gh stack view で確認する)"
fi

if [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then
  WAIT="クラウドの待ち方は $(cd "$(dirname "$0")/.." && pwd)/references/cloud.md を参照"
else
  WAIT="デスクトップアプリは PR モニタ、CLI は /loop の提案"
fi

MSG="[pr-followup] PR を作成した: ${LIST}
この個人環境では、PR の作成とレビューコメントの確認・対応までが1セット。URL を報告してターンを終えず、/dev-flow:babysit スキルの「PR 作成直後に呼ぶとき」に従って babysit を起動し、レビュー到着を待つ仕組み（${WAIT}）を用意する。stacked PR は全層の番号を下の層から渡す。"

jq -n --arg msg "$MSG" '{hookSpecificOutput: {hookEventName: "PostToolUse", additionalContext: $msg}}'
exit 0
