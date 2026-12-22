"""Module 9: Claude layer — rule-based fallback plan & summary."""

from datainsight.claude.layer import ClaudeLayer


def test_fallback_bar_plan():
    layer = ClaudeLayer()
    plan = layer._plan_fallback({
        "columns": ["region", "sales"], "dtypes": {"region": "object", "sales": "int64"},
    })
    assert plan["chart_type"] == "bar"
    assert plan["x"] == "region"
    assert plan["y"] == "sales"


def test_fallback_line_plan():
    layer = ClaudeLayer()
    plan = layer._plan_fallback({
        "columns": ["sales"], "dtypes": {"sales": "float64"},
    })
    assert plan["chart_type"] == "line"
    assert plan["y"] == "sales"


def test_fallback_summary_mentions_role():
    layer = ClaudeLayer()
    summary = layer._summarize_fallback({
        "columns": ["a", "b"], "role": "Student", "stats": {},
    })
    assert "Student" in summary or "role context" in summary.lower()
