---
name: ios-release-delivery
description: iOSアプリのTestFlight・App Store継続リリース、再提出、配布状況確認に使う。接続環境と署名済み成果物を照合し、アップロードから審査・公開・実機確認までの状態を読み戻す。初回基盤構築には既存のbootstrap手順を使う。
---

# iOS 継続リリース

リポジトリのAGENTS.md、release runbook、設定、近いテストを読み、既存スクリプトを優先する。
アプリ名・bundle ID・version/build・scheme・構成・API host・課金環境・配布先は
今回の対象から取得する。過去の成功例を現在値や承認として固定しない。

## 対象と到達点

- 作業ツリーと差分を確認し、無関係な未コミット変更を保持する。
  別worktreeは未追跡の署名検証script、構成、素材を引き継がないため、必要な入力を列挙する。
- TestFlightは配布経路であり、backendがSandboxかproductionかを決める情報ではない。
  実際のarchiveの埋め込み設定を確認し、今回の要件・承認と照合する。
- archive、upload、外部グループ追加、App Review提出、手動公開のうち依頼の到達点を守る。
  明確な既存承認を引き継ぎ、不明な外部影響だけを具体化して確認する。
  状態確認の依頼から、提出・公開へ進まない。
- 秘密値が必要な場合は利用可能な資格情報管理手順を使う。
  鍵・token・一時URLを会話、ログ、リポジトリに出さない。

## 準備と配布

1. 変更に見合うローカル検証を行う。直前に同一ソース・構成で成功した検証は再利用する。
2. 既存のpreflight・archive・署名検証を読み、build番号の重複と設定違いを確認する。
   Simulator、unsigned archive、Development署名、Distribution署名を区別する。
3. 掲載素材の変更がある場合は対象locale、実画面の出典、提出対象との整合を確認する。
   寸法・codec等の提出仕様が必要なら、その時点のApple公式資料を確認する。
4. 承認された外部操作を実行し、非同期処理は最終終了まで確認する。
   接続失敗で結果が不明なら既存ジョブ・buildを照会し、重複アップロードを避ける。
5. 対象version/buildをサービスから読み戻し、下記の段階ごとに結果を残す。

## 結果の表し方

| 段階 | 証拠 |
| --- | --- |
| Archive | ソースrevisionと未コミット差分の識別、構成、署名、API host、検証ログ |
| Upload / Processing | upload完了とASCでの対象build処理結果 |
| 外部TestFlight | グループ割当、Beta App Review、テスターの取得可否 |
| 掲載素材 | 各localeの画像・動画の処理完了。受付完了とは区別 |
| App Review | version/build、提出後の状態、手動/自動公開設定 |
| Storefront | 提供地域別の掲載・取得可否、確認日時 |
| 実機 | install/launchと、認証・通知・リンク・購入・主要フローの各結果 |

手動公開操作や「配信準備完了」だけで地域別の取得を保証しない。
Development署名の実機起動をTestFlight利用の証拠にしない。
API通知受付、APNs配送、端末の通知表示、アプリ内フローをそれぞれ区別する。

引き継ぎには対象・日時・実行済み操作・現在の読み戻し状態・未確認項目と次の操作を残す。
署名済み成果物ができている場合は、その検証結果まで具体化してから追加承認を求める。
初回のApple/RevenueCat/Cloudflare設定が必要で既存の `testflight-external-bootstrap` が
利用できる場合は、その該当手順へ移る。プロジェクト固有のhostやIDはrunbookに置く。
