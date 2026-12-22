"""Data quality score (0-100), before and after cleaning."""

from __future__ import annotations

import pandas as pd


def score(df: pd.DataFrame) -> dict:
    """Completeness-based quality score, 0-100, with per-column detail."""
    if df.empty or len(df.columns) == 0:
        return {"score": 100.0, "columns": {}, "rows": 0}

    total_cells = len(df) * len(df.columns)
    missing_cells = int(df.isna().sum().sum())
    overall = round(100.0 * (1 - missing_cells / total_cells), 2)

    col_detail = {}
    for col in df.columns:
        col_missing = int(df[col].isna().sum())
        col_len = len(df)
        col_detail[str(col)] = {
            "missing": col_missing,
            "completeness": round(100.0 * (1 - col_missing / col_len), 2) if col_len else 100.0,
        }

    return {"score": overall, "columns": col_detail, "rows": int(len(df))}
