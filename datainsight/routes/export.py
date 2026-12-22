"""Export (Module 11): interactive HTML, PowerPoint deck, cleaned CSV."""

from __future__ import annotations

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, send_file, url_for)

from datainsight import db
from datainsight.engines import get_engine
from datainsight.models import Dashboard, TableVersion, Upload
from datainsight.export_utils import export_csv, export_html, export_pptx
from datainsight.utils import load_dataframe, log_activity

export_bp = Blueprint("export", __name__, url_prefix="/export")


def _user_id():
    return session.get("user_id")


@export_bp.route("/")
def index():
    if not _user_id():
        flash("Log in to export.", "error")
        return redirect(url_for("auth.login"))
    dashboards = (db.session.query(Dashboard).filter_by(user_id=_user_id())
                  .order_by(Dashboard.created_at.desc()).all())
    return render_template("export.html", dashboards=dashboards)


@export_bp.route("/<int:dashboard_id>/<fmt>")
def download(dashboard_id, fmt):
    if not _user_id():
        flash("Log in to export.", "error")
        return redirect(url_for("auth.login"))
    dashboard = db.session.get(Dashboard, dashboard_id)
    if not dashboard or dashboard.user_id != _user_id():
        flash("Dashboard not found.", "error")
        return redirect(url_for("export.index"))

    version = dashboard.version
    df = load_dataframe(version.stored_path)
    engine = get_engine()
    plan = dict(dashboard.chart_plan or {})
    aggregated = engine.aggregate(df, plan)
    plan.update(aggregated)
    title = f"{dashboard.upload.original_filename} — {dashboard.role}"

    if fmt == "csv":
        data = export_csv(df)
        return send_file(__import__("io").BytesIO(data),
                         mimetype="text/csv",
                         as_attachment=True,
                         download_name=f"{version.upload.original_filename.rsplit('.',1)[0]}_cleaned.csv")
    if fmt == "html":
        html = export_html(df, plan, dashboard.summary or "", title)
        return send_file(__import__("io").BytesIO(html.encode("utf-8")),
                         mimetype="text/html",
                         as_attachment=True,
                         download_name=f"dashboard_{dashboard.id}.html")
    if fmt == "pptx":
        data = export_pptx(df, plan, dashboard.summary or "", title)
        return send_file(__import__("io").BytesIO(data),
                         mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                         as_attachment=True,
                         download_name=f"dashboard_{dashboard.id}.pptx")

    flash("Unknown export format.", "error")
    return redirect(url_for("export.index"))
