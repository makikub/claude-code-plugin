---
name: commit
description: 変更をコミットしてプッシュする
---

## コンテキスト

- **ブランチ**: !`git branch --show-current`
- **変更サマリ**: !`git diff --stat`
- **ステージング状態**: !`git status --short`
- **直近コミット**: !`git log --oneline -5`

# Commit & Push Skill

変更をコミットしてプッシュする。

## 使い方

```
/dev-flow:commit
/dev-flow:commit 簡単な説明
```

## ワークフロー

### Step 1: 変更確認
```bash
git status
git diff
git log --oneline -5  # コミットメッセージのスタイル確認
```

### Step 2: ステージング
すべての変更をステージング（必要に応じて選択的に）
```bash
git add <files>
```

### Step 3: コミットメッセージ作成
- **形式**: Conventional Commits（feat/fix/chore/docs/refactor）
- **言語**: 日本語
- **Co-Author**: ハーネスが指定する attribution 行をそのまま末尾に付ける（指定がなければ付けない）
- **What + Why**: 件名で「何を」、本文で「なぜ」を必ず含める
- **却下した選択肢**: 他の方式を試して不採用にした場合、その理由を本文に1行書く
- **意図の記録**: git log / git blame で将来の自分やLLMが変更意図を辿れることを意識する

```bash
git commit -m "$(cat <<'EOF'
<type>: <日本語で短い説明>

<なぜこの変更が必要か>
<別の方式を却下した場合はその理由>

<ハーネスが指定する attribution 行（指定がなければ付けない）>
EOF
)"
```

### Step 4: プッシュ
```bash
git push origin <branch>
```

**注意**: プッシュの権限がない場合は、ユーザーに手動実行を案内する。

## コミットタイプ

| Type | 用途 |
|------|------|
| feat | 新機能 |
| fix | バグ修正 |
| chore | 雑務（依存関係更新など） |
| docs | ドキュメント |
| refactor | リファクタリング |
| test | テスト追加・修正 |
| style | フォーマット変更 |

## 注意事項

- 変更内容を確認してから適切なコミットメッセージを作成する
- 複数の無関係な変更がある場合は分割を提案する
- センシティブな情報（.env、credentials等）が含まれていないか確認する
