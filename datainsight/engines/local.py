"""Local pandas engine — tests, offline work and emergencies only.

Mirrors the Databricks engine interface so the app can swap engines with a
single config flag (DATA_ENGINE).
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Tuple

import pandas as pd

from datainsight.engines.base import BaseEngine
from datainsight.privacy import detect_personal_data, masked_sample
from datainsight.quality import score as quality_score


class LocalEngine(BaseEngine):
    def profile(self, df: pd.DataFrame) -> Dict[str, Any]:
        return {
            "columns": [str(c) for c in df.columns],
            "dtypes": {str(c): str(t) for c, t in df.dtypes.items()},
            "rows": int(len(df)),
            "missing": {str(c): int(df[c].isna().sum()) for c in df.columns},
            "stats": df.describe(include="all").fillna("").to_dict(),
        }

    def missing_report(self, df: pd.DataFrame) -> Dict[str, int]:
        return {str(c): int(df[c].isna().sum()) for c in df.columns}

    def clean_missing(self, df: pd.DataFrame,
                      plan: Dict[str, dict]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """plan: {column: {"strategy": ..., "value": ...}}. Returns (df, changelog)."""
        cleaned = df.copy()
        changelog = {"columns": {}, "total_rows_removed": 0}
        drop_mask = pd.Series(False, index=cleaned.index)

        for column, spec in plan.items():
            if column not in cleaned.columns:
                continue
            strategy = spec.get("strategy", "drop")
            before = int(cleaned[column].isna().sum())
            affected: List[int] = []

            if strategy == "drop":
                miss = cleaned[column].isna()
                drop_mask |= miss
                affected = cleaned.index[miss].tolist()
                cleaned = cleaned.loc[~miss]
            elif strategy == "mean" and pd.api.types.is_numeric_dtype(cleaned[column]):
                miss = cleaned[column].isna()
                val = cleaned[column].mean()
                cleaned.loc[miss, column] = val
                affected = cleaned.index[miss].tolist()
            elif strategy == "median" and pd.api.types.is_numeric_dtype(cleaned[column]):
                miss = cleaned[column].isna()
                val = cleaned[column].median()
                cleaned.loc[miss, column] = val
                affected = cleaned.index[miss].tolist()
            elif strategy == "mode":
                miss = cleaned[column].isna()
                val = cleaned[column].mode()
                fill = val.iloc[0] if not val.empty else None
                cleaned.loc[miss, column] = fill
                affected = cleaned.index[miss].tolist()
            elif strategy == "constant":
                val = spec.get("value")
                miss = cleaned[column].isna()
                cleaned.loc[miss, column] = val
                affected = cleaned.index[miss].tolist()

            changelog["columns"][column] = {
                "strategy": strategy,
                "missing_before": before,
                "missing_after": int(cleaned[column].isna().sum()),
                "affected_rows": [int(i) for i in affected][:1000],
            }

        changelog["total_rows_removed"] = int(drop_mask.sum())
        return cleaned, changelog

    def quality_score(self, df: pd.DataFrame) -> Dict[str, Any]:
        return quality_score(df)

    def detect_privacy(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        return detect_personal_data(df)

    def aggregate(self, df: pd.DataFrame,
                  chart_plan: Dict[str, Any]) -> Dict[str, Any]:
        chart_type = chart_plan.get("chart_type", "bar")
        x = chart_plan.get("x")
        y = chart_plan.get("y")
        agg = chart_plan.get("aggregation", "sum")

        result: Dict[str, Any] = {"chart_type": chart_type, "x": x, "y": y}
        if x and y and x in df.columns and y in df.columns:
            grouped = df.groupby(x)[y]
            if agg == "sum":
                data = grouped.sum()
            elif agg == "avg":
                data = grouped.mean()
            elif agg == "count":
                data = grouped.count()
            elif agg == "min":
                data = grouped.min()
            else:
                data = grouped.max()
            result["labels"] = [str(v) for v in data.index]
            result["values"] = [float(v) if pd.api.types.is_numeric_dtype(type(v)) else v
                                for v in data.values]
        else:
            result["labels"] = []
            result["values"] = []
        return result

    def run_job(self, job_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Runs inline locally; returns a synthetic job record."""
        return {"job_type": job_type, "status": "completed",
                "result": payload, "engine": "local", "job_id": f"local-{uuid.uuid4().hex[:8]}"}
