"""SQLite metadata models for DataInsight+.

Users, uploads, cleaning runs, quality scores, privacy rules, dashboards,
job runs and the activity log all live here. Table *files* live in
instance/uploads; table *versions* are stored as files under instance/data.
Raw data is never overwritten: every cleaning run creates a new version.
"""

from __future__ import annotations

from datetime import datetime, timezone

from werkzeug.security import generate_password_hash, check_password_hash

from datainsight import db


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")  # guest/user/admin
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)

    uploads = db.relationship("Upload", backref="uploader", lazy="dynamic",
                              cascade="all, delete-orphan")
    cleaning_runs = db.relationship("CleaningRun", backref="user", lazy="dynamic")
    dashboards = db.relationship("Dashboard", backref="owner", lazy="dynamic")
    job_runs = db.relationship("JobRun", backref="user", lazy="dynamic")
    activity_logs = db.relationship("ActivityLog", backref="actor", lazy="dynamic")
    claude_logs = db.relationship("ClaudeLog", backref="user", lazy="dynamic")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def is_admin(self) -> bool:
        return self.role == "admin"

    def __repr__(self):  # pragma: no cover
        return f"<User {self.username}>"


class Upload(db.Model):
    """One uploaded file turned into a table (version 0 = raw)."""

    __tablename__ = "uploads"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False,
                        index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)  # csv/tsv/xlsx/json/pdf/docx
    sheet_name = db.Column(db.String(100), nullable=True)  # Excel only
    row_count = db.Column(db.Integer, nullable=True)
    col_count = db.Column(db.Integer, nullable=True)
    stored_path = db.Column(db.String(512), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=now_utc, nullable=False)

    versions = db.relationship("TableVersion", backref="upload", lazy="dynamic",
                               cascade="all, delete-orphan", order_by="TableVersion.version_number")

    def current_version(self):
        return self.versions.filter_by(is_current=True).first()


class TableVersion(db.Model):
    """A snapshot of a table. Version 0 is the raw upload; never overwritten."""

    __tablename__ = "table_versions"

    id = db.Column(db.Integer, primary_key=True)
    upload_id = db.Column(db.Integer, db.ForeignKey("uploads.id"), nullable=False,
                          index=True)
    version_number = db.Column(db.Integer, nullable=False)
    is_current = db.Column(db.Boolean, default=False, nullable=False)
    is_raw = db.Column(db.Boolean, default=False, nullable=False)
    # path to the persisted table file (parquet/csv) for this version
    stored_path = db.Column(db.String(512), nullable=False)
    row_count = db.Column(db.Integer, nullable=True)
    col_count = db.Column(db.Integer, nullable=True)
    note = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)

    cleaning_runs = db.relationship("CleaningRun", backref="target_version",
                                    lazy="dynamic", cascade="all, delete-orphan")
    quality_scores = db.relationship("QualityScore", backref="version",
                                     lazy="dynamic", cascade="all, delete-orphan")
    privacy_rules = db.relationship("PrivacyRule", backref="version",
                                    lazy="dynamic", cascade="all, delete-orphan")
    dashboards = db.relationship("Dashboard", backref="version", lazy="dynamic")


class CleaningRun(db.Model):
    """One missing-value cleaning action on one column of one version."""

    __tablename__ = "cleaning_runs"

    id = db.Column(db.Integer, primary_key=True)
    version_id = db.Column(db.Integer, db.ForeignKey("table_versions.id"),
                           nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False,
                        index=True)
    column = db.Column(db.String(100), nullable=False)
    strategy = db.Column(db.String(50), nullable=False)  # drop/mean/median/mode/constant
    value = db.Column(db.String(200), nullable=True)  # for 'constant'
    missing_before = db.Column(db.Integer, nullable=True)
    missing_after = db.Column(db.Integer, nullable=True)
    change_log = db.Column(db.JSON, nullable=True)  # row indices affected
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)


class QualityScore(db.Model):
    """Data quality score (0-100) before and after cleaning."""

    __tablename__ = "quality_scores"

    id = db.Column(db.Integer, primary_key=True)
    version_id = db.Column(db.Integer, db.ForeignKey("table_versions.id"),
                           nullable=False, index=True)
    score = db.Column(db.Float, nullable=False)  # 0-100
    details = db.Column(db.JSON, nullable=True)  # per-column completeness etc.
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)


class PrivacyRule(db.Model):
    """Personal-data detection + hide decision for a column."""

    __tablename__ = "privacy_rules"

    id = db.Column(db.Integer, primary_key=True)
    version_id = db.Column(db.Integer, db.ForeignKey("table_versions.id"),
                           nullable=False, index=True)
    column = db.Column(db.String(100), nullable=False)
    detected_type = db.Column(db.String(50), nullable=True)  # email/phone/id/other
    hidden = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)


class Dashboard(db.Model):
    """A role-based dashboard built from a user request via Claude."""

    __tablename__ = "dashboards"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False,
                        index=True)
    version_id = db.Column(db.Integer, db.ForeignKey("table_versions.id"),
                           nullable=False, index=True)
    role = db.Column(db.String(40), nullable=False)
    request_text = db.Column(db.Text, nullable=False)
    chart_plan = db.Column(db.JSON, nullable=True)  # validated plan from Claude
    summary = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)


class JobRun(db.Model):
    """Record of a Databricks job started from the app."""

    __tablename__ = "job_runs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False,
                        index=True)
    job_type = db.Column(db.String(50), nullable=False)  # missing_values/profile/export
    databricks_job_id = db.Column(db.String(100), nullable=True)
    status = db.Column(db.String(30), nullable=False, default="submitted")
    result = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)


class ActivityLog(db.Model):
    """Admin activity log."""

    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True,
                        index=True)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.String(500), nullable=True)
    ip = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)


class ClaudeLog(db.Model):
    """Every Claude API call is logged. Only metadata, never raw rows."""

    __tablename__ = "claude_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True,
                        index=True)
    prompt_type = db.Column(db.String(50), nullable=False)  # chart_plan/summary
    request_summary = db.Column(db.String(500), nullable=False)
    response_summary = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=now_utc, nullable=False)
