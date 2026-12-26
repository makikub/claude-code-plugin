---
name: delegate
description: "Claude Code を指揮役にして、作業を Codex CLI（codex）、Antigravity CLI（agy、Gemini）、Grok Build CLI（grok、旧 Cursor CLI）へ非対話で渡し、結果と差分を検証して取り込む。「Codexに任せて」「Geminiに投げて」「Grokに」「Cursorに」「agyで」「ワーカーに委譲」「別モデルにやらせて」「delegate」などのトリガーで使用。Devin（クラウドは worker-kit:devin-cloud、手元の CLI は dev-flow:devin-cli）と Copilot（work-kit:copilot-cli）の呼び出しは対象外。"
---

# delegate

Claude Code が指揮役になり、Codex・agy・grok のどれかをワーカーとして1回ずつ動かす。ワーカーへの指示と結果の検証は Claude が持ち、ワーカーは渡された範囲の作業だけを行う。

実測環境: codex-cli 0.177.4、agy 1.5.30、grok 2.0.21（2026-12-13、Mac mini）。挙動が違うときは `codex exec --help`、`agy --help`、`grok --help` を優先する。

grok は Grok Build CLI。2026年11月に Cursor が Grok Build へ改名され、旧 Cursor CLI（`cursor-agent` / `agent`）と旧 Grok CLI はこの `grok` 1本に統合された。Grok のモデルも Cursor・他社のモデルも `--model` で選ぶ（一覧は `grok models`）。

## 前提

`CLAUDE_CODE_REMOTE=true`（クラウドセッション）なら、先に `${CLAUDE_PLUGIN_ROOT}/references/cloud.md` を読む。CLI の導入とログインの手順がこの節と違う。

- `codex`・`agy`・`grok` は `~/.local/bin/`。認証は `codex login status` と `grok whoami` が `Logged in`、agy は `agy -p "ok" --output-format json` が `"status":"SUCCESS"` を返すこと。切れていたらユーザーに `codex login` / `agy login` / `grok login` を依頼する（ブラウザ認証）
- Bash には `dangerouslyDisableSandbox: true` を付ける（ネットワークが要る）。所要は数十秒から数分なので、`timeout` を明示するか `run_in_background` で回す
- ワーカー自身のモデルと推論量は各 CLI の設定（`~/.codex/config.toml`、agy の設定）が唯一の真実。ユーザーが名指ししたときだけ `--model` を渡す
- ワーカーは各自のスキル（`~/.codex/skills`、`~/.gemini/config/skills`、`~/.grok/skills`、リポジトリの `.agents/skills`）と `AGENTS.md`・`GEMINI.md` を読む。Claude 用の `CLAUDE.md` は読まれないので、守らせたい規約は指示文に書く
- grok は既定で Claude Code の設定（`~/.claude` の CLAUDE.md・スキル・フック・プラグイン）も読み込む。ワーカーに指揮役の設定を持ち込まないよう、`~/.grok/config.toml` の `[compat.claude]` を全部 false にし、Claude のプラグインを `[plugins] disabled` に並べてある。Claude Code にプラグインを足したら `disabled` にも足し、`grok inspect` で `(user, enabled)` のプラグインが残っていないことを確かめる

## 呼び出し

必ず `${CLAUDE_PLUGIN_ROOT}/scripts/run-worker` を通す。権限の組み合わせと結果の回収をここにまとめてある。

```bash
OUT=<scratchpad>/delegate/<短い名前>-$(date +%H%M%S); mkdir -p "$OUT"
cat > "$OUT/task.md" <<'EOF'
<指示文>
EOF
"${CLAUDE_PLUGIN_ROOT}/scripts/run-worker" codex --mode write --cd <作業ディレクトリ> \
  --prompt-file "$OUT/task.md" --out "$OUT/run" --timeout 900
```

| 引数 | 意味 |
|---|---|
| 1つ目 | `codex`・`agy`・`grok` のどれか |
| `--mode read` | 既定。編集させない（調査・レビュー・質問） |
| `--mode write` | 作業ディレクトリ内の編集とコマンド実行を許す |
| `--cd` | ワーカーの作業ディレクトリ。省略時はカレント |
| `--timeout` | 秒。既定 900 |
| `--model` | ユーザーが名指ししたときだけ |
| `--no-update` | 起動前の最新化を飛ばす（急ぐとき。環境変数 `RUN_WORKER_NO_UPDATE=1` でも同じ） |

`<out>` に `result.md`（最終応答）、`diff.patch`（実行前後の差分。既存の未コミット変更は含まない）、`meta.json`（終了コード・所要秒数・変更ファイル数・更新前後の版）、`raw.log`、`update.log` が残る。

起動の直前に毎回 `<cli> update` で最新化する。更新に失敗しても止めずに今の版で動かし、`meta.json` の `update` が `failed` になる。grok には実行中の自動更新を止める `--no-auto-update` を付ける。

mode ごとの権限（実測）:

| mode | codex | agy | grok |
|---|---|---|---|
| read | `-s read-only -c approval_policy=never`。読み取りコマンドは使える | `--mode plan --sandbox`。編集もコマンド実行も拒否され、ファイルを読むだけになる | `--permission-mode plan --sandbox enabled`。編集は拒否される |
| write | `-s workspace-write -c approval_policy=never`。テスト実行も通る | `--mode auto --sandbox`。作業ディレクトリ外への書き込みは拒否される | `--permission-mode auto --sandbox enabled`。テスト実行は通り、作業ディレクトリ外への書き込みは拒否される |

- codex は `approval_policy=never` を外すと、ユーザー設定の自動承認で read-only でも書き込みが通る（実測）。ラッパーを使わず素で呼ぶときもこの2つを必ず組で付ける
- agy の read はコマンドを使えないので、`rg` や `git log` が要る調査は codex に回すか、必要な出力を指示文に貼る
- 作業ディレクトリ外への書き込みや全権限（`--dangerously-*`）は、ユーザーが明示したときだけ。ラッパーでは提供しない

## どちらに渡すか

ユーザーがワーカーを名指ししたらそれに従う。指定が無いときの目安:

- **codex**: コードの修正・テストを回しながらの実装・リポジトリ横断の調査。read でもコマンドが使える
- **agy**: 別の視点が欲しいレビューや設計の相談、文章の下書き、Gemini の知識が効く調査
- **grok**: Grok のモデルで試したいとき、Cursor で使っていたモデル（composer など）や他社モデルを `--model` で選んで動かしたいとき
- 同じ問いを複数に read で投げ、答えを突き合わせるのも有効。並列に走らせるときは同じディレクトリに write で2つ同時に入れない（編集が衝突する）。write を並列にするなら worktree を分ける

## 指示文の書き方

ワーカーは会話の経緯を知らない。指示文だけで完結させる。

1. 目的（何のために、何が済めば完了か）
2. 範囲（触ってよいファイル・ディレクトリ、触ってはいけないもの）
3. 守る規約（CLAUDE.md にしかない約束は書き写す）
4. 検証の仕方（走らせるテストやコマンド）
5. 報告の形（結論、変更ファイル、実行した検証と結果、未完了・不確かな点）
6. git の commit・push・ブランチ操作をしないこと（指揮役が行う）

## 結果の検証（必ず行う）

ワーカーの報告は主張であって証拠ではない。

1. `meta.json` の `exit_code`・`timed_out`・`result_empty` を見る。`worker_status`（agy は `SUCCESS`、grok は `end_turn`）が正常でも、`denied.txt` があれば権限で止まった箇所がある。grok の `result.md` は途中経過の文も含むので、末尾の報告を読む
2. write のときは `diff.patch` を読み、依頼範囲の外を触っていないか、報告と差分が一致するかを確かめる。`changed_files` が 0 なら何も変わっていない
3. テストや動作確認は Claude 側でもう一度走らせる。ワーカーの「通った」だけで完了にしない
4. 範囲外の変更や誤りは、同じワーカーに指示を足して再実行するか、Claude が直す。差分を捨てるときは `git checkout -- <file>` などで対象を絞り、ユーザーの未コミット変更を巻き込まない

ユーザーへの報告では、どのワーカーに何を渡したか、Claude が検証した内容、ワーカーの主張のうち未検証のものを分けて書く。

## 失敗時

| 症状 | 対処 |
|---|---|
| `exit_code` 127 | CLI が無い。`~/.local/bin` を確認する |
| `exit_code` 124 / `timed_out` | 指示を分割するか `--timeout` を延ばす |
| `raw.log` に認証エラー | ユーザーに `codex login` / `agy login` / `grok login` を依頼する |
| `denied.txt` に `command` | read で動かしている。write にするか codex に回す |
| `update` が `failed` | `update.log` を読む。続けて動いているので急ぎでなければ後で手で更新する |
| `result_empty` だが差分はある | 応答だけ欠けた。差分を検証して扱う |
