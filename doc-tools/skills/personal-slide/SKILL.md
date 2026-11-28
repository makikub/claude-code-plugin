---
name: personal-slide
description: 個人の登壇・LT用のMarpスライドを生成する。Tokyo Night Dark / Light の2テンプレートから用途に応じて選択。「登壇スライド」「LTスライド」「プレゼン作成」「personal-slide」などのトリガーで使用。
---

# personal-slide

個人の登壇・LT用のMarpスライドを生成するスキル。

## トリガー

- `登壇スライド`, `LTスライド`, `プレゼン作成`, `personal-slide`

## テーマ選択

2種類のベーステンプレートから選ぶ。迷ったら用途で判断する。

| テンプレート | ファイル | 向き | 雰囲気 |
|-------------|----------|------|--------|
| Tokyo Night Dark | `templates/dark-base.md` | 技術カンファ・深夜LT | エンジニア寄り・暗い会場映え |
| Light | `templates/light-base.md` | 勉強会・MeetUp登壇・配布資料 | 明るい会場・スクリーンショットと相性◎ |

両テンプレートでパターンは共通。違うのは配色・フォントウェイト・`em` の意味づけのみ。

## ワークフロー

### Phase 1: コンテンツ分析

入力（テキスト、メモ、ブログ記事など）を分析し、スライド構成を決定する。

**ルール（情報予算）:**

人間が1枚のスライドから受け取れる情報量は少ない。予算は数値で守る（「簡潔に」のような曖昧指示は守れないため）。

- 1スライド1メッセージ。メッセージは口頭で言い切れる1文（40字以内）に絞る
- 箇条書きは最大4項目・各項目は折り返さない1行（目安25字）
- 読ませる段落文章を書かない。詳細は語りで補うか appendix スライドへ逃がす
- 5分LTは本編10枚以内（1枚30秒）。収まらない内容は削るか appendix へ
- 図表は仕組み（因果・構造・流れ）を示すときだけ使う。箇条書きの言い換え図は作らない
- 文字だけのスライドが3枚続いたら、図・数値強調・引用のパターンを挟む
- **5分LT**では `transition: fade` + `*` フラグメントで語りのテンポに合わせる

### Phase 2: テンプレート選択

用途に応じて `templates/` から1つ選び、frontmatterをコピーする。`footer` の `{{FOOTER_TEXT}}` をイベント名や決め台詞に置換する。

### Phase 3: パターン選択

`patterns/` からスライドごとに適切なパターンを選択する。

**テキスト中心のパターン（両テーマ共通）:**

| パターン | ファイル | 用途 |
|----------|----------|------|
| タイトル（シンプル） | `title.md` | 表紙（会場名なし） |
| タイトル（会場名kicker付） | `title-with-venue.md` | 表紙（MeetUp等でイベント名を強調） |
| コンテンツ | `content.md` | 一般的な説明 |
| ハイライト | `highlight.md` | 重要な主張、所感 |
| 2カラム | `two-column.md` | 比較、Before/After |
| 引用 | `quote.md` | 名言、重要な発言 |
| 数値強調 | `stats.md` | KPI、インパクトのある数字 |

**画像・自己紹介系パターン（Light推奨、dark-baseでも使用可）:**

| パターン | ファイル | 用途 |
|----------|----------|------|
| 自己紹介 | `intro-photo.md` | テキスト左・人物写真右 |
| 図1枚 | `figure-right.md` | テキスト上・画像下（フル幅）。画像後にul追加で画像左・補足右に化ける |
| 図2〜3枚 | `figure-tight-right.md` | 上テキスト、下に画像2枚横並び。3枚目は下段全幅 |
| 図＋注釈 | `figure-stack-caption.md` | 片方に出典キャプションを添えて2枚並列 |
| まとめ+QR | `figure-qr.md` | 最終スライド直前。発信チャネルへの誘導 |

### Phase 4: スライド生成

1. 選んだテンプレートの frontmatter をスライドファイル冒頭にコピー
2. パターンを順に配置し、変数を置換
3. 画像は `./images/{スライド名}/` に配置（相対パス参照）
4. 生成後、全スライドを Phase 1 の情報予算と突き合わせる。超過したスライド（メッセージ2文以上・箇条書き5項目以上・段落文章あり）は削るか appendix へ移してから完成とする

### Phase 5: プレビュー

```bash
# プロジェクトに slide:preview の npm スクリプトがある場合
npm run slide:preview -- slides/<slug>.md

# 単発の Marp CLI
marp <ファイル> --html --output /tmp/slide-preview.html && open /tmp/slide-preview.html
```

## 制約・コーディング規約

### 視認性
- フォントサイズは18pt未満にしない（登壇時の視認性）
- アクセントカラーは1スライドあたり最大2色
- 画像プレースホルダが必要な場合は `<!-- 画像: 説明 -->` で明示

### 強調の使い分け（Lightテンプレ）
- `**太字**` = `strong`（黒太字）: 固有名詞・キーワード
- `*斜体*` = `em`（赤太字、斜体にはならない）: 言いたいポイント
- `<span class="kicker">` / `<span class="label">`: mono体の小見出し

### Marp固有の罠
- `style:` ブロック内に `#` や `##` を書かない（YAMLが壊れる）
- 画像行の**直後**に `---` だけを置くと画像がh2化する。スライド区切りの前に必ず空行1行
- `<!-- _class: foo -->` はそのスライドだけにclass付与、`<!-- _footer: "" -->` で個別にフッター消去
- `figure-tight-right` で3枚目を置くと `:has(> p:nth-of-type(3))` で上段の画像高さが自動縮小される
- `figure-right` の画像後にsection直下のul（`- 〜`）を追加すると、自動で画像左・ul右の2段レイアウトに化ける（`:has(> ul)` で分岐）

### 画像レイアウトの選び方
- 1枚だけ見せたい → `figure-right`
- 2枚並べて比較 → `figure-tight-right`（3枚目の小画像で出典や補足も可）
- 片方に出典注釈 → `figure-stack-caption`
- 最終スライドでQR誘導 → `figure-qr`

## ディレクトリ構成

```
personal-slide/
├── SKILL.md
├── templates/
│   ├── dark-base.md              # Tokyo Night Dark
│   └── light-base.md             # Light（画像レイアウト対応）
└── patterns/
    ├── title.md
    ├── title-with-venue.md
    ├── content.md
    ├── highlight.md
    ├── two-column.md
    ├── quote.md
    ├── stats.md
    ├── intro-photo.md
    ├── figure-right.md
    ├── figure-tight-right.md
    ├── figure-stack-caption.md
    └── figure-qr.md
```
