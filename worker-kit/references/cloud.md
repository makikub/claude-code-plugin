# クラウドセッションでの読み替え

`CLAUDE_CODE_REMOTE=true` のとき（claude.ai/code やプロジェクトのスレッド）だけ使う。Mac では読まない。
書いていない部分は SKILL.md の手順どおり。

## 環境の準備（ユーザーが1回だけ行う）

- セットアップスクリプトに `scripts/cloud-setup.sh` の中身を貼る。3つの CLI と、grok に必要な bubblewrap が入る
- 許可ドメインに、使う CLI の分を足す

| CLI | 足すドメイン |
|---|---|
| codex | `auth.openai.com`、`chatgpt.com` |
| agy | なし（`*.googleapis.com` は既定で通る） |
| grok | `auth.x.ai`、`cli-chat-proxy.grok.com` |

- codex は、ChatGPT のセキュリティ設定で端末コードでのログインを有効にする

CLI が無い、または通信が拒否されたときは、足りない設定をユーザーに伝えて止まる。環境の設定は書き換えない。

## ログイン

コンテナは使い捨てなので、スレッドごとに、使う CLI だけログインする。認証はユーザーが手元のブラウザ（スマホでよい）で行う。

1. `"${CLAUDE_PLUGIN_ROOT}/scripts/worker-login" <cli> status` が 0 なら、そのまま呼び出しへ進む
2. `worker-login <cli> start` を実行し、出た URL とコードをユーザーに渡してターンを終える。待っている間のポーリングはしない
3. ユーザーの返事が来たら続ける
   - codex・grok: `status` で確かめる。期限（codex は15分）が切れていたら `start` からやり直す
   - agy: 許可したあとの画面に出る認可コードを、`worker-login agy code` の標準入力に渡す。受け取り方は次のどちらかを、ユーザーに選んでもらう
     - スマホだけで済ませる: コードを会話に貼ってもらう。会話に残るが、1回限りで、待機中のログインにしか使えない。受け取ったらすぐ渡す
     - 会話に残さない: PC の Claude デスクトップアプリにつなぎ、内蔵ブラウザで許可してもらい、画面のコードを読み取る

- 認証ファイル（`~/.codex/auth.json` など）を表示しない。リポジトリ、共有フォルダ、環境変数、ログにも写さない
- 同じ認証ファイルを別のスレッドで使い回さない

## 呼び出し

- `run-worker` は起動前の更新をしない。版はセットアップスクリプトが入れたものを使う
- agy の read には「計画書は作らず、答えだけを返す」と指示文に書く。書かないと、答えずに計画書を作って確認を求めることがある
- `run-worker` を通さず `--mode` なしで agy を呼ばない。`--sandbox` だけでは作業ディレクトリの編集が通る（実測: agy 1.6.4）
- codex の `raw.log` に `ab.chatgpt.com` などへの 403 や WebSocket の再接続が出ても、`result.md` に応答があれば無視してよい

- grok のログイン確認に `grok whoami` を使わない。1.0.116 ではモデルへの質問として実行され、利用枠を使う。`worker-login grok status` を使う
- grok の残り枠は、対話画面（tmux など）の `/usage` で見る。`grok usage` は、この版では表示できない
- grok の `raw.log` に出る `total_cost_usd` は、請求額とは限らない。サブスクの枠から引かれているかは `/usage` で確かめる

## Antigravity の規約

[追加規約](https://antigravity.google/terms)の6条は、改変していない `agy` を別のハーネスから呼ぶことを認めている（2026-12-26 確認）。禁止は、ログインのトークンを `agy` の外で使うこと、モデルの中継に使うこと、利用枠を他人と共有すること。
