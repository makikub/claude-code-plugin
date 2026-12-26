---
name: generate-media
description: "画像や動画を AI で新しく生成・編集するときに使う。「画像を作って」「動画を生成して」「この写真を動かして」「サムネ用の絵」など。アプリの実画面の撮影と紹介動画の編集は doc-tools:app-demo-media、図表やスライドは対象外。"
---

# generate-media

Gemini API で画像と動画を作る。クラウドでも Mac でも同じ `${CLAUDE_PLUGIN_ROOT}/scripts/gemini-media` を使う。

## やること

1. 用途、縦横、尺、枚数を依頼から決める。足りない分は既定（画像 1K、動画 720p・5秒・16:9）で補う
2. `--max-usd` なしで実行し、概算額を出す（何も送られない）
3. 内容と金額をユーザーに示して承認をもらう。承認済みの範囲なら聞き直さない
4. `--max-usd <承認額>` を付けて生成する
5. できたものを自分の目で確かめてから渡す。動画は `ffmpeg` で数コマ抜いて見る

```bash
G="${CLAUDE_PLUGIN_ROOT}/scripts/gemini-media"
"$G" check                                                     # キーの確認。無料
"$G" image "<指示>" --out out/cat --aspect 16:9 --max-usd 0.05
"$G" image "<直し方>" --image in.png --out out/cat-edit --max-usd 0.05
"$G" video "<指示>" --out out/sea --seconds 5 --max-usd 0.40
"$G" video "<動き>" --image first.png --out out/move --max-usd 0.40
"$G" fetch <受付ID> --out out/sea                              # 受け取り直し。追加課金なし
```

動画は先に画像で絵を決めてから `--image` で動かすと、やり直しの費用が減る。動画の指示は英語で書く（公式に完全対応しているのは英語だけ）。

## 守ること

- 失敗や時間切れのあと、同じ生成をそのまま送り直さない。受付IDがあれば `fetch` を使う
- 承認額を超える追加生成、枚数や解像度の引き上げは、もう一度金額を示す
- 実在の人物を、本人の承諾なしに本物と見間違える形で作らない
- キーをチャット、ファイル、コマンドの引数に書かない。貼られたら使わず、無効化と再発行を勧める

## キーの設定（最初の1回、ユーザーが行う）

- **クラウド**: claude.ai/code の環境設定で Network secrets に追加する。ホスト `generativelanguage.googleapis.com`、ヘッダー名 `x-goog-api-key`、接頭辞は空。キーはセッションの中から見えない
- **Mac**: 環境変数 `GEMINI_API_KEY`

有料枠のキーが要る。Google 側で利用上限も設定しておく。

単価とモデル名はスクリプトの先頭にある。`check` でモデルが一覧になければ、[公式の料金表](https://aistudio.google.com/docs/pricing) を見て直す。
