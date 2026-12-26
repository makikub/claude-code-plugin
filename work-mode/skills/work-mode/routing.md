# 振り分け

1. 下の表から playbook を1つ選ぶ
2. 開いているリポジトリの `.claude/playbooks/` に、選んだものと同じ名前のファイルがあれば、続けて読む。食い違うときはリポジトリ側に従う。表に合うものがなく、リポジトリ側だけにあれば、それを使う
3. どれにも合わなければ、playbook なしで SKILL.md の決まりだけで進める。同じ作業が繰り返されそうなら、報告の最後に playbook にする案を1行添える

| playbook | 当てはまる依頼 |
|---|---|
| [development](playbooks/development.md) | 機能追加、不具合修正、リファクタリング、依存の更新 |
| [aws](playbooks/aws.md) | AWS や外部 API への接続テスト、状態の確認、配備、設定やデータの変更 |
| [cloud-check](playbooks/cloud-check.md) | Claude のクラウド環境でアプリやテストを動かして確かめる |
| [writing](playbooks/writing.md) | ブログや記事の下書き、推敲、公開の準備 |
| [video](playbooks/video.md) | 動画や画像の制作、編集、素材の生成 |

- 開発の依頼で動作確認も要るときは、development を選び、確認の段で cloud-check を読む
- 「クラウドで確認」が AWS 上の環境を指していると読めるときは、aws を選ぶ。どちらにも読めるときは、選んだ読み方を伝えてから進む

## リポジトリ固有の playbook

顧客名、アカウント、環境名、コマンドなど、その案件だけの情報は、そのリポジトリの `.claude/playbooks/<名前>.md` に書く。このプラグインは公開リポジトリにあるので、案件の情報をここへ書かない。

既存の手順書（README、runbook、docs）があれば、写さずにリンクする。書くのは、対象、追加で止まる所、追加で確かめることだけにする。
