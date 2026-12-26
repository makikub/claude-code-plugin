---
name: devin-cli
description: "Devin CLI（devin コマンド）を非対話モードで呼び出し、質問・調査・コード変更を別のエージェントに委譲する。「Devin CLIで」「devinに投げて」「devinに聞いて」「Devinに任せて」「devin cli」などのトリガーで使用。クラウドセッション（CLAUDE_CODE_REMOTE=true）での依頼と Devin Cloud（app.devin.ai）のセッション操作は worker-kit:devin-cloud。Copilot（copilot-cli）・Codex（codex-review）の呼び出しは対象外。"
---

# Devin CLI Skill

`devin -p` で Devin CLI を非対話実行し、結果を Claude Code のセッションに取り込む。

実測環境: devin 3000.11.228（2026-10-28）。挙動が違うときは `devin --help` と `devin <command> --help` を優先する。

## 前提条件

- `devin` は `~/.local/bin/devin`。更新は `devin update`
- 認証は `devin auth status` で `Logged in` になっていること。切れていたら `devin auth login` をユーザーに依頼する（ブラウザ認証）
- Bash ツールには `dangerouslyDisableSandbox: true` を付ける。ネットワークが要るためサンドボックス下では失敗する
- 実行は数十秒から数分かかる。Bash の `timeout` を明示するか、`run_in_background` で回して出力をファイルに落とす

## アカウントの使い分け（プロファイル）

Devin のアカウントを複数持つ場合（例: 会社用と副業用）は、`~/.config/devin/profiles/<name>/` ごとに設定と認証を分ける。このディレクトリが無ければ従来どおり `~/.config/devin/config.json` の1アカウントで動く。

- 設定: `~/.config/devin/profiles/<name>/config.json`（org_id・モデルなど。リポジトリには入れない）
- 認証: プロファイルごとに `XDG_DATA_HOME` を `~/.local/share/devin-profiles/<name>` にする。初回は `${CLAUDE_PLUGIN_ROOT}/scripts/devin-as <name> auth login` をユーザーに依頼する（ブラウザ認証）
- 選び方: 環境変数 `DEVIN_PROFILE` → リポジトリの `.claude/devin-profile` の1行目 → `~/.config/devin/profiles/owners` の「`<GitHub の owner> <name>`」行（origin の owner で引く）の順
- `devin-readonly` と PR 作成時の自動レビューは、作業中のリポジトリからプロファイルを選ぶ。プロファイル構成なのに決められないリポジトリでは起動しない（別アカウントへコードを送らないため）
- 素の `devin -p` を呼ぶときも `devin-as <name>` を前に付け、`--config ~/.config/devin/profiles/<name>/config.json` を渡す。どのプロファイルか迷ったら `${CLAUDE_PLUGIN_ROOT}/scripts/devin-as <name> auth status` で確かめる

## モデルの扱い

既定モデルは使うプロファイルの `config.json`（プロファイルが無ければ `~/.config/devin/config.json`）の `agent.model` が唯一の真実で、この SKILL.md には書かない。

```bash
jq -r '.agent.model // "(未設定)"' ~/.config/devin/config.json
devin models list   # 使えるモデルの一覧。ファミリ別に ID・コンテキスト長・単価が出る
```

- ユーザーがモデルを名指ししたときだけ `--model <id>` を付ける。名指しが無ければフラグを付けず、設定ファイルの値に従う
- ファミリ名（`swe-2` など）やエイリアス（`swe` / `opus` / `sonnet` / `gpt`）も受け付ける。ファミリ名は `agent.preferred_family_models` の対応で具体的な ID に解決される（実測: `--model swe-2` が SWE-2 High になった）
- 実際に使われたモデルは `--export <path>` の JSON の `agent.model_name` で確認できる
- `devin models list` の表示で SWE-2 系は Free、それ以外は従量課金。モデル変更を提案するときは単価を添える

## 基本形

```bash
devin -p "<prompt>" --respect-workspace-trust false
```

| フラグ | 目的 |
|---|---|
| `-p` | 非対話モード。応答を出して終了する |
| `--respect-workspace-trust false` | 必須。非対話モードは信頼確認プロンプトを出せず、未信頼ディレクトリでは失敗する |
| `--prompt-file <path>` | 長い prompt をファイルから読む |

prompt に空白や記号が多いときは heredoc で変数に入れてから渡す。

## 権限モード

既定の `auto` では読み取り系ツールだけ自動許可される。書き込みを伴う prompt を投げると、次の警告を出してツール呼び出しを拒否したまま終わる（実測）。

```
warning: rejected a tool call that requires confirmation. Running in non-interactive mode. Use --permission-mode dangerous to auto-approve all tools.
```

| モード | 自動許可の範囲 | 用途 |
|---|---|---|
| `auto`（既定） | 読み取り系のみ | 質問・調査・レビュー |
| `accept-edits` | 読み取り + ワークスペース内の編集 | ファイル変更を任せる（実測: ファイル作成が通った） |
| `smart` | 上記 + 高速モデルが安全と判定した操作 | 中間 |
| `dangerous` | すべて | ユーザーが明示したときだけ |

`auto` での `exec` は、Devin が読み取り専用と判定したコマンド（`git log` / `ls` など）だけ通り、`rg` などは確認待ちで拒否される（実測）。Devin のシステムプロンプトは exec と `rg` を優先するよう指示しているため、sandbox 無しの `auto` では拒否と言い直しが起きやすい。

指定は `--permission-mode <mode>` または環境変数 `DEVIN_PERMISSION_MODE`。編集を任せるときは `accept-edits` から始め、コマンド実行が必要なときだけ段階を上げる。

`--sandbox`（Research Preview、macOS は Seatbelt で追加設定不要）を付けると exec が自動承認され、書き込み先はワークスペース内と `Write(...)` で許可した範囲に閉じ込められる。設定の `permissions.deny` に `Write(**)` を足すとワークスペース内も書けなくなる（実測: exec の `touch` も write ツールも拒否された）。

## レビュー・調査（読み取り専用）

読み取りだけで済む依頼は `${CLAUDE_PLUGIN_ROOT}/scripts/devin-readonly <prompt-file>` を使う。上記の sandbox と Write 拒否に加え、`read_config_from` で Claude Code / Windsurf からの取り込みを止めた一時設定で `devin -p` を実行する。追加の引数（`--export` / `--model` など）はそのまま devin に渡る。

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/devin-readonly "$PROMPT_FILE" --export /tmp/devin.json > out.md
```

- Claude Code の取り込みを止めると対象リポの `CLAUDE.md` も読まれない。必要なら prompt に埋め込む（`AGENTS.md` と `.cursor/rules` は読まれる）
- PR 作成時の自動レビュー（`${CLAUDE_PLUGIN_ROOT}/scripts/devin-pr-review-run.sh`）もこのラッパー経由で動く

## 作業中の差分レビュー（`/simplify`・`/code-review` と並走）

`/simplify` を呼ぶ直前に、作業中の差分（未コミット分を含む、base ブランチからの全変更）を Devin にレビューさせる。Bash の `run_in_background` で起動し、`/simplify` と `/code-review` が済んでから結果を読んで、`/code-review` の指摘と突き合わせる。出力先はセッションの scratchpad に置く。

```bash
OUT=<scratchpad>/devin-local-review; mkdir -p "$OUT"
BASE=$(git rev-parse --abbrev-ref origin/HEAD 2>/dev/null || echo origin/main)
MB=$(git merge-base "$BASE" HEAD)
cat > "$OUT/prompt.md" <<EOF
このリポジトリの作業中の変更をコードレビューする。読み取りだけを行い、ファイルの編集・作成や git の書き込みは試みない。
対象は \`git diff $MB\`（$BASE からの分岐点と作業ツリーの差分）と、\`git status --short\` に出る未追跡の新規ファイル。
先に CLAUDE.md と AGENTS.md があれば読み、リポジトリの規約に照らして見る。
観点: 正しさ（境界値・null・エラー処理）、既存挙動への影響、セキュリティ、性能、テストが回帰を検出できるか。
報告は日本語で、冒頭に結論を3行。指摘ごとに 重大度(High/Medium/Low)・場所(ファイル:行)・失敗シナリオ・修正案・確信度 を書く。問題が無ければ「問題なし」と明記する。
EOF
${CLAUDE_PLUGIN_ROOT}/scripts/devin-readonly "$OUT/prompt.md" --export "$OUT/devin.json" > "$OUT/devin.md" 2> "$OUT/devin.err"
```

- `/simplify` の修正で消えた指摘は「対応済み」として扱い、残りだけを Claude の判断と分けて伝える
- 差分が無い、またはリポジトリに `.claude/no-devin-review` があるときは起動しない（コードが Cognition に送られるため、機密リポジトリでは opt-out の印に従う）
- 失敗したとき（`devin.md` が空、`devin.err` に `rejected a tool call`）は、その旨を一言添えて `/simplify` の結果だけで進める

## 出力と記録

- `--export <path>` で会話を ATIF 形式の JSON に書き出す。各ターン後に更新される
- export にはシステムプロンプトとツール定義が丸ごと含まれ、1 ファイルで数十 KB になる。読むときは `jq` で `agent.model_name` や `steps` を絞る

## セッションの継続

- セッションは作業ディレクトリ単位で保存される。`devin list --format json` は「そのディレクトリの」セッションだけを返す
- 直前の続きは `-c`。特定セッションは `-r <session-id>`。どちらも元と同じディレクトリで実行する
- `--model` を `-c` / `-r` と併用すると、再開した会話のモデルを切り替えられる
- 不要になったセッションは `devin rm --force <id-or-name>`。`--force` が無いと対話端末での確認を求めてエラーになる。プローブ実行で作ったセッションは消しておく

## 結果の提示

- Devin の出力はそのまま示す。要約する場合も判断と原文を分ける
- Claude 側の見解を添えるときは「Devin の出力」と「Claude の判断」を段落で分ける
- 差分を作らせた場合は `git status` と `git diff` で実際の変更を確認してから報告する。「書けた」だけを完了の根拠にしない

## 注意事項

1. **外部送信**: prompt と読ませたファイルは Cognition のサーバー（`server.codeium.com`）に送られる。チーム設定の Telemetry 欄は `devin auth status` で確認できる
2. **Claude Code 設定の取り込み**: 既定では `~/.claude/CLAUDE.md`（always-on ルール）、`~/.claude/skills`、`~/.claude.json` の MCP サーバを Devin が取り込む（`devin rules list` / `devin skills list` / `devin mcp list` で確認できる）。Devin に投げた prompt からそれらの MCP で外部サービスへ到達し得る。止めるには設定の `read_config_from.claude` を `false` にする（`devin-readonly` はこれを一時設定で行う）
3. **スキルの読み込み先**: Devin 専用のスキルは `~/.config/devin/skills` と `~/.agents/skills`（`devin skills paths`）。上記の取り込みが有効だと `~/.claude/skills` も見える
4. **設定の書き先**: Devin 自身の設定を作らせるときは `.devin/` と `~/.config/devin/` に置かせる。`.claude/` は互換読み込み専用で、Devin に書かせない
5. **診断**: 設定の不整合は `devin doctor` で確認する
