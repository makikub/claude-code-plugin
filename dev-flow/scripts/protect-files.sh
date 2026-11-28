#!/bin/bash
# PreToolUse hook: 保護対象ファイルの編集をブロック
#
# 使用方法: Edit/Write ツール実行前にstdinでJSON入力を受け取り、
# 保護対象ファイルの場合はexit 0 + deny出力でブロック

INPUT=$(cat)
FILE=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')

# 空の場合は許可
if [ -z "$FILE" ]; then
  exit 0
fi

# 保護対象パターン
PROTECTED_PATTERNS=(
  "\.env$"
  "\.env\."
  "package-lock\.json$"
  "yarn\.lock$"
  "pnpm-lock\.yaml$"
  "\.git/"
  "\.pem$"
  "\.key$"
  "credentials"
  "secrets"
)

# CDK infra ファイルは除外（secrets-stack.ts 等）
if echo "$FILE" | grep -qE "/infra/"; then
  exit 0
fi

for pattern in "${PROTECTED_PATTERNS[@]}"; do
  if echo "$FILE" | grep -qE "$pattern"; then
    echo "{\"hookSpecificOutput\": {\"hookEventName\": \"PreToolUse\", \"permissionDecision\": \"deny\", \"permissionDecisionReason\": \"Protected file: $FILE\"}}"
    exit 0
  fi
done

# 許可
exit 0
