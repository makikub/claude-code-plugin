# log-kit

セッションの会話を自分の Cloudflare に記録し、どの端末やクラウドからでも振り返る。

- `hooks/`: 依頼、返答、ツールの入力と結果を [scripts/send-log](scripts/send-log) が送る。送信は裏で動き、作業を止めない
- `/log-kit:session-retro`: 記録を読んで、つまずきの原因と直し方を出す

保存先（Worker、D1、R2）のコードはこのリポジトリに含まない。

## 送る前にすること

- 鍵、トークン、パスワードを伏せる。`.env` などのファイルは中身を丸ごと省く。形で見分けるので、見慣れない形の秘密は残りうる
- 許可した持ち主の GitHub リポジトリに触れるまでは送らず、手元（`~/.claude/harness-log`）に置く
- ほかの持ち主か、持ち主を判定できないリポジトリに触れるか、送らない語が依頼や入力に出たら、そのセッションは以後送らず、送った分も消す。他人の OSS を手元で開いたときも止まる。`~/.claude/plugins` や `~/.config` などにある道具のリポジトリは、結果だけを省く
- 送らない語がツールの結果や返答に出たら、その本文だけを省く。語を含まない要約までは見分けられない
- 手元に無い他人のリポジトリを `gh` や URL で読んだときは、その結果だけを省く
- MCP は、決めたサーバー（`send-log` の `SAFE_MCP`）以外の入力と結果を送らない

パスは、ファイルを扱うツールの引数と、コマンドに書かれた文字から見つける。変数や、コマンドの中で組み立てたパスは見つけられない。会社の作業は、会社のリポジトリを開いたセッションで行う。

## 設定

`HARNESS_LOG_URL` と `HARNESS_LOG_OWNERS` の両方があるときだけ動く。

| 変数 | 内容 |
|---|---|
| `HARNESS_LOG_URL` | 保存先の URL |
| `HARNESS_LOG_OWNERS` | 送ってよいリポジトリの持ち主。空白区切り |
| `HARNESS_LOG_DENY` | 送らない語の正規表現 |
| `HARNESS_LOG_DEVICE` | 端末の名前。省略するとホスト名 |

- **クラウド:** 環境の Environment variables に上の変数、Allowed domains に保存先のホスト、Network secrets に保存先のホストとヘッダー `Authorization`（値は `Bearer <トークン>`）を入れる
- **Mac:** `~/.claude/settings.json` の `env` に上の変数を入れ、トークンは `security add-generic-password -s harness-log -a "$USER" -w` でキーチェーンに入れる

利用量と費用は Claude Code の OpenTelemetry から取る。同じ保存先の `/v1/logs` に `http/json` で送る。
