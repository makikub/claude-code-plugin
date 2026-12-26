#!/bin/bash
# Codex CLI・Antigravity CLI（agy）・Grok Build CLI を入れる。認証情報は扱わない。
# どれかが失敗しても、環境の起動は止めない。

install_agy() (
  # 版番号と SHA-256 は Homebrew の定義から読み、Google の配布元から取得して照合する
  set -e
  cask=$(curl -fsSL -m 30 https://raw.githubusercontent.com/Homebrew/homebrew-cask/main/Casks/a/antigravity-cli.rb)
  ver=$(sed -n 's/^ *version "\([^"]*\)".*/\1/p' <<<"$cask" | tr ',' '-')
  sha=$(sed -n 's/^ *x86_64_linux: *"\([0-9a-f]*\)".*/\1/p' <<<"$cask")
  cd "$(mktemp -d)"
  curl -fsSL -m 180 -o agy.tgz "https://storage.googleapis.com/antigravity-public/antigravity-cli/$ver/linux-x64/cli_linux_x64.tar.gz"
  echo "$sha  agy.tgz" | sha256sum -c -
  tar xzf agy.tgz --no-same-owner
  install -m 755 antigravity /usr/local/bin/agy
  rm -f agy.tgz antigravity
)

npm install -g --prefix /usr/local @openai/codex @xai-official/grok &
(apt-get update -qq; apt-get install -y -qq bubblewrap) &
install_agy &
wait

for c in codex agy grok; do
  "$c" --version || echo "$c: 導入に失敗"
done
exit 0
