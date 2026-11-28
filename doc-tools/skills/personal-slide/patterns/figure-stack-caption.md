<!--
  パターン: 図付き（左: 画像＋注釈キャプション縦積み / 右: 単画像）
  用途: 片方の画像に「出典」「注釈」を付けたいとき
  変数: {{HEADING}}, {{BULLETS}},
        {{IMAGE_LEFT_PATH}}, {{IMAGE_LEFT_ALT}}, {{CAPTION}},
        {{IMAGE_RIGHT_PATH}}, {{IMAGE_RIGHT_ALT}}
  依存: templates/light-base.md （section.figure-tight-right.figure-tight-stack-left 定義）

  slide-caption は 0.58em / text-muted で控えめ表示。出典表記などに使う。
-->

---

<!-- _class: figure-tight-right figure-tight-stack-left -->

<div class="figure-side-head">

### {{HEADING}}

{{BULLETS}}

</div>

<div class="figure-tight-stack">
  <p><img src="{{IMAGE_LEFT_PATH}}" alt="{{IMAGE_LEFT_ALT}}" /></p>
  <p class="slide-caption">{{CAPTION}}</p>
</div>

<p><img src="{{IMAGE_RIGHT_PATH}}" alt="{{IMAGE_RIGHT_ALT}}" /></p>
