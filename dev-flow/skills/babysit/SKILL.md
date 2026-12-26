---
name: babysit
description: PRをmerge-ready状態に保つ。コメント対応・コンフリクト解消・CI修正を1パスで実行する。PR を作成した直後にも呼び、レビュー対応までを PR 作成と1セットにする。「babysit」「PRお守り」「PR見守って」などのトリガーで使用。`/loop 10m /dev-flow:babysit` でレビュー到着・CI待ちを含む継続監視が可能。
argument-hint: "[PR番号...] [push 承認済み]"
---

# Babysit PR (薄いラッパー)

このスキルは **`babysit` サブエージェント** への委譲ラッパーです。本体の手順はサブエージェント定義 (`${CLAUDE_PLUGIN_ROOT}/agents/babysit.md`) に書かれています。

## 委譲先

- サブエージェント名: `dev-flow:babysit`
- 役割: PR の状態確認・コメント対応・コンフリクト解消・CI 修正を1パスで実行し、サマリーだけメインに返す

## 実行手順 (メインがやること)

1. **`Agent` ツールで `subagent_type: dev-flow:babysit` を起動する**
   - `prompt` には対象 PR を書く。引数があれば PR 番号を明示し（例: `"PR #1234 を babysit してください"`）、なければ `"現在のブランチの PR を自動検出して babysit してください"` とする
   - ハーネスが指定しているコミット用の attribution 行（`Co-Authored-By` など）を `prompt` にそのまま添える
2. **サブエージェントから返ったサマリーをそのまま表示する**
   - 中間ログや詳細出力はサブエージェント内に閉じている。メインは結果だけ受け取る
3. **`REQUIRES_USER_CONFIRMATION:` が含まれる場合は `AskUserQuestion` でユーザーに確認**
   - 確認後、必要なら再度 `babysit` サブエージェントを起動する
   - stack の積み直し後の push を承認されたら、`prompt` に `push 承認済み` を付けて再起動する。返信はその起動で投稿される

## PR 作成直後に呼ぶとき

PR を作ったら（`/dev-flow:create-pr`・`/dev-flow:stacked-pr`・素の `gh pr create` のどれでも）、レビュー対応までを同じ作業として扱う。PR の URL を報告しただけでターンを終えない。

1. 作成直後に1回 babysit を起動する。stack は全層の PR 番号を下から順に渡す。この時点ではレビューが未着のことが多く、サマリは「レビュー到着待ち」になる
2. レビューの到着を待つ仕組みを、実行環境に応じて用意する。自分で `sleep` や `gh pr checks --watch` のポーリングはしない

| 環境 | 待ち方 |
|---|---|
| Claude デスクトップアプリ（`mcp__ccd_pr__*` がある） | `get_status` で PR が bind されているか確かめ、無ければ `bind_pr`。そのうえで `set_monitor` の `auto_fix`（コメント対応のスイッチと同じ）を有効にするかをユーザーに確認する。有効にすると、レビューコメント・CI 失敗・コンフリクトでアプリがセッションを起こすので、そのたびに babysit を起動する。1セッションに bind できるのは1 PR なので、stack は最上層を bind し、起こされたら全層を渡す |
| クラウド（`CLAUDE_CODE_REMOTE=true`） | `${CLAUDE_PLUGIN_ROOT}/references/cloud.md` の「レビュー到着の待ち方」に従う |
| CLI（`mcp__ccd_pr__*` が無い） | `/loop 10m /dev-flow:babysit <PR番号...>` の実行をユーザーに提案する。ループはユーザーが起動する |

3. 「全軸クリア」になるか、ユーザーが止めるまでを1セットとする。報告では、対応・見送り・スコープ外・保留の件数と、未着のレビュー（Copilot・定期の `/code-review`）の有無を分けて書く

## なぜサブエージェント経由か

- **`/loop 5m /dev-flow:babysit` での繰り返し起動時、毎回 PR 詳細・gh コマンド出力がメインに流れない** (Context Rot 対策)
- メインは「修正したか/差し戻しか」のサマリだけ把握すればよい
- サブエージェントの限定ツールセットで動くので、メインの権限・コンテキストを汚さない

## 使い方 (ユーザー視点)

```
/dev-flow:babysit              # 現在のブランチの PR を自動検出
/dev-flow:babysit 1234         # PR 番号を指定
/dev-flow:babysit 1234 1235    # stacked PR（下の層から）
/loop 10m /dev-flow:babysit    # 10分間隔でループ監視
```
