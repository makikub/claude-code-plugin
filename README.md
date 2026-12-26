# Claude Code Plugins

A collection of plugins for Claude Code.

## Plugins

| Plugin | Description |
|--------|-------------|
| [permissions-audit](./permissions-audit/) | Audit and organize Claude Code permissions settings |
| [dev-flow](./dev-flow/) | PR・git 運用（commit, create-pr, stacked-pr, babysit, ios-release-delivery, devin-cli、push 時レビュー・PR 作成時の Devin レビュー・PR 作成後の見守りフック。Devin は複数アカウントをプロファイルで切り替えられる） |
| [doc-tools](./doc-tools/) | 文章・資料づくり（improve-japanese-writing, dark-report-html, publish-html-memo, publish-project-case, app-demo-media, mobbin-ui-research, comprehension-check, personal-slide） |
| [harness-kit](./harness-kit/) | ハーネス運用（grill-me, improve-skill、モデル別注意点のフック） |
| [worker-kit](./worker-kit/) | 指揮役（delegate。Claude Code から Codex CLI・Antigravity CLI・Grok Build CLI へ作業を委譲し、差分と結果を検証する。権限・起動前の最新化・結果回収は `scripts/run-worker` にまとめる。クラウドでは `references/cloud.md` の手順でサブスクにログインして使う。devin-cloud は Devin のクラウドへ API で仕事を渡す） |
| [media-kit](./media-kit/) | 画像・動画の生成（generate-media。意図のすり合わせ・ゴール・素材づくり・モデル選び・ガードレールを決める。Suno コネクタの Kling などと Gemini API を使い分け、見積もりの承認後に生成する。クラウドでも動く） |
| [log-kit](./log-kit/) | セッションの記録と振り返り（session-retro と、会話を自分の Cloudflare に送るフック。対象はリポジトリの持ち主で絞り、鍵を伏せてから送る） |
| [work-mode](./work-mode/) | 仕事の入口（work-mode。依頼の種類を見分け、その playbook だけを読む。development・aws・cloud-check・writing・video の5本。案件固有の playbook は各リポジトリの `.claude/playbooks/` に置く） |

## Installation

Install individual plugins using their subdirectory path:

```bash
# From GitHub
claude plugin install makikub/claude-code-plugin/<plugin-name>@github

# Manual
claude plugin install /path/to/claude-code-plugin/<plugin-name>
```

Marketplace として追加して入れることもできる:

```bash
claude plugin marketplace add makikub/claude-code-plugin
claude plugin install dev-flow@makikub-plugins
```

スキルとエージェントはプラグイン名で名前空間が付く（例: `/dev-flow:babysit`、サブエージェント `dev-flow:babysit`）。

## License

MIT
