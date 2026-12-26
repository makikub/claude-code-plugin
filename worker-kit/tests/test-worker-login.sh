#!/bin/bash
# worker-login の待機・コードの受け渡し・後片付けを、偽の codex/agy で確かめる（ネットワーク不要）
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
WL="$HERE/../scripts/worker-login"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
FAIL=0
check() { if eval "$2"; then echo "ok   $1"; else echo "FAIL $1"; FAIL=1; fi; }
mkdir -p "$T/bin"
export HOME="$T" PATH="$T/bin:$PATH" WORKER_LOGIN_WAIT=5

# 偽 codex: URL とコードを出し、$HOME/approved ができたらログイン済みになる
cat > "$T/bin/codex" <<'SH'
#!/bin/bash
[ "$2" = status ] && { [ -f "$HOME/codex-ok" ]; exit; }
echo "https://example.com/device"; echo "ABCD-1234"
until [ -f "$HOME/approved" ]; do sleep 0.2; done
touch "$HOME/codex-ok"
SH
# 偽 agy: 標準入力のコードが good のときだけログイン済みになる
cat > "$T/bin/agy" <<'SH'
#!/bin/bash
[ "$2" = --status ] && { [ -f "$HOME/agy-ok" ]; exit; }
echo "https://example.com/auth"
read -r c || { echo "Error: no code"; exit 1; }
[ "$c" = good ] && touch "$HOME/agy-ok" || { echo "Error: invalid_grant"; exit 1; }
SH
chmod +x "$T/bin/"*
D="$T/.cache/worker-login"

"$WL" codex status >/dev/null; check "未ログインは 1" '[ $? -eq 1 ]'
O=$("$WL" codex start); check "codex start が URL とコードを出す" 'grep -q https:// <<<"$O" && grep -q ABCD-1234 <<<"$O"'
O=$("$WL" codex status); check "承認前は承認待ち" 'grep -q 承認待ち <<<"$O"'
touch "$T/approved"; sleep 1
"$WL" codex status >/dev/null; check "承認後は 0" '[ $? -eq 0 ]'
check "終わったら待機用ファイルを消す" '[ ! -e "$D/codex" ]'

"$WL" agy start >/dev/null; check "agy の待機ファイルは自分だけが読める" '[ "$(stat -c %a "$D/agy" 2>/dev/null || stat -f %Lp "$D/agy")" = 700 ]'
O=$(echo bad | "$WL" agy code 2>&1); check "誤ったコードは理由を出し、片付ける" 'grep -q invalid_grant <<<"$O" && [ ! -e "$D/agy" ]'
"$WL" agy start >/dev/null; echo good | "$WL" agy code >/dev/null
check "正しいコードでログイン済みになる" '[ $? -eq 0 ] && [ ! -e "$D/agy" ]'
rm "$T/agy-ok"; "$WL" agy start >/dev/null; P=$(cat "$D/agy/pid"); "$WL" agy cancel; sleep 0.5
check "cancel で待機を止める" 'case "$(ps -o stat= -p "$P")" in ""|Z*) true ;; *) false ;; esac && [ ! -e "$D/agy" ]'
echo x | "$WL" agy code 2>/dev/null; check "待機が無いときの code は 1" '[ $? -eq 1 ]'
"$WL" nope status 2>/dev/null; check "不明な CLI は 2" '[ $? -eq 2 ]'
exit $FAIL
