---
name: improve-japanese-writing
description: 日本語表現の指摘を再利用可能なlintルールに追加し、既存ルールの検証とMarkdown系文書のlintを行う。日本語の表現をルール化したいとき、ルールを検証したいとき、文書の日本語lintを求められたときに使う。
---

# 日本語表現を改善する

対象拡張子は `.md`、`.mdx`、`.txt`、`.rst`、`.adoc` に限定する。Markdownのfenced codeとinline codeは検査対象から除外する。

以下では、この `SKILL.md` があるディレクトリを `<skill-dir>` とする。実際のSkillディレクトリを解決し、作業中のリポジトリからの相対パスにしない。

プラグインとして入っているスキル（実体が `~/.claude/plugins/` 配下）はキャッシュなので、そこを書き換えても更新で消える。ルールの追加やスキルの修正は、ソースリポ（makikub/claude-code-plugin のクローン）の同じパスで行い、ブランチを切って PR にする。クローンの場所が分からなければ利用者に確認する。

## 手順

1. `references/rules.json` を読み、既存のルールIDと検査対象を確認する。
2. 新しい指摘は、重複しないID、説明、文全体を書き直すための指針を付けて `<skill-dir>/scripts/add_rule.py` で追加する。正規表現ルールは追加前にコンパイルして検証する。
3. `python3 <skill-dir>/scripts/japanese_lint.py --validate-rules` を実行し、ルール全体を検証する。
4. 対象文書を `python3 <skill-dir>/scripts/japanese_lint.py path/to/document.md` で検査する。
5. 指摘を返すときは該当語だけを置き換えず、該当する文全体を書き直すよう求める。`AではなくB` 型の否定対比は意味上必要なら維持し、不要な場合だけ肯定形への書き換えを提案する。
6. 変更後にルール検証と `python3 -m unittest discover -s <skill-dir>/tests -p 'test*.py'` を実行する。

## ルールタイプ

- `regex`: 正規表現に一致した箇所を指摘する
- `repeated_sentence_ending`: 同じ文末が `threshold` 文以上連続したら指摘する
- `long_sentence`: 1文の長さ（句読点込み）が `threshold` 字を超えたら指摘する
- `list_nest_depth`: 箇条書きの階層が `threshold` を超えたら指摘する（インデント2スペース=1階層で換算）
- `paragraph_sentence_count`: 地の文の段落（空行・見出し・箇条書き・表で区切る）の文数が `threshold` を超えたら指摘する

## ルール追加の例

```sh
python3 <skill-dir>/scripts/add_rule.py \
  --id vague-example \
  --pattern '曖昧な表現' \
  --message '対象と効果を具体化してください。' \
  --guidance '文全体を書き直し、何がどう変わるかを明示してください。'
```
