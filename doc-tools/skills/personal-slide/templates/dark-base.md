---
marp: true
theme: default
paginate: true
size: 16:9
footer: '{{FOOTER_TEXT}}'
style: |
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Noto+Sans+JP:wght@400;500;600;700&display=swap');

  :root {
    --night: #1a1b26;
    --night-deep: #13141c;
    --night-surface: #24283b;
    --night-float: #292e42;
    --text: #c0caf5;
    --text-muted: #565f89;
    --text-bright: #e0e4f5;
    --blue: #7aa2f7;
    --cyan: #7dcfff;
    --magenta: #bb9af7;
    --orange: #ff9e64;
    --green: #9ece6a;
    --red: #f7768e;
  }

  section {
    font-family: 'Noto Sans JP', sans-serif;
    background: var(--night);
    color: var(--text);
    padding: 60px 72px;
    font-size: 24pt;
    line-height: 1.6;
  }

  section::after {
    color: var(--text-muted);
    font-size: 13pt;
  }

  footer {
    bottom: 20px !important;
    left: 72px !important;
    font-size: 11pt !important;
    color: var(--text-muted) !important;
    font-family: 'JetBrains Mono', monospace !important;
  }

  /* ── Typography ── */

  h1, h2 {
    color: var(--text-bright);
    font-weight: 700;
  }

  h1 {
    font-size: 2.2rem;
    padding-bottom: 0.3rem;
    margin-bottom: 0.5rem;
    border-bottom: 3px solid var(--blue);
  }

  h2 {
    font-size: 1.6rem;
    margin-bottom: 0.8rem;
  }

  h3 {
    font-size: 1.1rem;
    font-weight: 600;
    color: var(--cyan);
    margin: 1.2rem 0 0.5rem;
  }

  /* ── Lists ── */

  ul {
    list-style: none;
    padding-left: 0;
    margin: 0;
  }

  ul li {
    position: relative;
    padding-left: 1.4em;
    margin-bottom: 0.6em;
    font-size: 22pt;
  }

  ul li::before {
    content: "▸";
    color: var(--blue);
    position: absolute;
    left: 0;
    font-weight: 600;
  }

  ol {
    padding-left: 1.4em;
    margin: 0;
  }

  ol li {
    margin-bottom: 0.6em;
    font-size: 22pt;
  }

  ol li::marker {
    color: var(--blue);
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
  }

  /* ── Inline elements ── */

  a {
    color: var(--cyan);
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85em;
  }

  strong {
    color: var(--text-bright);
    font-weight: 700;
  }

  code {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.85em;
    background: var(--night-surface);
    color: var(--green);
    padding: 0.15em 0.4em;
    border-radius: 6px;
    border: 1px solid var(--night-float);
  }

  /* ── Utility: Panel ── */

  .panel {
    background: var(--night-surface);
    border-radius: 12px;
    padding: 24px;
    border: 1px solid var(--night-float);
  }

  .panel h3 {
    margin-top: 0;
  }

  /* ── Utility: Grid ── */

  .grid-2 {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 24px;
  }

  .grid-3 {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 24px;
  }

  /* ── Utility: Text color ── */

  .text-blue { color: var(--blue); }
  .text-cyan { color: var(--cyan); }
  .text-magenta { color: var(--magenta); }
  .text-orange { color: var(--orange); }
  .text-green { color: var(--green); }
  .text-red { color: var(--red); }
  .text-muted { color: var(--text-muted); }

  /* ── Slide variants ── */

  section.title {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: flex-start;
    background: linear-gradient(135deg, var(--night-deep) 0%, var(--night) 50%, var(--night-surface) 100%);
    border-left: 5px solid var(--blue);
    padding-left: 80px;
  }

  section.title h1 {
    border-bottom: none;
    font-size: 2.6rem;
    color: var(--text-bright);
    margin-bottom: 0.3rem;
  }

  section.title h2 {
    font-size: 1.2rem;
    font-weight: 400;
    color: var(--text-muted);
  }

  section.highlight {
    border-left: 5px solid var(--magenta);
    background: linear-gradient(135deg, var(--night) 0%, var(--night-surface) 100%);
  }

  section.highlight h2 {
    color: var(--magenta);
  }

  section.quote-slide {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    background: linear-gradient(135deg, var(--night-deep) 0%, var(--night) 100%);
  }
---

<!--
  個人登壇用 Marp ベーステンプレート（Tokyo Night Dark）

  使い方:
  1. このファイルの frontmatter をスライドファイルにコピー
  2. footer の {{FOOTER_TEXT}} をイベント名に置換
  3. patterns/ からスライドパターンを選んで配置
-->
