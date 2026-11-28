<!--
  パターン: 図付きスライド（テキスト上・画像2枚横並び、オプションで3枚目を下段全幅）
  用途: ダッシュボードのBefore/After、アーキ図と参考図の並列表示など
  変数: {{HEADING}}, {{BULLETS}}, {{IMAGE1_PATH}}, {{IMAGE1_ALT}},
        {{IMAGE2_PATH}}, {{IMAGE2_ALT}}, [{{IMAGE3_PATH}}, {{IMAGE3_ALT}}]
  依存: templates/light-base.md （section.figure-tight-right 定義）

  3枚目を置くと :has(> p:nth-of-type(3)) で上2枚が自動で縮小される。
  3枚目不要なら該当行ごと削除。画像キャプションを出したいなら
  図の <p> を <p>...<span class="slide-caption">注釈</span></p> のようにせず、
  専用の figure-tight-stack-left パターンを使うこと。
-->

---

<!-- _class: figure-tight-right -->

<div class="figure-side-head">

## {{HEADING}}

{{BULLETS}}

</div>

![{{IMAGE1_ALT}}]({{IMAGE1_PATH}})

![{{IMAGE2_ALT}}]({{IMAGE2_PATH}})

![{{IMAGE3_ALT}}]({{IMAGE3_PATH}})
