---
marp: true
html: true
theme: default
paginate: true
size: 16:9
transition: fade
footer: '{{FOOTER_TEXT}}'
style: |
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Noto+Sans+JP:wght@400;500;600;700;800&display=swap');

  /* ── カラーパレット ──
     デフォルトは落ち着いた青系の配色。
     用途に合わせて変えるときは、この :root ブロックの変数だけ差し替える。 */
  :root {
    --text: #1e293b;
    --text-muted: #475569;
    --corp: #0ea5a4;       /* ベースカラー（ティール系） */
    --accent: #2563eb;     /* 見出し・強調（青） */
    --emphasis: #dc2626;   /* em の赤 */
    --border: #d4d4d8;
    --bg: #f8fafc;
    --bg-heading: #dbeafe;
    --bg-standout: #ecfeff;
    --bg-gradient: linear-gradient(160deg, #fafafa 0%, #ecfeff 45%, #f8fafc 100%);
  }

  section {
    font-family: 'Noto Sans JP', sans-serif;
    background: var(--bg-gradient);
    color: var(--text);
    padding: 40px 48px 52px;
    font-size: 23pt;
    line-height: 1.45;
    letter-spacing: 0.01em;
    box-sizing: border-box;
  }

  section::after {
    color: var(--text-muted);
    font-size: 12pt;
  }

  footer {
    bottom: 14px !important;
    left: 48px !important;
    font-size: 11pt !important;
    color: var(--text-muted) !important;
    font-family: 'JetBrains Mono', monospace !important;
  }

  /* ── Typography ── */

  h1 {
    color: var(--accent);
    font-weight: 800;
    font-size: 2rem;
    padding: 0.32rem 0.6rem 0.42rem;
    margin: 0 0 0.45rem 0;
    background: var(--bg-heading);
    border-left: 5px solid var(--accent);
    border-bottom: none;
    line-height: 1.22;
  }

  h2 {
    color: var(--accent);
    font-weight: 700;
    font-size: 1.68rem;
    margin: 0 0 0.55rem 0;
    line-height: 1.3;
  }

  h3 {
    font-size: 1.15rem;
    font-weight: 700;
    color: var(--corp);
    margin: 0.6rem 0 0.4rem;
  }

  /* ── Inline elements ──
     strong: 黒太字（固有名詞・キーワード）
     em:     赤太字（言いたいポイント。イタリックにはしない） */

  strong {
    color: var(--text);
    font-weight: 700;
  }

  em {
    color: var(--emphasis);
    font-style: normal;
    font-weight: 700;
  }

  a {
    color: var(--corp);
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.92em;
    text-underline-offset: 0.12em;
  }

  code {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.88em;
    background: var(--bg-standout);
    color: var(--text);
    padding: 0.12em 0.4em;
    border-radius: 4px;
    border: 1px solid var(--border);
  }

  p {
    margin: 0.28rem 0 0.4rem;
  }

  /* ── Lists: "– " マーカー ── */

  ul {
    list-style: none;
    padding-left: 0;
    margin: 0.2rem 0 0;
  }

  ul li {
    position: relative;
    padding-left: 1.25em;
    margin-bottom: 0.32em;
  }

  ul li::before {
    content: "–";
    color: var(--accent);
    position: absolute;
    left: 0;
    font-weight: 700;
    font-size: 1.05em;
  }

  /* ── 汎用 mono 小見出し ── */

  .kicker {
    display: block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 14pt;
    font-weight: 600;
    color: var(--corp);
    letter-spacing: 0.04em;
    margin-bottom: 0.28rem;
  }

  .label {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12pt;
    color: var(--corp);
    margin-bottom: 0.35rem;
  }

  /* ── Slide variants ── */

  section.title {
    display: flex;
    flex-direction: column;
    justify-content: center;
    background: var(--bg-gradient);
    border-left: 8px solid var(--accent);
    box-shadow: inset 0 0 0 1px rgba(37, 99, 235, 0.12);
  }

  section.title h1 {
    background: transparent;
    border-left: none;
    padding: 0;
    font-size: 1.82rem;
    color: var(--accent);
    line-height: 1.22;
    max-width: 100%;
  }

  section.title h2 {
    font-size: 1.28rem;
    font-weight: 500;
    color: var(--corp);
    margin-top: 0.4rem;
  }

  section.title .title-venue {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12pt;
    font-weight: 600;
    letter-spacing: 0.04em;
    color: var(--text-muted);
    margin: 0 0 0.55rem 0;
    line-height: 1.35;
  }

  section.highlight {
    border-left: 6px solid var(--accent);
    background: var(--bg-standout);
  }

  /* ── 自己紹介: テキスト左・人物写真右 ── */

  section.intro-photo {
    display: grid;
    grid-template-columns: 1fr 36%;
    gap: 1rem;
    align-items: center;
  }

  section.intro-photo h2 {
    margin-bottom: 0.4rem;
  }

  section.intro-photo img.photo {
    width: 100%;
    height: auto;
    max-height: 400px;
    object-fit: cover;
    border-radius: 8px;
    margin: 0;
  }

  /* ── 図付き: 上テキスト + 下画像 ──
     figure-right:       画像1枚（フル幅） / ul を追加すると画像左・補足右に切替
     figure-tight-right: 画像2枚横並び / 3枚目を追加すると下段で全幅
     figure-tight-stack-left: 左は画像＋注釈キャプションの縦積み、右は単画像 */

  section.figure-right,
  section.figure-tight-right {
    align-content: start;
  }

  section.figure-right .figure-side-head ul li,
  section.figure-tight-right .figure-side-head ul li {
    margin-bottom: 0.3em;
  }

  section.figure-right .figure-side-head p,
  section.figure-tight-right .figure-side-head p {
    margin: 0.2rem 0;
  }

  /* figure-right: 1枚（auto×2。高さが無くても 1fr が潰れないように auto にしている） */
  section.figure-right {
    display: grid;
    grid-template-columns: 1fr;
    grid-template-rows: auto auto;
    row-gap: 0.55rem;
  }

  section.figure-right .figure-side-head {
    grid-column: 1;
    grid-row: 1;
    min-width: 0;
  }

  section.figure-right .figure-side-head h2 {
    margin: 0 0 0.4rem 0;
  }

  section.figure-right .figure-side-head p {
    margin: 0;
  }

  section.figure-right > p {
    grid-column: 1;
    grid-row: 2;
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0;
    min-width: 0;
  }

  section.figure-right > p img {
    display: block;
    max-width: 100%;
    max-height: 430px;
    width: auto;
    height: auto;
    object-fit: contain;
    margin: 0;
  }

  /* figure-right で、画像のあとに section 直下の ul を置くと画像左・ul 右の2列に化ける */
  section.figure-right:has(> ul) {
    grid-template-columns: minmax(0, 1.22fr) minmax(0, 0.88fr);
    grid-template-rows: auto minmax(0, 1fr);
    column-gap: 0.9rem;
    align-items: stretch;
  }

  section.figure-right:has(> ul) .figure-side-head {
    grid-column: 1 / -1;
    grid-row: 1;
  }

  section.figure-right:has(> ul) > p {
    grid-column: 1;
    grid-row: 2;
    justify-content: center;
    align-items: center;
    min-height: 0;
  }

  section.figure-right:has(> ul) > p img {
    max-height: 400px;
  }

  section.figure-right:has(> ul) > ul {
    grid-column: 2;
    grid-row: 2;
    margin: 0;
    padding-left: 0;
    align-self: center;
    min-width: 0;
    font-size: 0.96em;
    line-height: 1.45;
  }

  section.figure-right:has(> ul) > ul li {
    margin-bottom: 0;
  }

  section.figure-right:has(> ul) > ul em {
    color: var(--emphasis);
    font-style: normal;
    font-weight: 600;
  }

  section.figure-right:has(> ul) > footer {
    grid-column: 1 / -1;
  }

  /* figure-tight-right: 2枚 + 任意で3枚目 */
  section.figure-tight-right {
    display: grid;
    grid-template-columns: 1fr 1fr;
    grid-template-rows: auto auto auto;
    column-gap: 0.65rem;
    row-gap: 0.5rem;
  }

  section.figure-tight-right .figure-side-head {
    grid-column: 1 / -1;
    grid-row: 1;
    min-width: 0;
  }

  section.figure-tight-right .figure-side-head h2 {
    margin: 0 0 0.4rem 0;
  }

  section.figure-tight-right .figure-side-head p {
    margin: 0;
  }

  section.figure-tight-right > p:nth-of-type(1) {
    grid-column: 1;
    grid-row: 2;
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0;
    min-width: 0;
  }

  section.figure-tight-right > p:nth-of-type(2) {
    grid-column: 2;
    grid-row: 2;
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0;
    min-width: 0;
  }

  section.figure-tight-right > p:nth-of-type(1) img,
  section.figure-tight-right > p:nth-of-type(2) img {
    display: block;
    max-width: 100%;
    max-height: 360px;
    width: auto;
    height: auto;
    object-fit: contain;
    margin: 0;
  }

  /* 3枚目がある場合: 16:9 に収めるため上2枚の高さも自動で縮める */
  section.figure-tight-right > p:nth-of-type(3) {
    grid-column: 1 / -1;
    grid-row: 3;
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0;
    min-width: 0;
  }

  section.figure-tight-right > p:nth-of-type(3) img {
    display: block;
    max-width: 100%;
    max-height: 120px;
    width: auto;
    height: auto;
    object-fit: contain;
    margin: 0;
  }

  section.figure-tight-right:has(> p:nth-of-type(3)) > p:nth-of-type(1) img,
  section.figure-tight-right:has(> p:nth-of-type(3)) > p:nth-of-type(2) img {
    max-height: 200px;
  }

  section.figure-tight-right:has(> p:nth-of-type(3)) .figure-side-head h3 {
    margin: 0.35rem 0 0.2rem;
  }

  section.figure-tight-right:has(> p:nth-of-type(3)) .figure-side-head ul {
    margin: 0.08rem 0 0;
  }

  section.figure-tight-right:has(> p:nth-of-type(3)) .figure-side-head ul li {
    margin-bottom: 0.18em;
  }

  /* figure-tight-stack-left: 左下に画像+注釈キャプション、右下に単画像 */
  section.figure-tight-right.figure-tight-stack-left > .figure-tight-stack {
    grid-column: 1;
    grid-row: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    min-width: 0;
  }

  section.figure-tight-right.figure-tight-stack-left > .figure-tight-stack > p:first-of-type {
    margin: 0;
    display: flex;
    justify-content: center;
    align-items: center;
    min-width: 0;
  }

  section.figure-tight-right.figure-tight-stack-left > .figure-tight-stack > p:first-of-type img {
    display: block;
    max-width: 100%;
    max-height: 360px;
    width: auto;
    height: auto;
    object-fit: contain;
    margin: 0;
  }

  section.figure-tight-right.figure-tight-stack-left > .figure-tight-stack .slide-caption {
    margin: 0;
    font-size: 0.58em;
    line-height: 1.4;
    color: var(--text-muted);
    text-align: center;
    max-width: 100%;
    padding: 0 0.15rem;
  }

  section.figure-tight-right.figure-tight-stack-left > p {
    grid-column: 2;
    grid-row: 2;
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 0;
    min-width: 0;
  }

  section.figure-tight-right.figure-tight-stack-left > p img {
    display: block;
    max-width: 100%;
    max-height: 360px;
    width: auto;
    height: auto;
    object-fit: contain;
    margin: 0;
  }

  /* 単純に画像を中央に置くだけのバリエーション */
  section.figure img {
    display: block;
    margin: 0.5rem auto 0;
    max-height: 300px;
    width: auto;
    object-fit: contain;
  }

  section.figure-tight img {
    display: block;
    margin: 0.35rem auto 0;
    max-height: 240px;
    width: auto;
    object-fit: contain;
  }

  /* ── まとめ + スピーカー写真 + QR ── */

  section.figure-qr {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto auto auto;
    row-gap: 0.4rem;
    align-items: start;
    justify-items: stretch;
    width: 100%;
  }

  section.figure-qr h2 {
    grid-column: 1;
    grid-row: 1;
    margin-bottom: 0.2rem;
  }

  section.figure-qr ul {
    grid-column: 1;
    grid-row: 2;
    margin: 0;
    align-self: start;
    min-width: 0;
  }

  /* SVG foreignObject 内で flex+center が効かない問題の回避。
     1fr | 写真 | QR | 1fr で左右に同幅の余白を強制割当する */
  section.figure-qr .figure-qr-footer {
    grid-column: 1 / -1;
    grid-row: 3;
    align-self: stretch;
    justify-self: stretch;
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto minmax(0, 1fr);
    align-items: center;
    column-gap: 1rem;
    margin-top: 0.2rem;
    min-width: 0;
  }

  section.figure-qr .figure-qr-footer .figure-qr-speaker {
    grid-column: 2;
    justify-self: end;
    display: block;
    max-height: 200px;
    width: auto;
    max-width: 240px;
    object-fit: cover;
    border-radius: 8px;
    margin: 0;
  }

  section.figure-qr .figure-qr-footer .figure-qr-aside {
    grid-column: 3;
    justify-self: start;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.4rem;
    width: max-content;
    max-width: min(100%, 480px);
    text-align: center;
  }

  section.figure-qr .figure-qr-aside .figure-qr-cta {
    margin: 0;
    font-size: 0.78em;
    line-height: 1.38;
    color: var(--text);
    white-space: nowrap;
    line-break: strict;
    word-break: normal;
  }

  section.figure-qr .figure-qr-aside .figure-qr-url {
    margin: 0;
    font-size: 0.82em;
    white-space: nowrap;
  }

  section.figure-qr .figure-qr-aside img {
    display: block;
    margin: 0;
    max-height: 132px;
    width: auto;
    object-fit: contain;
  }

  section.figure-qr > footer {
    grid-column: 1;
    grid-row: 4;
  }
---

<!--
  個人登壇用 Marp ベーステンプレート（Light）

  使い方:
  1. このファイルの frontmatter をスライドファイルの先頭にコピー
  2. footer の {{FOOTER_TEXT}} をイベント名や決め台詞に置換
  3. 配色を変えたい場合は :root ブロックの色変数だけ差し替える
  4. patterns/ からスライドパターンを選んで順に配置

  Marp の罠（ハマりやすい）:
  - style: ブロック内に # や ## を書かないこと（YAML が壊れる）
  - 画像行の直後に --- だけを置くと Setext 見出しと解釈され画像が h2 化する。
    スライド区切り（---）の前に必ず空行を1行入れる。
  - <!-- _class: foo -->  はそのスライドだけに class を付ける。<!-- _footer: "" --> で個別にフッター消去可。
  - fragment を使いたい場合は * 箇条書き。transition: fade と併用すると5分LT向きの語りテンポになる。
-->
