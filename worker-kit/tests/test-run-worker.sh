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
echo "$@" > "$FAKE_ARGS"
while [ $# -gt 0 ]; do [ "$1" = -o ] && OUTF=$2; shift; done
echo changed >> a.txt; echo "codex done" > "$OUTF"
SH
# 偽 agy: JSON を1行出す
cat > "$T/bin/agy" <<'SH'
#!/bin/bash
echo "$@" > "$FAKE_ARGS"
echo '{"status":"SUCCESS","response":"agy done","denied_actions":[{"action":"command","display_name":"Bash"}]}'
SH
chmod +x "$T/bin/"*
export PATH="$T/bin:$PATH" FAKE_ARGS="$T/args"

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
check "agy の拒否を agy-denied.txt に残す" 'grep -q "command: Bash" "$T/out3/agy-denied.txt"'
check "agy_status を meta.json に残す" 'grep -q "\"agy_status\": \"SUCCESS\"" "$T/out3/meta.json"'

"$RW" agy --mode write --cd "$T/repo" --prompt-file "$T/p.md" --out "$T/out4" >/dev/null
check "agy write は auto と sandbox" 'grep -q -- "--mode auto --sandbox" "$T/args"'

"$RW" codex --mode full --prompt-file "$T/p.md" --out "$T/out5" 2>/dev/null
check "不明な mode は 2" '[ $? -eq 2 ]'
"$RW" gemini --prompt-file "$T/p.md" --out "$T/out6" 2>/dev/null
check "不明な worker は 2" '[ $? -eq 2 ]'

exit $FAIL
