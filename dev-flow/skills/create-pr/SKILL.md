---
name: create-pr
description: プロジェクトのPRテンプレートに従って、プルリクエストを作成する
---

## コンテキスト

- **ブランチ**: !`git branch --show-current`
- **リモート状態**: !`git status --short -b`
- **コミット履歴**: !`git log --oneline -10`
- **変更サマリ**: !`git diff --stat HEAD~10 2>/dev/null || git diff --stat`

# Create PR Command

プロジェクトのPRテンプレートに従って、プルリクエストを作成します。

## 実行手順

> クラウド（`CLAUDE_CODE_REMOTE=true`）では `gh pr` などが使えない。先に `${CLAUDE_PLUGIN_ROOT}/references/cloud.md` を読み、該当する手順を読み替える。

1. 現在のブランチ情報とコミット履歴を確認
2. 変更内容を分析して「やったこと」を生成
3. 会話履歴から「なぜやるか」「やらないこと」を推測して提案
4. チケット情報やその他必要事項を対話形式で確認
5. PRテンプレートを埋めてGitHubにPR作成
6. 作成した PR を `/dev-flow:babysit` に渡し、レビューコメントの確認と対応までを続けて行う。待ち方は `/dev-flow:babysit` の「PR 作成直後に呼ぶとき」に従う

## 対話項目

- チケット URL（Jira、GitHub Issue など。テンプレートに欄があれば）
- QA 環境の URL（テンプレートに欄があれば）
- 動作確認した環境
- Refs（参考情報）
- 提案された「なぜやるか」「やらないこと」の確認・修正
- チェックリストの手動確認項目

## 作成後の Devin レビュー

`gh pr create` が成功すると、PostToolUse hook（`${CLAUDE_PLUGIN_ROOT}/scripts/devin-pr-review-dispatch.sh`）が Devin CLI の読み取り専用レビューを裏で起動する。このスキルの側で Devin を呼ぶ必要はない。

- 結果は数分後、次のプロンプト送信時に `[push-review]` として届く。結論と High/Medium の指摘を要約し、原文（`~/.claude/push-reviews/<repo>__<日時>__devin-pr<N>/devin.md`）の場所を添えて伝える
- PR へのコメント投稿は、ユーザーが求めたときだけ行う
- 判断済み事項を足して再レビューするときは、箇条書きのファイルを作って `--decided` で渡す
  ```sh
  ${CLAUDE_PLUGIN_ROOT}/scripts/devin-pr-review-run.sh "$(git rev-parse --show-toplevel)" "$(git rev-parse HEAD)" <PR URL> <出力先> --decided ./decided.md
  ```
- 起動しない条件: 環境変数 `DEVIN_PR_REVIEW=0`、Devin のアカウントを使い分けているのにこのリポジトリのプロファイルが決まらない（`/dev-flow:devin-cli` の「アカウントの使い分け」）、リポジトリに `.claude/no-devin-review` がある、`gh pr create` を `run_in_background` で実行した（出力から PR URL を取れない）
- prompt と diff、Devin が読んだファイルは Cognition のサーバーへ送られる。機密を扱うリポジトリでは `.claude/no-devin-review` を置く
