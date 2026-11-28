<!--
  パターン: まとめスライド（箇条書き + スピーカー写真 + QR + CTA）
  用途: 最終スライド直前。発信チャネルへの誘導を自然に置く
  変数: {{HEADING}}, {{BULLETS}},
        {{SPEAKER_PHOTO_PATH}},
        {{CTA_LINE1}}, {{CTA_LINE2}}, {{URL_LABEL}}, {{URL}},
        {{QR_PATH}}, {{QR_ALT}}
  依存: templates/light-base.md （section.figure-qr 定義）

  注意: figure-qr-footer の内側は 1fr | 写真 | QR | 1fr の4カラムグリッド。
        SVG foreignObject 内で flex center が効かないケースへの対処なので、
        .figure-qr-speaker / .figure-qr-aside のクラスは必須。
-->

---

<!-- _class: figure-qr -->

## {{HEADING}}

{{BULLETS}}

<div class="figure-qr-footer">
  <img class="figure-qr-speaker" src="{{SPEAKER_PHOTO_PATH}}" alt="Speaker" />
  <div class="figure-qr-aside">
    <p class="figure-qr-cta">{{CTA_LINE1}}</p>
    <p class="figure-qr-cta">{{CTA_LINE2}}</p>
    <p class="figure-qr-url"><a href="{{URL}}">{{URL_LABEL}}</a></p>
    <img src="{{QR_PATH}}" alt="{{QR_ALT}}" />
  </div>
</div>
