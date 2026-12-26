# クラウドセッションでの読み替え

`CLAUDE_CODE_REMOTE=true` のとき（claude.ai/code やプロジェクトのスレッド）だけ使う。Mac では読まない。
スキルとエージェントの手順のうち、次の部分だけを読み替える。書いていない部分は元の手順どおり。

## GitHub の操作

`gh pr` / `gh issue` / `gh stack` は GraphQL を使うため拒否される。`gh api`（REST）で行う。`{n}` は PR 番号。

| 元の手順 | クラウドでの手順 |
|---|---|
| `gh pr create` | ブランチを push し、`gh api repos/{owner}/{repo}/pulls -f title=… -f head=… -f base=… -F body=@<本文ファイル> --jq .html_url` |
| `gh pr view`（番号なし） | `gh api "repos/{owner}/{repo}/pulls?state=all&head={owner}:<ブランチ>"` で番号を得てから次の行へ |
| `gh pr view {n}` | `gh api repos/{owner}/{repo}/pulls/{n}`（マージ済みかは `merged` で見る。`mergeable` が null なら計算中。少し後に取り直す）。承認の状態は `pulls/{n}/reviews` |
| `gh pr checks {n}` | `gh api repos/{owner}/{repo}/commits/<head sha>/check-runs` と `…/commits/<head sha>/status`（`total_count` が 0 のときの `pending` は無視する） |
| `gh pr edit {n}` | `gh api -X PATCH repos/{owner}/{repo}/pulls/{n} -f title=… -F body=@<本文ファイル>` |
| `gh pr comment {n}` | `gh api repos/{owner}/{repo}/issues/{n}/comments -F body=@<本文ファイル>` |
| GraphQL の `reviewThreads` | `gh api repos/{owner}/{repo}/pulls/{n}/ccr/review_threads` |
| `gh pr ready {n}` | `gh api -X POST repos/{owner}/{repo}/pulls/{n}/ccr/ready_for_review` |

`gh pr` を実行したときのエラー文にも、使える経路が出る。表と食い違うときはエラー文に従う。

## スタック PR

`gh stack` は使えない。ローカルでブランチを積み、下の層から順に push して、PR の `base` に1つ下の層のブランチを指定して作る。GitHub 上の stack 表示は付かない。積み直しが要るときは、Mac で続けるかをユーザーに確認する。

## レビュー

- push 時レビュー: 裏で別の `claude` を起動できない（コンテナ内では未サインイン）。フックが `[push-review]` で範囲を渡すので、`dev-flow:code-reviewer` サブエージェントに渡す。
- Devin レビュー: 自動では起動しない。

## レビュー到着の待ち方

`subscribe_pr_activity` ツールがあれば、その PR を購読してターンを終える。届いたイベントごとに babysit を起動する。なければ、レビューが来たら呼んでほしいとユーザーに伝える。`/loop` やポーリングは使わない。
