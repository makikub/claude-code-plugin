#!/bin/bash
# run-worker の引数処理・差分の取り方・agy の JSON 解析を、偽の codex/agy で確かめる（ネットワーク不要）
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
RW="$HERE/../scripts/run-worker"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
FAIL=0
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; FAIL=1; fi; }

mkdir -p "$T/bin" "$T/repo"
# 偽 codex: -o の後ろのファイルに応答を書き、a.txt を編集する。受け取った引数を記録する
cat > "$T/bin/codex" <<'SH'
#!/bin/bash
case "$1" in
  update) echo "$(basename "$0") update" >> "$FAKE_UPD"; exit "${FAKE_UPDATE_RC:-0}" ;;
  --version) echo "$(basename "$0") 1.0"; exit 0 ;;
esac
echo "$@" > "$FAKE_ARGS"
while [ $# -gt 0 ]; do [ "$1" = -o ] && OUTF=$2; shift; done
echo changed >> a.txt; echo "codex done" > "$OUTF"
SH
# 偽 agy: JSON を1行出す
cat > "$T/bin/agy" <<'SH'
#!/bin/bash
case "$1" in
  update) echo "$(basename "$0") update" >> "$FAKE_UPD"; exit "${FAKE_UPDATE_RC:-0}" ;;
  --version) echo "$(basename "$0") 1.0"; exit 0 ;;
esac
echo "$@" > "$FAKE_ARGS"
echo '{"status":"SUCCESS","response":"agy done","denied_actions":[{"action":"command","display_name":"Bash"}]}'
SH
# 偽 grok: 標準エラーの行のあとに、複数行に整形した JSON を出す
cat > "$T/bin/grok" <<'SH'
#!/bin/bash
case "$1" in
  update) echo "$(basename "$0") update" >> "$FAKE_UPD"; exit "${FAKE_UPDATE_RC:-0}" ;;
  --version) echo "$(basename "$0") 1.0"; exit 0 ;;
esac
echo "$@" > "$FAKE_ARGS"
echo "Hooks loaded with 1 error." >&2
printf '{\n  "text": "grok done",\n  "stopReason": "end_turn"\n}\n'
SH
chmod +x "$T/bin/"*
unset CLAUDE_CODE_REMOTE RUN_WORKER_NO_UPDATE
export PATH="$T/bin:$PATH" FAKE_ARGS="$T/args" FAKE_UPD="$T/upd"

cd "$T/repo" && git init -q && echo base > a.txt && git add . && git -c user.email=t@t -c user.name=t commit -qm init
echo wip > wip.txt   # 実行前からある未コミット変更は差分に入らないこと
echo "task" > "$T/p.md"

"$RW" codex --mode write --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/repo/out1"
check "codex 終了コード 0" '[ $? -eq 0 ]'
check "codex write は workspace-write と approval_policy=never" 'grep -q -- "-s workspace-write -c approval_policy=never" "$T/args"'
check "codex の応答を result.md に回収" 'grep -q "codex done" "$T/repo/out1/result.md"'
check "差分は a.txt だけ（wip.txt と出力先を含まない）" '[ "$(grep -c "^diff --git" "$T/repo/out1/diff.patch")" = 1 ] && grep -q "a/a.txt" "$T/repo/out1/diff.patch"'
check "changed_files が 1" 'grep -q "\"changed_files\": 1" "$T/repo/out1/meta.json"'

"$RW" codex --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/out2" >/dev/null
check "codex 既定は read-only" 'grep -q -- "-s read-only -c approval_policy=never" "$T/args"'

"$RW" agy --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/out3"
check "agy read は plan と sandbox" 'grep -q -- "--mode plan --sandbox" "$T/args"'
check "agy の response を result.md に回収" 'grep -q "agy done" "$T/out3/result.md"'
check "agy の拒否を denied.txt に残す" 'grep -q "command: Bash" "$T/out3/denied.txt"'
check "worker_status を meta.json に残す" 'grep -q "\"worker_status\": \"SUCCESS\"" "$T/out3/meta.json"'

"$RW" agy --mode write --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/out4" >/dev/null
check "agy write は auto と sandbox" 'grep -q -- "--mode auto --sandbox" "$T/args"'

"$RW" codex --mode full --prompt-file "$T/p.md" --out "$T/out5" 2>/dev/null
check "不明な mode は 2" '[ $? -eq 2 ]'
"$RW" gemini --prompt-file "$T/p.md" --out "$T/out6" 2>/dev/null
check "不明な worker は 2" '[ $? -eq 2 ]'

"$RW" grok --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/g1" >/dev/null
check "grok read は plan と sandbox enabled、実行中の自動更新なし" 'grep -q -- "--permission-mode plan --sandbox enabled --output-format json --no-auto-update" "$T/args"'
check "grok の複数行 JSON から text を回収" '[ "$(cat "$T/g1/result.md")" = "grok done" ] && grep -q "\"worker_status\": \"end_turn\"" "$T/g1/meta.json"'
"$RW" grok --mode write --model grok-4.7 --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/g2" >/dev/null
check "grok write は auto、--model を -m で渡す" 'grep -q -- "--permission-mode auto" "$T/args" && grep -q -- "-m grok-4.7" "$T/args"'

# 起動前の最新化
: > "$T/upd"
"$RW" codex --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/u1" >/dev/null
check "既定で起動前に codex update を呼ぶ" 'grep -qx "codex update" "$T/upd"'
check "更新結果と版を meta.json に残す" 'grep -q "\"update\": \"ok\"" "$T/u1/meta.json" && grep -q "\"version_after\": \"codex 1.0\"" "$T/u1/meta.json"'
: > "$T/upd"
"$RW" agy --no-update --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/u2" >/dev/null
check "--no-update で更新を飛ばす" '[ ! -s "$T/upd" ] && grep -q "\"update\": \"skipped\"" "$T/u2/meta.json"'
: > "$T/upd"
RUN_WORKER_NO_UPDATE=1 "$RW" agy --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/u3" >/dev/null
check "RUN_WORKER_NO_UPDATE=1 でも飛ばす" '[ ! -s "$T/upd" ]'
: > "$T/upd"
CLAUDE_CODE_REMOTE=true "$RW" agy --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/u5" >/dev/null
check "クラウドセッションでは更新を飛ばす" '[ ! -s "$T/upd" ]'
FAKE_UPDATE_RC=1 "$RW" agy --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/u4" >/dev/null 2>&1
check "更新に失敗しても本体は動いて 0 で終わる" '[ $? -eq 0 ] && grep -q "agy done" "$T/u4/result.md" && grep -q "\"update\": \"failed\"" "$T/u4/meta.json"'

exit $FAIL
