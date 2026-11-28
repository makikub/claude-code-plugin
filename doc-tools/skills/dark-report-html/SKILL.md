---
name: dark-report-html
description: 図表多め・文字少なめのダーク1カラム調査メモ HTML を生成する。サイドバー・目次・コメント・Markdownコピー・RFC切替は付けない。調査比較、採否メモ、共有レポート向け。「ダークレポート」「図表多めのHTML」「ぱっと見てわかる」「docs siteじゃない」「research note」「dark-report-html」で使用。
argument-hint: "[題材・調査結果・比較対象]"
allowed-tools: Read, Write, Edit, Glob, Bash
---

# dark-report-html

調査・比較・採否を、**ぱっと見てわかる1ファイル HTML** にする。docs サイトではない。

完成見本: このスキルの `templates/template.html`。スタイルの正は `<style>` ごとコピーする。

## 使い分け

| 欲しいもの | 使うスキル |
|---|---|
| 図表多めの調査メモ。コメント不要 | **このスキル** |
| 登壇スライド | `personal-slide` |

迷ったらこのスキル。ユーザーが「docs site風じゃない」「コメント不要」と言ったら必ずこちら。

## 禁止（毎回守る）

付けない:

- サイドバー、右目次、トップバー、検索
- コメント UI、Markdown コピー、RFC / Docs 切替
- Mermaid CDN、グラデ背景、紫の AI っぽい装飾
- 長い段落。1セクションの本文は lead 1行 + 図表

CSS はテンプレの変数とクラスだけ使う。色やフォントを新しく発明しない。

## 部品（中身は短く）

題材に合わせて選ぶ。全部使わなくてよい。無い情報を埋めない。

| 部品 | クラス | 用途 |
|---|---|---|
| 見出しメタ | `.kicker` `.sub` `dl.meta` | 日付、対象、状態 |
| 用語 | `.pill` `.pill--ok` `--warn` `--cyan` `--mute` | 金額、ID、採否 |
| 番号リスト | `ol.tight` | 結論。各項1行 |
| 横フロー | `.flow` `.flow-box` `.arrow` | 2〜5ステップ。箱は見出し+箇条書き3行まで |
| カード列 | `.trio` / `.pair` `.card` | 3択 / 2択。推奨カードだけ `.active` |
| 表 | `table` `td.lab` `td.num` | 比較。セルは単語〜1文 |
| 棒 | `.bars` `.bar-row` `.track` `.fill` | 1指標の相対比較。幅は% |
| 手順 | `.phases` `.phase` | Phase / 次アクション |
| 注 | `.caption` `.note` | 出典・換算・前提 |

フローの矢印は `→`。カード左上に pill（推奨 / 保留 / 見送り）。

## 手順

### 1. テンプレを読む

`templates/template.html` を Read する。`<style>` は触らない。

### 2. 題材を圧縮する

会話や `$ARGUMENTS` から、読み手が最初に知りたいことだけ残す。

1. 結論（3点以内）
2. 対象の流れ（フロー）
3. 選択肢と比較（カード + 表）
4. 詰まる点（表）
5. 次の一手（Phase）

段落で説明できることは、表・カード・フローに落とす。1セル / 1カード / 1箱は1メッセージ。

### 3. 本文だけ差し替える

差し替え対象: `<title>`、`.kicker`、`h1`、`.sub`、`dl.meta`、各 `h2` 以降。

`h2` は `<span class="num">N.</span>見出し`。番号は手で振る。

プレースホルダ（「題材」「選択肢A」など）を残さない。出典が無いなら `.note` を削る。

### 4. 保存して開く

リポジトリには置かない。

```bash
OUT_DIR="$HOME/.claude/artifacts/dark-report"
mkdir -p "$OUT_DIR"
# ファイル名: <英小文字スラグ>-<YYYYMMDD>.html
```

Write したあと `open "<フルパス>"`。

### 5. 完了報告

- フルパス
- 章構成（見出しだけ）
- フォントは Google Fonts（IBM Plex Sans JP / Mono）。他は1ファイル完結
- 公開は依頼があるまでしない。個人公開なら `publish-html-memo`、それ以外の公開先は利用者に確認する

## 品質チェック

- [ ] サイドバー / TOC / コメント / コピーボタンが無い
- [ ] 結論が最初の画面に入る
- [ ] 段落より表・カード・フローが多い
- [ ] pill の意味が統一（ok=推奨、warn=保留・注意、mute=見送り）
- [ ] 760px でカードとフローが縦積みになる（テンプレの media を消していない）
