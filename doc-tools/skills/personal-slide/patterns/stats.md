<!--
  パターン: 数値強調
  用途: KPI、成果、インパクトのある数字
  変数: {{HEADING}}, {{STAT1_VALUE}}, {{STAT1_LABEL}}, {{STAT2_VALUE}}, {{STAT2_LABEL}}, {{STAT3_VALUE}}, {{STAT3_LABEL}}
-->

---

## {{HEADING}}

<div class="grid-3" style="margin-top: 2.5rem;">

<div style="text-align: center;">
<span style="font-size: 3.5rem; font-weight: 700; color: var(--blue); font-family: 'JetBrains Mono', monospace;">
{{STAT1_VALUE}}
</span>
<p style="font-size: 1rem; color: var(--text-muted); margin-top: 0.5rem;">
{{STAT1_LABEL}}
</p>
</div>

<div style="text-align: center;">
<span style="font-size: 3.5rem; font-weight: 700; color: var(--cyan); font-family: 'JetBrains Mono', monospace;">
{{STAT2_VALUE}}
</span>
<p style="font-size: 1rem; color: var(--text-muted); margin-top: 0.5rem;">
{{STAT2_LABEL}}
</p>
</div>

<div style="text-align: center;">
<span style="font-size: 3.5rem; font-weight: 700; color: var(--magenta); font-family: 'JetBrains Mono', monospace;">
{{STAT3_VALUE}}
</span>
<p style="font-size: 1rem; color: var(--text-muted); margin-top: 0.5rem;">
{{STAT3_LABEL}}
</p>
</div>

</div>
