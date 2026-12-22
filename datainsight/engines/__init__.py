"""Pluggable data engines: Databricks (core) or local pandas fallback."""

from __future__ import annotations

from datainsight.engines.base import BaseEngine
from datainsight.engines.local import LocalEngine
from datainsight.engines.databricks import DatabricksEngine

__all__ = ["BaseEngine", "LocalEngine", "DatabricksEngine", "get_engine"]


def get_engine() -> BaseEngine:
    from config import Config
    engine_name = Config.DATA_ENGINE
    if engine_name == "databricks":
        return DatabricksEngine()
    return LocalEngine()
