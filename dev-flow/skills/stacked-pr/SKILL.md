---
name: stacked-pr
description: 完成済みの変更を「1つの意味単位＝1PR」に切り分け、gh stack で GitHub の Stacked PR として提出する。「stacked pr」「スタックPR」「PRを積んで」「stackで出して」「gh stack」などのトリガーで使用。単発PRは create-pr。
argument-hint: "[--base <trunk>] [--dry-run] [--draft]"
---

# Stacked PR Skill

依存関係のある複数の変更を、それぞれ**変更内容が一意なPR**のまま保ったまま GitHub の Stacked PR として提出する。

## このスキルの立ち位置

| スキル | 使う場面 |
|---|---|
| `/dev-flow:create-pr` | 変更が1つの意味単位に収まる。単発PR |
| **`/dev-flow:stacked-pr`** | 変更が複数の意味単位に分かれ、**かつ依存がある**。積んで出す |

## 前提

> クラウド（`CLAUDE_CODE_REMOTE=true`）では `gh stack` と `gh pr` が使えない。先に `${CLAUDE_PLUGIN_ROOT}/references/cloud.md` を読み、該当する手順を読み替える。

- `gh extension install github/gh-stack`（未導入なら**ユーザーに確認してから**入れる。環境変更のため）
- `gh stack --version` で確認。本スキルは v0.1.0 の実挙動に基づく

---

## 分割単位の判断基準

**測る基準は「変更内容が一意か」。行数やファイル数は判断に使わない。**（[Findy: プルリクエスト](https://lib.findy.co.jp/ja/development/pull-request)）

- 1万箇所の関数リネーム → 大規模でも**変更内容が一意なので1PR**
- 20行のバグ修正 + ついでの無関係なリファクタ → **2つの変更が混在しているので分割**
- データ取得・加工・描画をまとめて実装 → **異なる変更内容の混在なので分割**

**迷ったら小さい方を選ぶ。** 小さく作って後から束ねる方が、大きく作って割るより簡単。

Stack の本領は「依存する変更どうしを1つの大きな差分に束ねずに済む」ことにある。依存があることは1PRにまとめる理由にならない。

### 意味単位の切り出し方（この順で疑う）

1. **バグ修正 vs その副作用の予防** — 「直したら別の不整合が生まれる」なら別PR。レビュアーが「なぜここも触るのか」を独立して判断できる
2. **仕組みの追加 vs 適用** — ヘルパー/型/スキーマの導入と、それを使う側の変更
3. **挙動を変えない変更 vs 変える変更** — リネーム・移動・整形は必ず別PR
4. **本体 vs テストだけの拡充** — 本体に付随するテストは同PR。既存の穴を埋めるテストは別PR
5. **層** — スキーマ → ロジック → 出力/UI

### やってはいけない切り方

- **層ごとに機械的に割る** — 「main の変更」「test の変更」で割ると、どのPRも単体で意味を成さない
- **1PRが単体でビルド/テストできない** — その境界は意味単位ではない。下の層に寄せる
- **PRを分けるために実装を分ける** — 下記のとおり**完成させてから分ける**

---

## ワークフロー

### Step 0: 完成状態を先に作り、退避する

**重要**: 分割を意識しながら実装しない。まず**全部入りで完成させ、テストを通し切る**。そのあとで下から積み直す。

理由: 分割しながら実装すると各層でテストが中途半端になり、「合計が本当に検証済みの状態と一致するか」を最後に保証できない。

```bash
S="$SCRATCHPAD"   # セッションのスクラッチパッド。無ければ mktemp -d
# 変更したファイルを完成状態のまま退避
cp <changed-file> "$S/final-<basename>"
git diff > "$S/full.patch"
```

退避したものが**唯一の正解**。Step 4 でこれと突き合わせる。

### Step 1: base を確定する

```bash
git fetch origin <trunk> --quiet
gh repo view --json defaultBranchRef --jq '.defaultBranchRef.name'   # trunk がこれと違うなら --base 必須
git rev-parse <trunk> origin/<trunk>                                  # ローカルが遅れていないか
```

ブランチは必ず `origin/<trunk>` から切る。ローカル trunk は自動 push 等で未 push を抱えていることがあり、そこから分岐すると無関係なコミットが混入する。

### Step 2: 分割案をユーザーに提示して承認を得る

```
## 分割案 (N PRs)

1/2  <ブランチ名>  base: <trunk>
     <一意な変更内容を1行で>
     依存: なし / 単体でテスト可能か: Yes

2/2  <ブランチ名>  base: 1/2 のブランチ
     <一意な変更内容を1行で>
     依存: 1/2 の <symbol> に**コンパイル依存**（単独マージ不可）
```

各層について必ず書く:
- **なぜこの境界なのか**（上の「意味単位の切り出し方」のどれか）
- **単独でビルド/テストが通るか**
- **単独マージ可否**

依存が「あったら便利」程度なら、それは分ける理由であって積む理由ではない。**積むのは実際にコンパイル依存/論理依存があるときだけ。** 独立しているなら trunk 直の並列PRにする。

3段を超える stack は警告する。1段目の rebase で全体が揺れ、レビュー負荷も跳ね上がる。

`--dry-run` ならここで停止。

### Step 3: 下から積む

#### 3-1. 最下層ブランチを作って stack 初期化

```bash
git checkout -b <branch1> origin/<trunk>
gh stack init --base <trunk> <branch1>     # 既存ブランチは adopt される
```

`--base` を省くとリポジトリのデフォルトブランチが trunk になる。develop 運用などでは明示する。

#### 3-2. その層の変更だけを作業ツリーに載せる

完成状態から**上の層の分を戻す**のが確実（下の層を作り直すより差分が読める）。

```bash
cp "$S/final-<basename>" <path>          # 完成状態を復元
# → 上位層のhunkだけを Edit で元に戻す
```

#### 3-3. その層だけでテストを通す

**各層は単体で緑であること。** 途中の層でマージが止まってもビルドが壊れないための条件であり、stack の前提。

落ちたら次の層に進まず、境界の切り直しを検討する。

#### 3-4. コミット

- What + Why を含める。却下した選択肢があれば理由を1行
- **`git add -A` / `git add .` は使わない**（リポジトリの hook でブロックされることがある）。ファイルを個別指定する
- 長文メッセージは `git commit -F -` + heredoc

```bash
git add <file1> <file2>
git commit -F - <<'EOF'
<type>: <what>

<why>
EOF
```

#### 3-5. 次の層を積む

```bash
cp "$S/final-<basename>" <path>          # 完成状態を復元 → 差分がちょうどこの層の分になる
git add <file1> <file2>
gh stack add <branch2>                   # ステージ済み変更を保持したまま上に積む
git commit -F - <<'EOF'
...
EOF
```

`gh stack add -Am "<msg>" <branch>` でコミットまで一気にもできるが、`-m` は1行メッセージ向け。What/Why を書くなら上記のように分ける。

### Step 4: 合計が完成状態と一致することを検証

**このスキルで最も重要な検証。** ここを飛ばすと、分割中に混入した取りこぼしに気づけない。

```bash
diff "$S/final-<basename>" <path>              # 空であること
git diff origin/<trunk> --stat                 # Step 0 の full.patch と一致すること
gh stack view --short
```

一致しなければ**提出せずに**原因を潰す。

### Step 5: 提出

`gh stack submit` は**対話エディタが既定**で、この環境では使えない。`--auto` で非対話にするが、**自動生成タイトル + draft** になる。

```bash
gh stack submit --auto        # push + PR作成 + GitHub上に stack 生成
```

そのあとタイトルと本文を整える:

```bash
gh pr edit <n> --title "<title> (1/2)" --body-file "$S/pr<n>-body.md"
gh pr ready <n>               # --draft 指定時はスキップ
```

**本文は必ず `--body-file`。** 5KB超の文字列をツールパラメータへ直接入力すると全角括弧などが半角へ正規化されることがある。

投稿後、本文を取り直して差分検証する:

```bash
gh pr view <n> --json body --jq .body > "$S/posted-<n>.md"
diff "$S/pr<n>-body.md" "$S/posted-<n>.md"    # 末尾改行1つ差までは許容
```

push 完了は独立コマンドで再確認:

```bash
git rev-parse <branch>; git rev-parse origin/<branch>
gh pr view <n> --json number,baseRefName,isDraft,url
```

### Step 6: レビュー対応

全層の PR 番号を下から順に `/dev-flow:babysit` に渡し、レビューコメントの確認と対応までを続けて行う。修正は最下層に入れて上の層を積み直す手順、force push 前のユーザー確認、返信の順序は babysit 側に定義してある。待ち方は `/dev-flow:babysit` の「PR 作成直後に呼ぶとき」に従う。

### Step 7: レポート

stack ツリー、各PRのURL・base・差分規模、単独マージ可否、レビュー対応の状況（対応・見送り・保留の件数、未着のレビュー）、残作業を報告する。

---

## PR本文に stacked 特有で書くこと

各PRの**冒頭**に置く:

```markdown
> **Stacked PR (2/2)** — base は #<下の層> です。レビューは #<下の層> とセットでお願いします。
> 単独マージ不可（#<下の層> で追加した `<symbol>` に依存）。
```

最下層には「このPRがスタックの土台。上に #<上の層> が積まれている」。

さらに:
- **「やらないこと」に上の層を書く** — なぜこのPRに含めなかったかをレビュアーが判断できる
- **上の層とセットでマージが必要なら明記する** — 「番号だけ消すと不整合が残る」類の関係は、下の層の本文にも書く
- テスト結果は「この層単体」と「stack 全体」を分けて書く

---

## gh stack コマンド（v0.1.0 実測）

`--help` で裏取り済みの挙動のみ記載。

| コマンド | 挙動 | 非対話での注意 |
|---|---|---|
| `init [--base <trunk>] <branches...>` | stack 作成。既存ブランチは adopt。複数指定で多層を一括作成 | — |
| `add [branch] [-A\|-u] [-m <msg>]` | 現在の上に1層追加。ステージ済み変更は保持される。`-m` なしで `-A/-u` 使用時は**エディタが開く** | `-m` を付けるか、コミットは別途 `git commit` |
| `submit [--auto] [--open]` | push + PR作成/更新 + GitHub上の stack 生成 | **既定は対話エディタ**。`--auto` 必須。`--auto` は draft 作成、`--open` で ready |
| `view [--short] [--json]` | stack をツリー表示（`○` open / `✓` merged / `◎` queued / `⚠` 要rebase） | — |
| `push [--remote]` | ブランチのみ push。per-branch `--force-with-lease`、**非アトミック** | 一部拒否されうる。再実行で回復 |
| `sync` | fetch → trunk 追従 → カスケード rebase → アトミック push → PR状態同期 | 分岐があると**非対話では中断**（安全側）。競合時は全ブランチを元に戻し `rebase` を促す |
| `rebase [--downstack\|--upstack\|--no-trunk\|--continue\|--abort]` | 各層が下層の tip を含むようカスケード rebase | — |
| `merge [<stack-no>\|<pr-no>] [-y] [--squash\|--merge\|--rebase]` | 選んだPRまでを**アトミックに**一括マージ（1つでも失敗したら全部失敗） | **非対話端末では確認なしで stack 全体がマージされる。`-y` 相当。必ずユーザー承認を取ってから実行** |
| `checkout <stack-no>\|<pr-no>\|<url>\|<branch>` | stack を取得してチェックアウト。ローカル未追跡でも GitHub から復元 | 引数なしは**対話ピッカー**。必ず引数を渡す |
| `modify` | 並べ替え/fold/drop/rename の**対話TUI専用** | **使用不可**。手動 rebase で代替 |
| `unstack [<stack-no>] [--local]` | stack 解除。`--local` はローカル追跡のみ削除 | — |
| `link <branch\|pr\|url>...` | ローカル追跡なしで既存PRを stack 化（bottom→top順）。先頭に stack 番号を渡すと既存 stack への追加 | 別ツールで作ったブランチ群を後から stack 化するとき |

### マージ順序

上（最新の ready なPR）からマージすると、その下の未マージ層もまとめて着地する。**下の層を先に部分マージすると、上のPRは自動で rebase / retarget される**ので、依存の強い stack では上からまとめる方が事故が少ない。

`merge` は非対話で確認を飛ばすため、**実行前に必ず「どこまでマージするか」をユーザーに確認する**。

---

## 落とし穴

- **`gh stack submit` を素で叩く** — 対話エディタで固まる。必ず `--auto`
- **`--auto` で作ると draft** — ready にするのを忘れると誰にもレビューされない
- **`gh stack merge` を非対話で叩く** — 確認なしで stack 全体がマージされる
- **`gh stack modify` / 引数なし `checkout`** — TUI で固まる
- **base を確認せずに作る** — trunk がデフォルトブランチでないリポジトリがある
- **ローカル trunk から分岐** — 未 push コミットが混入する。`origin/<trunk>` から切る
- **分割しながら実装** — 合計が検証済みの状態と一致する保証を失う
- **本文をツールパラメータに直書き** — 全角が半角に正規化されることがある。`--body-file` を使い、投稿後に取り直して diff
- **層の途中でテストを省略** — マージが途中で止まったときに壊れたコードが trunk に載る

## 他スキルとの連携

| スキル | 役割 |
|---|---|
| `/simplify` | 提出前のセルフレビュー。**Step 0 の完成状態を作った直後**に走らせる |
| `/code-review` | バグ探索。同じく Step 0 の完成状態に対して |
| `/dev-flow:create-pr` | リポジトリのPRテンプレート準拠の本文生成。各層の本文作成を委譲できる |
| `/dev-flow:babysit` | 提出後の CI / レビュー対応（Step 6） |
