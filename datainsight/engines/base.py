"""Abstract data engine interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


class BaseEngine(ABC):
    """Every engine works on tables (DataFrames). Raw data is never overwritten;
    cleaning produces a new version with undo capability."""

    @abstractmethod
    def profile(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Column names, types, missing counts, summary statistics."""
        ...

    @abstractmethod
    def missing_report(self, df: pd.DataFrame) -> Dict[str, int]:
        """Per-column missing-value counts."""
        ...

    @abstractmethod
    def clean_missing(self, df: pd.DataFrame, plan: Dict[str, dict]) -> Tuple:
        """Apply per-column strategies; return (cleaned_df, change_log)."""
        ...

    @abstractmethod
    def quality_score(self, df: pd.DataFrame) -> Dict[str, Any]:
        ...

    @abstractmethod
    def detect_privacy(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        ...

    @abstractmethod
    def aggregate(self, df: pd.DataFrame, chart_plan: Dict[str, Any]) -> Dict[str, Any]:
        """Run the aggregations a chart plan needs (Databricks SQL or pandas)."""
        ...

    @abstractmethod
    def run_job(self, job_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Start an asynchronous job (Databricks Jobs API) or run inline."""
        ...
