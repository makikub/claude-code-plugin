<!--
  パターン: 自己紹介（テキスト左・人物写真右）
  用途: 2枚目に置く自己紹介スライド
  変数: {{KICKER}}, {{NAME}}, {{BULLETS}}, {{PHOTO_PATH}}
  依存: templates/light-base.md （section.intro-photo 定義）

  {{BULLETS}} は通常の箇条書き（- 〜）。強調は **…** と *…*（emは赤）を使い分ける。
-->

---

<!-- _class: intro-photo -->

<div>

<span class="kicker">{{KICKER}}</span>

## {{NAME}}

{{BULLETS}}

</div>

<img class="photo" src="{{PHOTO_PATH}}" alt="Speaker" />
