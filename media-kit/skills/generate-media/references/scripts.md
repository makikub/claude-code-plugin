# スクリプトとキーの設定

## Krea（Kling 4.5 Preview と拡大）

`--max-usd` を付けない限り、概算額を出すだけで何も送らない。

```bash
K="${CLAUDE_PLUGIN_ROOT}/scripts/krea-video"
"$K" check                                                     # 接続とトークンの確認。無料
"$K" draft --prompt-file prompt.txt --image first.jpg --seconds 30 --out out/v1 --max-usd 1.6
"$K" draft "<指示>" --ref girl.png --ref cat.png --seconds 30 --out out/v1 --max-usd 1.6   # 参照画像。指示文では @Image1 と呼ぶ
"$K" finalize <下書きの受付ID> --seconds 30 --out out/v1-1080p --max-usd 6   # 14日以内。同じ動画を 1080p に
"$K" upscale <下書きの受付ID> --seconds 30 --out out/v1-up --max-usd 1.5 --model starlight   # 1080p に拡大（約$1.4、未検証）。標準の topaz は約$0.4
"$K" fetch <受付ID> --out out/v1                               # 受け取り直し。追加課金なし
```

`--prompt-file` は中身をすべて送るので、指示文だけのファイルを渡す。30秒は5分ほどかかる。同時に作れるのは数本まで。

標準の topaz は、30秒のアニメで試すと、次の無料の引き伸ばしとほぼ同じ見た目だった（音は残る）。普段はこちらを使う。縦や正方形では寸法を変える。

```bash
ffmpeg -i out/v1.mp4 -vf "scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1" -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a copy out/v1-1080p.mp4
```

### トークンの設定（最初の1回、ユーザーが行う）

1. [API の画面](https://www.krea.ai/app/api/)で残高を入れ、[トークン](https://www.krea.ai/settings/api-tokens)を作る。月額プランは要らない
2. **クラウド**: 環境設定の Network secrets に追加する。ホスト `api.krea.ai`、ヘッダー名 `Authorization`、接頭辞 `Bearer`。動画の置き場所 `app-uploads.krea.ai` への接続も許可する
3. **Mac**: 環境変数 `KREA_API_KEY`

単価はスクリプトの先頭にある。[公式の料金](https://www.krea.ai/app/api/pricing)と違っていたら直す。

## Gemini（画像と短い動画）

クラウドでも Mac でも同じものを使う。既定は、画像 1K、動画 720p・5秒・16:9。動画の指示は英語で書く（公式に完全対応しているのは英語だけ）。

```bash
G="${CLAUDE_PLUGIN_ROOT}/scripts/gemini-media"
"$G" check                                                     # キーの確認。無料
"$G" image "<指示>" --out out/cat --aspect 16:9 --max-usd 0.05
"$G" image "<直し方>" --image in.png --out out/cat-edit --max-usd 0.05
"$G" video "<指示>" --out out/sea --seconds 5 --max-usd 0.40
"$G" video "<動き>" --image first.png --out out/move --max-usd 0.40
"$G" fetch <受付ID> --out out/sea                              # 受け取り直し。追加課金なし
```

概算は画像の出力だけの額。思考と入力の分が加わり、2K 1枚の実績は約$0.07だった。上限額を決めるときはこちらで見積もる。

### キーの設定（最初の1回、ユーザーが行う）

- **クラウド**: claude.ai/code の環境設定で Network secrets に追加する。ホスト `generativelanguage.googleapis.com`、ヘッダー名 `x-goog-api-key`、接頭辞は空。キーはセッションの中から見えない
- **Mac**: 環境変数 `GEMINI_API_KEY`

有料枠のキーが要る。Google 側で利用上限も設定しておく。

単価とモデル名はスクリプトの先頭にある。`check` でモデルが一覧になければ、[公式の料金表](https://aistudio.google.com/docs/pricing) を見て直す。
