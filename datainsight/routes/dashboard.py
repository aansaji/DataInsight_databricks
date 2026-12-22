"""Roles (Module 8) + Claude layer (Module 9) + dashboard page (Module 10)."""

from __future__ import annotations

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)

from datainsight import db
from datainsight.claude import ClaudeLayer
from datainsight.config import Config
from datainsight.engines import get_engine
from datainsight.models import Dashboard, TableVersion, Upload, User
from datainsight.privacy import detect_personal_data, masked_sample
from datainsight.utils import load_dataframe, log_activity

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")


def _user_id():
    return session.get("user_id")


@dashboard_bp.route("/", methods=["GET", "POST"])
def index():
    if not _user_id():
        flash("Log in to build dashboards.", "error")
        return redirect(url_for("auth.login"))

    versions = (db.session.query(TableVersion).join(Upload)
                .filter(Upload.user_id == _user_id(), TableVersion.is_current == True)
                .all())  # noqa: E712

    selected_id = request.args.get("version_id", type=int)
    version = None
    df = None
    plan = None
    summary = None
    privacy_findings = {}

    if selected_id:
        version = db.session.get(TableVersion, selected_id)
        if not version or version.upload.user_id != _user_id():
            flash("Table version not found.", "error")
            return redirect(url_for("dashboard.index"))
        df = load_dataframe(version.stored_path)
        privacy_findings = detect_personal_data(df)

    form_role = request.form.get("role") or Config.ROLES[0]
    request_text = request.form.get("request_text", "")

    if request.method == "POST" and request_text and version:
        engine = get_engine()
        profile = engine.profile(df)
        claude = ClaudeLayer(user=db.session.get(User, _user_id()))
        plan = claude.plan_chart(
            columns=profile["columns"],
            dtypes=profile["dtypes"],
            stats=profile["stats"],
            request_text=request_text,
            role=form_role,
        )
        aggregated = engine.aggregate(df, plan)
        plan.update(aggregated)

        # summary uses only metadata + masked samples
        samples = {c: masked_sample(df, c) for c in df.columns
                   if c in privacy_findings}
        summary = claude.summarize(
            columns=profile["columns"],
            dtypes=profile["dtypes"],
            stats=profile["stats"],
            masked_samples=samples,
            role=form_role,
            chart_plan=plan,
        )

        dashboard = Dashboard(
            user_id=_user_id(),
            version_id=version.id,
            role=form_role,
            request_text=request_text,
            chart_plan=plan,
            summary=summary,
        )
        db.session.add(dashboard)
        db.session.commit()
        log_activity(_user_id(), "dashboard",
                     f"Built dashboard for upload {version.upload_id} role {form_role}")
        flash("Dashboard built.", "success")

    return render_template("dashboard.html", versions=versions, version=version,
                           df_head=df.head(10).to_dict("records") if df is not None else None,
                           columns=df.columns.tolist() if df is not None else [],
                           plan=plan, summary=summary,
                           form_role=form_role, request_text=request_text,
                           roles=Config.ROLES, privacy_findings=privacy_findings)
