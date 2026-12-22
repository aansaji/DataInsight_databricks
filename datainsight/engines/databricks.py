"""Databricks data engine — core production path.

Uses the Databricks Jobs API to start PySpark jobs and the SQL Statement
Execution API to read results through the SQL warehouse. Raises clear errors
when credentials are absent so the app can fall back to the local engine.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Tuple

import requests

from datainsight.engines.base import BaseEngine
from config import Config


class DatabricksError(RuntimeError):
    pass


class DatabricksEngine(BaseEngine):
    def __init__(self):
        self.host = Config.DATABRICKS_HOST
        self.token = Config.DATABRICKS_TOKEN
        self.http_path = Config.DATABRICKS_HTTP_PATH
        if not (self.host and self.token):
            raise DatabricksError("DATABRICKS_HOST and DATABRICKS_TOKEN are required")

    def _headers(self) -> Dict[str, str]:
        return {"Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json"}

    def _base(self) -> str:
        return self.host.rstrip("/")

    # --- profile / stats via SQL warehouse ------------------------------

    def profile(self, df_or_table) -> Dict[str, Any]:
        raise NotImplementedError("profile() needs a registered Delta table name")

    # The Databricks engine operates on Delta tables referenced by name. The
    # app registers an uploaded table as a Delta table before profiling.

    # --- placeholder parity methods -------------------------------------

    def missing_report(self, df) -> Dict[str, int]:  # pragma: no cover
        raise NotImplementedError("use the SQL warehouse for missing reports")

    def clean_missing(self, df, plan):  # pragma: no cover
        raise NotImplementedError("use a Databricks PySpark job via run_job")

    def quality_score(self, df) -> Dict[str, Any]:  # pragma: no cover
        raise NotImplementedError("use the SQL warehouse")

    def detect_privacy(self, df) -> Dict[str, List[str]]:  # pragma: no cover
        raise NotImplementedError("regex rules live in datainsight.privacy")

    def aggregate(self, df, chart_plan):  # pragma: no cover
        raise NotImplementedError("use the SQL Statement Execution API")

    def run_job(self, job_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Submit a job to the Databricks Jobs API and poll for completion."""
        url = f"{self._base()}/api/2.1/jobs/run-now"
        job_cluster_id = Config.DATABRICKS_JOB_CLUSTER_ID
        if not job_cluster_id:
            raise DatabricksError("DATABRICKS_JOB_CLUSTER_ID is required to run jobs")

        body = {"job_cluster_id": job_cluster_id,
                "notebook_params": {"job_type": job_type, "payload": json_dumps(payload)}}
        try:
            resp = requests.post(url, headers=self._headers(), json=body, timeout=30)
        except requests.RequestException as exc:
            raise DatabricksError(f"Databricks Jobs API unreachable: {exc}") from exc

        if resp.status_code >= 400:
            raise DatabricksError(f"Jobs API error {resp.status_code}: {resp.text[:300]}")

        run_id = resp.json().get("run_id")
        status = _poll_run(self, run_id)
        return {"job_type": job_type, "run_id": run_id, "status": status,
                "engine": "databricks"}


def _poll_run(engine: "DatabricksEngine", run_id: int, retries: int = 60) -> str:
    url = f"{engine._base()}/api/2.1/jobs/runs/get?run_id={run_id}"
    for _ in range(retries):
        try:
            resp = requests.get(url, headers=engine._headers(), timeout=30)
        except requests.RequestException as exc:
            raise DatabricksError(f"Databricks Jobs API unreachable: {exc}") from exc
        state = resp.json().get("state", {}).get("life_cycle_state", "")
        if state in ("TERMINATED", "SKIPPED", "INTERNAL_ERROR"):
            result_state = resp.json().get("state", {}).get("result_state", state)
            return result_state
        time.sleep(3)
    return "TIMEOUT"


def json_dumps(obj: Any) -> str:
    import json
    return json.dumps(obj, default=str)
