<!--
  パターン: 図付きスライド（テキスト上・画像下フル幅）
  用途: 画像1枚を見せつつ、上に見出し+説明を置く
  変数: {{HEADING}}, {{BULLETS_TOP}}, {{IMAGE_PATH}}, {{IMAGE_ALT}}, [{{BULLETS_RIGHT}}]
  依存: templates/light-base.md （section.figure-right 定義）

  応用: 画像の後に section 直下の ul を追加すると、自動で
        「画像左・補足右」の2段レイアウトに化ける（:has(> ul) で分岐）。
        補足ulを置かない場合は {{BULLETS_RIGHT}} セクションごと削除すること。
-->

---

<!-- _class: figure-right -->

<div class="figure-side-head">

### {{HEADING}}

{{BULLETS_TOP}}

</div>

![{{IMAGE_ALT}}]({{IMAGE_PATH}})

{{BULLETS_RIGHT}}
