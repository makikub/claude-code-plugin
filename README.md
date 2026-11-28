# Claude Code Plugins

A collection of plugins for Claude Code.

## Plugins

| Plugin | Description |
|--------|-------------|
| [permissions-audit](./permissions-audit/) | Audit and organize Claude Code permissions settings |
| [dev-flow](./dev-flow/) | PR・git 運用（commit, create-pr, stacked-pr, babysit, ios-release-delivery, devin-cli、push 時レビュー・PR 作成時の Devin レビュー・PR 作成後の見守りフック。Devin は複数アカウントをプロファイルで切り替えられる） |
| [doc-tools](./doc-tools/) | 文章・資料づくり（improve-japanese-writing, dark-report-html, publish-html-memo, publish-project-case, app-demo-media, mobbin-ui-research, comprehension-check, personal-slide） |
| [harness-kit](./harness-kit/) | ハーネス運用（grill-me, improve-skill、モデル別注意点のフック） |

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
