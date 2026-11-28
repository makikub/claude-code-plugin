# Publication

利用者が公開、アップロード、デプロイを明示した場合だけ読む。

## 公開前

1. 対象route、canonical host、Cloudflare projectを確定する。
2. sourceとportfolioの両方で未コミット変更を確認し、今回のdiffだけを識別する。
3. 本番buildを成功させ、生成物を確認する。
4. public-safe reviewを行い、text diff、公開アセット、rendered HTMLにsecret、内部ID、実データ、ローカルパス、未検証の主張がないことを確認する。
5. 現在のproduction URLが応答し、既存ケースが読めることを確認する。

## 公開経路

既存ポートフォリオはGit連携を既定経路とする。

- 「公開して」だけではcommit/pushを実行しない。今回のdiff、commit message、push先を示し、利用者がcommit/pushを許可してから進める。
- Git連携が正常なら、承認されたcommitをproduction branchへpushしてdeployを待つ。
- 手動 `wrangler pages deploy` はDirect Upload projectであることを確認できた場合だけ使う。既存のGit連携projectで使うには自動deployの無効化が必要なため、その設定変更と手動deployを利用者が個別に許可しない限り実行しない。履歴にない `dist` を公開する影響も伝える。
- 認証切れでは `wrangler login` やtoken作成を勝手に進めない。必要なログイン操作を利用者へ依頼する。
- DNS、custom domain、Cloudflare projectの新規作成や変更は、個別の明示依頼がない限り行わない。

## 公開後

少なくとも次を独立して確認する。

- `https://mklabos.dev/projects/<slug>/` が200を返す
- ページに今回固有のtitleまたは見出しがある
- canonicalがcustom domainを指す
- トップページから詳細へ到達できる
- 既存の代表routeが壊れていない
- productionが承認されたcommitまたはbuildに対応している
- Pages hostは、現在のproject設定で直接配信される想定の場合だけ補助確認する。redirectやAccess制限がある場合は、その期待動作を確認する

deployコマンドの成功表示だけで公開完了としない。確認できなかった経路は未確認として報告する。

## 失敗時

同じdeployを盲目的に繰り返さない。build、認証、project、production branch、配信内容のどこで止まったかを切り分ける。rollback、DNS切替、既存deployment削除は破壊的・外部操作として、利用者の承認なしに行わない。
