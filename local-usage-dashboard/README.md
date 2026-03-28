# Local Usage Dashboard

Claude Code の使用状況をローカルで可視化するプラグイン。

hooks でツール使用・サブエージェント起動・セッションなどのイベントを自動記録し、ブラウザで閲覧できるダッシュボードを提供します。データはすべてローカルに保存され、外部送信は一切行いません。

## Features

- **自動イベント記録**: PostToolUse, SubagentStart/Stop, SessionStart/End, Stop の 6 イベントを JSONL に記録
- **グラフィカルダッシュボード**: Chart.js によるインタラクティブなチャート
  - ツール使用頻度 (横棒グラフ)
  - イベントタイプ分布 (ドーナツチャート)
  - 日別アクティビティ (折れ線グラフ)
  - 時間帯別アクティビティ (棒グラフ)
  - サブエージェントタイプ分布
- **イベントログ**: 全イベントのページネーション付きテーブル
- **セッション一覧**: セッションごとの集計とツール内訳
- **日付フィルター**: 期間を絞った分析
- **ダーク/ライトモード**: OS設定に自動追従
- **外部依存なし**: Python 標準ライブラリのみ使用

## Installation

```bash
# From GitHub
claude plugin install makikub/claude-code-plugin/local-usage-dashboard@github

# Manual
claude plugin install /path/to/claude-code-plugin/local-usage-dashboard
```

## Usage

プラグインをインストールすると、hooks が自動的にイベントを記録し始めます。

ダッシュボードを表示するには:

```
> show usage dashboard
```

または手動で起動:

```bash
python3 server/dashboard.py --data-dir ~/.claude/plugins/local-usage-dashboard/data --port 9847
```

ブラウザで http://localhost:9847 を開いてください。

## Data

- イベントログ: `$CLAUDE_PLUGIN_DATA/usage-events.jsonl`
- 各行は独立した JSON オブジェクト (JSONL 形式)
- ツール入力は 500 文字で切り詰められます (ログ肥大化防止)

## License

MIT
