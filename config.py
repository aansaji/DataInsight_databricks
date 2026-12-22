"""DataInsight+ configuration.

Databricks and the Claude API are core to the design. The local pandas engine and
the rule-based chart fallback exist only for tests, offline work and emergencies.
"""
from __future__ import annotations

import os
from pathlib import Path

try:  # pragma: no cover - optional in minimal installs
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR = INSTANCE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    WTF_CSRF_ENABLED = True
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL", f"sqlite:///{INSTANCE_DIR / 'datainsight.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- uploads -----------------------------------------------------
    UPLOAD_FOLDER = str(UPLOAD_DIR)
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024
    ALLOWED_EXTENSIONS = {"csv", "tsv", "xlsx", "json", "pdf", "docx"}
    # Per-type default size limits (MB); admin can adjust at runtime.
    DEFAULT_SIZE_LIMITS = {"csv": 25, "tsv": 25, "xlsx": 25, "json": 25,
                           "pdf": 25, "docx": 25}

    # --- data engine -------------------------------------------------
    # "databricks" = Delta Lake + PySpark via Jobs/SQL APIs (core).
    # "local"      = pandas fallback (tests / offline / emergencies only).
    DATA_ENGINE = os.getenv("DATA_ENGINE", "local")

    # --- Databricks --------------------------------------------------
    DATABRICKS_HOST = os.getenv("DATABRICKS_HOST")
    DATABRICKS_TOKEN = os.getenv("DATABRICKS_TOKEN")
    DATABRICKS_HTTP_PATH = os.getenv("DATABRICKS_HTTP_PATH")  # SQL warehouse
    DATABRICKS_JOB_CLUSTER_ID = os.getenv("DATABRICKS_JOB_CLUSTER_ID")

    # --- Claude ------------------------------------------------------
    CLAUDE_ENABLED = os.getenv("CLAUDE_ENABLED", "true").lower() == "true"
    CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY")
    CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-3-5-sonnet-20241022")

    # --- roles -------------------------------------------------------
    ROLES = ["Student", "Data analyst", "Business analyst", "Company"]

    PER_PAGE = 25
