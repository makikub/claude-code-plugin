# Portfolio target

完成したプロダクト事例を既存の個人ポートフォリオへ追加するときだけ読む。

## 個人用の既定プロファイル

- Repository: `~/src/portofolio`
- Framework: Astro + Tailwind CSS
- Canonical host: `https://mklabos.dev`
- Case route: `/projects/<slug>/`
- Cloudflare Pages project: `masaki-portfolio`
- Pages host: `https://masaki-portfolio-dqt.pages.dev`

パス、project、hostは記録値であり、公開前には現在のリポジトリと外部状態を確認する。

このプロファイルを使う前に、repository pathが存在し、Git repositoryであり、`package.json`のbuild scriptと下記のAstroファイルが存在することを確認する。remoteと現在branchも読み取り、想定外のrepositoryやdeploy先なら書き込まず、対象を確認する。プロファイルが見つからない、または構成が変わっている場合は、新しい公開基盤を自動作成せず、利用者へ対象repositoryとrouteを聞く。

## 変更箇所

対象リポジトリの指示を最優先し、少なくとも次を確認する。

- `src/data/projects.json`: トップページのプロジェクト情報
- `src/components/Projects.astro`: 一覧の描画契約
- `src/layouts/CaseLayout.astro`: ケース詳細の共通レイアウト
- `src/pages/projects/*.astro`: 個別ケース
- `public/sitemap.xml`: 公開route一覧
- `astro.config.mjs`: canonical host

新しいケースの標準routeは `src/pages/projects/<slug>.astro` から生成する。既存のケースページを参考にするが、内容をコピーして事実を置換する方式にはしない。

## 統合前確認

1. `AGENTS.md` と参照先の `CLAUDE.md` を読む。
2. `git status --short --branch` を確認する。
3. 変更予定ファイルの `git log --oneline -- <files>` とdiffを確認する。
4. 現在公開されているページとローカル内容が一致するかを必要な範囲で確認する。

既存の未コミット変更が公開中サイトの内容を含む場合がある。clean checkoutやorigin/mainを正しい内容と決めつけない。

読み取り専用の検討では外部状態の確認は必須ではない。ローカルのプロファイルを確認できなければ、canonical host、Pages project、routeを「記録上の候補」と明記する。

## 内容の形

既存のケースレイアウトに合わせつつ、次を含める。

- 一文の概要
- Challenge
- Approach / Architecture
- Key decisions
- Product flow
- Evidence
- Privacy / Security boundary
- Limitations / Next

一覧用JSONの `challenge` と `result` は短くし、詳細と証拠は個別ページへ置く。

## ローカル検証

```bash
npm run build
```

生成route、sitemap、canonicalを `dist` で確認する。ビジュアル確認が必要なら `npm run dev` または `npm run preview` を使う。

## 新規ハブを検討する条件

次の場合はポートフォリオへ追加せず、利用者と公開先を決める。

- 完成事例ではなく日々の検証ログを大量に載せる
- 各成果物を別リポジトリ、別deployのまま同一host配下で運用する
- 非公開またはアクセス制限が必要

新しいCloudflare基盤を選ぶ場合は、Cloudflareの現行公式資料を再確認する。新規アプリはWorkers Static Assetsが第一候補で、既存Pagesを今回のためだけに移行しない。
