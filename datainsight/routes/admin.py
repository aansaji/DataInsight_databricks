"""Admin and activity log (Module 12)."""

from __future__ import annotations

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)

from datainsight import db
from datainsight.config import Config
from datainsight.models import ActivityLog, User
from datainsight.utils import log_activity

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _require_admin():
    uid = session.get("user_id")
    if not uid:
        return None
    user = db.session.get(User, uid)
    return user if (user and user.is_admin()) else None


@admin_bp.route("/")
def index():
    user = _require_admin()
    if not user:
        flash("Admin access required.", "error")
        return redirect(url_for("auth.login"))
    users = db.session.query(User).order_by(User.username).all()
    logs = (db.session.query(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(100).all())
    return render_template("admin.html", user=user, users=users, logs=logs,
                           roles=Config.ROLES,
                           claude_enabled=current_app.config.get("CLAUDE_ENABLED", True),
                           data_engine=current_app.config.get("DATA_ENGINE", "local"))


@admin_bp.route("/toggle_account/<int:user_id>", methods=["POST"])
def toggle_account(user_id):
    user = _require_admin()
    if not user:
        flash("Admin access required.", "error")
        return redirect(url_for("auth.login"))
    target = db.session.get(User, user_id)
    if not target:
        flash("User not found.", "error")
        return redirect(url_for("admin.index"))
    if target.is_admin():
        flash("Cannot disable another admin account.", "error")
        return redirect(url_for("admin.index"))
    target.is_active = not target.is_active
    db.session.commit()
    log_activity(user.id, "toggle_account",
                 f"Account {target.username} active={target.is_active}")
    flash(f"Account {target.username} {'enabled' if target.is_active else 'disabled'}.",
          "success")
    return redirect(url_for("admin.index"))


@admin_bp.route("/size_limit", methods=["POST"])
def size_limit():
    user = _require_admin()
    if not user:
        flash("Admin access required.", "error")
        return redirect(url_for("auth.login"))
    ext = request.form.get("ext")
    limit_mb = request.form.get("limit_mb", type=int)
    if not ext or limit_mb is None:
        flash("Provide file type and size limit (MB).", "error")
        return redirect(url_for("admin.index"))
    limits = dict(current_app.config.get("DEFAULT_SIZE_LIMITS", {}))
    limits[ext.lower()] = limit_mb
    current_app.config["DEFAULT_SIZE_LIMITS"] = limits
    log_activity(user.id, "size_limit", f"{ext}: {limit_mb} MB")
    flash(f"Size limit for {ext} set to {limit_mb} MB.", "success")
    return redirect(url_for("admin.index"))


@admin_bp.route("/claude_toggle", methods=["POST"])
def claude_toggle():
    user = _require_admin()
    if not user:
        flash("Admin access required.", "error")
        return redirect(url_for("auth.login"))
    enabled = current_app.config.get("CLAUDE_ENABLED", True)
    current_app.config["CLAUDE_ENABLED"] = not enabled
    log_activity(user.id, "claude_toggle",
                 f"Claude helper {'on' if not enabled else 'off'} (rule-based fallback takes over)")
    flash(f"Claude helper {'enabled' if not enabled else 'disabled'}. "
          f"{'Rule-based fallback is active.' if not enabled else ''}", "success")
    return redirect(url_for("admin.index"))


@admin_bp.route("/activity")
def activity():
    user = _require_admin()
    if not user:
        flash("Admin access required.", "error")
        return redirect(url_for("auth.login"))
    page = request.args.get("page", 1, type=int)
    per_page = 50
    logs = (db.session.query(ActivityLog).order_by(ActivityLog.created_at.desc())
            .offset((page - 1) * per_page).limit(per_page).all())
    return render_template("activity.html", logs=logs, page=page)
