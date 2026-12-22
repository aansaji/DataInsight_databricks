"""Export: interactive HTML, PowerPoint deck, cleaned CSV."""

from __future__ import annotations

import io
import os
from typing import Dict

import pandas as pd

from datainsight.quality import score as quality_score


def export_csv(df: pd.DataFrame) -> bytes:
    """Cleaned CSV that opens in Power BI."""
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def export_html(df: pd.DataFrame, chart_plan: Dict, summary: str, title: str) -> str:
    """Interactive HTML dashboard using Chart.js."""
    labels = chart_plan.get("labels", []) or []
    values = chart_plan.get("values", []) or []
    chart_type = chart_plan.get("chart_type", "bar")
    labels_json = json_dumps(labels)
    values_json = json_dumps(values)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 2rem; color: #222; }}
  h1 {{ font-size: 1.5rem; margin-bottom: 0.5rem; }}
  .card {{ border: 1px solid #ddd; border-radius: 8px; padding: 1rem; margin: 1rem 0; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 0.9rem; }}
  th, td {{ border: 1px solid #ddd; padding: 4px 8px; text-align: left; }}
  th {{ background: #f4f4f4; }}
  canvas {{ max-width: 100%; height: auto; }}
  .muted {{ color: #666; font-size: 0.9rem; }}
</style>
</head>
<body>
<h1>{title}</h1>
<div class="card">
  <h2>Summary</h2>
  <p class="muted">{summary}</p>
</div>
<div class="card">
  <h2>Chart: {chart_plan.get('title','')}</h2>
  <canvas id="chart" width="700" height="400"></canvas>
</div>
<div class="card">
  <h2>Data ({len(df)} rows x {len(df.columns)} columns)</h2>
  {df.head(50).to_html(index=False, border=0)}
</div>
<script>
const ctx = document.getElementById('chart').getContext('2d');
new Chart(ctx, {{
  type: '{chart_type}',
  data: {{
    labels: {labels_json},
    datasets: [{{
      label: '{chart_plan.get('y','value')}',
      data: {values_json},
      borderColor: '#0066cc',
      backgroundColor: 'rgba(0,102,204,0.2)',
      fill: false
    }}]
  }},
  options: {{ responsive: true, plugins: {{ title: {{ display: true, text: '{chart_plan.get('title','')}' }} }} }}
}});
</script>
</body>
</html>
"""
    return html


def export_pptx(df: pd.DataFrame, chart_plan: Dict, summary: str, title: str) -> bytes:
    """Build a PowerPoint deck with title, summary, chart image placeholder, and table slide."""
    from pptx import Presentation
    from pptx.util import Inches, Pt

    prs = Presentation()
    # Slide 1: title
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    slide.shapes.title.text = title
    slide.placeholders[1].text = "DataInsight+ exported dashboard"

    # Slide 2: summary
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Summary"
    tf = slide.placeholders[1].text_frame
    tf.text = summary

    # Slide 3: chart plan
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = f"Chart: {chart_plan.get('title','')}"
    tf = slide.placeholders[1].text_frame
    tf.text = (f"Type: {chart_plan.get('chart_type')}\n"
               f"X: {chart_plan.get('x')}\nY: {chart_plan.get('y')}\n"
               f"Aggregation: {chart_plan.get('aggregation')}\n"
               f"{chart_plan.get('reasoning','')}")

    # Slide 4: data head
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Data preview"
    rows = min(len(df), 10) + 1
    cols = len(df.columns)
    shape = slide.shapes.add_table(rows, cols, Inches(0.5), Inches(1.5),
                                   Inches(9), Inches(4)).table
    for j, c in enumerate(df.columns):
        shape.cell(0, j).text = str(c)
    for i in range(rows - 1):
        for j in range(cols):
            shape.cell(i + 1, j).text = str(df.iloc[i, j])

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def quality_before_after(before_df: pd.DataFrame,
                         after_df: pd.DataFrame) -> Dict[str, float]:
    return {"before": quality_score(before_df)["score"],
            "after": quality_score(after_df)["score"]}


def json_dumps(obj: Any) -> str:
    import json
    return json.dumps(obj, default=str)
