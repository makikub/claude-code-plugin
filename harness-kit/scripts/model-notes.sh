#!/bin/bash
# UserPromptSubmit / SessionStart / PostModelSwitch hook: モデル固有の注意点を必要な回数だけ注入する
#
# UserPromptSubmit の payload と環境変数にはモデルIDが入らない経路があるため、
# SessionStart / PostModelSwitch の公式値を active state に保持し、UserPromptSubmit では
# active state → statusline の cache → transcript の assistant 行の順に拾う。
#
# SessionStart は statusline より先に走ることがあるので、SessionStart の .model を優先する。
# compact では同一モデルでも注入マーカーをリセットし、次のコンテキストへ注入する。

INPUT=$(cat 2>/dev/null)

# malformed payload は jq の stderr を出さず、そのまま無出力で終了する。
SESSION_ID=$(printf '%s' "$INPUT" | jq -r '
  if type == "object" and (.session_id | type) == "string" then .session_id else empty end
' 2>/dev/null)
TRANSCRIPT=$(printf '%s' "$INPUT" | jq -r '
  if type == "object" and (.transcript_path | type) == "string" then .transcript_path else empty end
' 2>/dev/null)
EVENT=$(printf '%s' "$INPUT" | jq -r '
  if type == "object" and (.hook_event_name | type) == "string" then .hook_event_name else empty end
' 2>/dev/null)
SOURCE=$(printf '%s' "$INPUT" | jq -r '
  if type == "object" and (.source | type) == "string" then .source else empty end
' 2>/dev/null)

CONFIG_DIR="${CLAUDE_CONFIG_DIR:-${HOME}/.claude}"
NOTES="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}/docs/model-notes.md"
STATE_DIR="${CONFIG_DIR}/session-model"

[ -n "$SESSION_ID" ] || exit 0

# session_id は state file の名前に使うため、ファイル名に安全な文字だけ許可する。
case "$SESSION_ID" in
  ''|.|..|*[!A-Za-z0-9._-]*) exit 0 ;;
esac

CACHE_FILE="${STATE_DIR}/${SESSION_ID}"
ACTIVE_FILE="${STATE_DIR}/${SESSION_ID}.active"
STATE_FILE="${STATE_DIR}/${SESSION_ID}.injected"

write_cache() {
  local value="$1"
  mkdir -p "$STATE_DIR" 2>/dev/null || return 0
  # model ID は1行の値だけを扱い、壊れた値を state に書かない。
  case "$value" in
    *$'\n'*|*$'\r'*) return 0 ;;
  esac
  printf '%s\n' "$value" > "$CACHE_FILE" 2>/dev/null || true
}

write_active() {
  local value="$1"
  mkdir -p "$STATE_DIR" 2>/dev/null || return 0
  case "$value" in
    *$'\n'*|*$'\r'*) return 0 ;;
  esac
  printf '%s\n' "$value" > "$ACTIVE_FILE" 2>/dev/null || true
}

clear_cache() {
  mkdir -p "$STATE_DIR" 2>/dev/null || return 0
  : > "$CACHE_FILE" 2>/dev/null || true
}

clear_active() {
  mkdir -p "$STATE_DIR" 2>/dev/null || return 0
  : > "$ACTIVE_FILE" 2>/dev/null || true
}

remove_active() {
  rm -f "$ACTIVE_FILE" 2>/dev/null || true
}

read_cache() {
  CACHE_PRESENT=0
  MODEL=""
  if [ -f "$CACHE_FILE" ]; then
    CACHE_PRESENT=1
    MODEL=$(cat "$CACHE_FILE" 2>/dev/null)
  fi
}

read_active() {
  ACTIVE_PRESENT=0
  MODEL=""
  if [ -f "$ACTIVE_FILE" ]; then
    ACTIVE_PRESENT=1
    MODEL=$(cat "$ACTIVE_FILE" 2>/dev/null)
  fi
}

read_transcript_model() {
  MODEL=""
  [ -f "$TRANSCRIPT" ] || return 0
  MODEL=$(tail -n 200 "$TRANSCRIPT" 2>/dev/null | jq -rR '
    fromjson?
    | select(type == "object")
    | select(.type == "assistant" and (.isSidechain != true))
    | .message.model?
    | select(type == "string")
    | gsub("^\\s+|\\s+$"; "")
    | select(length > 0)
  ' 2>/dev/null | tail -1)
}

# SessionStart / PostModelSwitch の公式 payload を優先して cache を更新する。
EVENT_MODEL=""
case "$EVENT" in
  SessionStart)
    EVENT_MODEL=$(printf '%s' "$INPUT" | jq -r '
      if type == "object" and (.model | type) == "string" then
        (.model | gsub("^\\s+|\\s+$"; "") | select(length > 0))
      else empty end
    ' 2>/dev/null)
    if [ -n "$EVENT_MODEL" ]; then
      write_active "$EVENT_MODEL"
      write_cache "$EVENT_MODEL"
      MODEL="$EVENT_MODEL"
    else
      # startup / clear / resume で古いセッション cache を現在モデルとして推測しない。
      # source が無い古い payload と compact は従来の fallback を使う。
      case "$SOURCE" in
        startup|clear|resume)
          remove_active
          clear_cache
          MODEL=""
          ;;
        *)
          read_active
          if [ "$ACTIVE_PRESENT" -eq 0 ]; then
            read_cache
            if [ -z "$MODEL" ] && [ "$CACHE_PRESENT" -eq 0 ]; then
              read_transcript_model
            fi
          fi
          ;;
      esac
    fi
    # SessionStart は新しいコンテキストなので、同じモデルでも注入する。
    rm -f "$STATE_FILE" 2>/dev/null || true
    ;;
  PostModelSwitch)
    EVENT_MODEL=$(printf '%s' "$INPUT" | jq -r '
      if type == "object" and (.to_model | type) == "string" then
        (.to_model | gsub("^\\s+|\\s+$"; "") | select(length > 0))
      else empty end
    ' 2>/dev/null)
    if [ -n "$EVENT_MODEL" ]; then
      write_active "$EVENT_MODEL"
      write_cache "$EVENT_MODEL"
      MODEL="$EVENT_MODEL"
    else
      # 欠損した to_model は from_model・cache・transcript から推測しない。
      clear_active
      clear_cache
      exit 0
    fi
    ;;
  *)
    # UserPromptSubmit と未知のイベントは公式 event state→cache→transcript 順を維持する。
    read_active
    if [ "$ACTIVE_PRESENT" -eq 0 ]; then
      read_cache
      if [ -z "$MODEL" ] && [ "$CACHE_PRESENT" -eq 0 ]; then
        read_transcript_model
      fi
    fi
    ;;
esac

[ -n "$MODEL" ] || exit 0
case "$MODEL" in
  *$'\n'*|*$'\r'*) exit 0 ;;
esac
[ -f "$NOTES" ] || exit 0

# 既知の suffix は末尾の [1m] だけを除去し、その後に日付 suffix -YYYYMMDD だけを除去する。
# [context] やモデルバージョンの -1 / -2 / 0 は除去しない。
MODEL_KEY="$MODEL"
case "$MODEL_KEY" in
  *'[1m]') MODEL_KEY="${MODEL_KEY%\[1m\]}" ;;
esac
case "$MODEL_KEY" in
  *-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) MODEL_KEY="${MODEL_KEY%?????????}" ;;
esac
[ -n "$MODEL_KEY" ] || exit 0

# 見出しはモデルID全体で比較する。前方一致にしないため、5 は 5-1 / 5-2 / 50 に一致しない。
HEADING=""
while IFS= read -r h; do
  if [ "$MODEL_KEY" = "$h" ]; then
    HEADING="$h"
    break
  fi
done < <(grep -o '^## claude-[A-Za-z0-9._-]*' "$NOTES" 2>/dev/null | sed 's/^## //')

# unknown model は state を更新しても無出力。これにより unknown への切替後に旧 notes を再注入しない。
PREVIOUS=""
if [ -f "$STATE_FILE" ]; then
  PREVIOUS=$(cat "$STATE_FILE" 2>/dev/null)
fi
if [ "$PREVIOUS" = "$MODEL_KEY" ]; then
  exit 0
fi

mkdir -p "$STATE_DIR" 2>/dev/null || true
printf '%s\n' "$MODEL_KEY" > "$STATE_FILE" 2>/dev/null || true
[ -n "$HEADING" ] || exit 0

echo "[Model notes: ${MODEL}]"
awk -v h="## ${HEADING}" '
  $0 == h { inside = 1; next }
  inside && /^## / { exit }
  inside && NF { print }
' "$NOTES"

# 状態ファイルの掃除（セッションごとに増えるため）
find "$STATE_DIR" -type f -mtime +7 -delete 2>/dev/null

exit 0
