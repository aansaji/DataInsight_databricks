"""Missing values (Module 5) + quality score (Module 6).

Every cleaning run creates a new table version; raw data is never overwritten.
"""

from __future__ import annotations

import os
from flask import (Blueprint, flash, redirect, render_template, request,
                   session, url_for)

from datainsight import db
from datainsight.engines import get_engine
from datainsight.forms import MissingValueForm
from datainsight.models import CleaningRun, QualityScore, TableVersion, Upload
from datainsight.utils import load_dataframe, log_activity, save_dataframe

cleaning_bp = Blueprint("cleaning", __name__, url_prefix="/cleaning")


def _user_id():
    return session.get("user_id")


@cleaning_bp.route("/new", methods=["GET", "POST"])
def new():
    upload_id = request.args.get("upload_id", type=int)
    sheet = request.args.get("sheet")
    upload = db.session.get(Upload, upload_id) if upload_id else None
    if not upload or (_user_id() and upload.user_id != _user_id()):
        flash("Upload not found.", "error")
        return redirect(url_for("upload.index"))

    version = upload.current_version()
    df = load_dataframe(version.stored_path)
    engine = get_engine()
    missing = engine.missing_report(df)
    total_missing = sum(missing.values())

    form = MissingValueForm()
    form.column.choices = [(c, c) for c in df.columns]

    if form.validate_on_submit():
        column = form.column.data
        strategy = form.strategy.data
        value = form.value.data if strategy == "constant" else None
        plan = {column: {"strategy": strategy, "value": value}}

        before_df = load_dataframe(version.stored_path)
        cleaned, changelog = engine.clean_missing(before_df, plan)

        # new version (undo-safe: raw and prior versions kept)
        new_version_number = (db.session.query(db.func.max(TableVersion.version_number))
                              .filter_by(upload_id=upload.id).scalar() or -1) + 1
        # mark prior versions not current
        db.session.query(TableVersion).filter_by(upload_id=upload.id).update({TableVersion.is_current: False})
        new_path = version.stored_path  # will be versioned by filename
        base, ext = os.path.splitext(version.stored_path)
        new_path = f"{base}_v{new_version_number}{ext or '.parquet'}"
        save_dataframe(cleaned, new_path)

        new_version = TableVersion(
            upload_id=upload.id,
            version_number=new_version_number,
            is_current=True,
            is_raw=False,
            stored_path=new_path,
            row_count=len(cleaned),
            col_count=len(cleaned.columns),
            note=f"Cleaned column '{column}' ({strategy})",
        )
        db.session.add(new_version)
        db.session.flush()

        missing_after = engine.missing_report(cleaned)
        run = CleaningRun(
            version_id=new_version.id,
            user_id=_user_id(),
            column=column,
            strategy=strategy,
            value=value,
            missing_before=missing.get(column, 0),
            missing_after=missing_after.get(column, 0),
            change_log=changelog,
        )
        db.session.add(run)

        q_after = engine.quality_score(cleaned)
        q_before = QualityScore(
            version_id=new_version.id,
            score=q_after["score"],
            details=q_after,
        )
        db.session.add(q_before)
        db.session.commit()

        log_activity(_user_id(), "clean",
                     f"Upload {upload.id} version {new_version_number}: {column} -> {strategy}")
        flash(f"Cleaned '{column}' using {strategy}. Quality score now {q_after['score']}%.",
              "success")
        return redirect(url_for("cleaning.result", version_id=new_version.id))

    return render_template("cleaning.html", upload=upload, version=version,
                           missing=missing, total_missing=total_missing, form=form)


@cleaning_bp.route("/<int:version_id>/result")
def result(version_id):
    version = db.session.get(TableVersion, version_id)
    if not version:
        flash("Version not found.", "error")
        return redirect(url_for("upload.index"))
    upload = version.upload
    if _user_id() and upload.user_id != _user_id():
        flash("Not your data.", "error")
        return redirect(url_for("upload.index"))
    df = load_dataframe(version.stored_path)
    engine = get_engine()
    q = engine.quality_score(df)
    missing = engine.missing_report(df)
    runs = (db.session.query(CleaningRun).filter_by(version_id=version_id)
            .order_by(CleaningRun.created_at.desc()).all())
    scores = (db.session.query(QualityScore).filter_by(version_id=version_id)
              .order_by(QualityScore.created_at.desc()).all())
    return render_template("cleaning_result.html", upload=upload, version=version,
                           df_head=df.head(10).to_dict("records"), columns=df.columns.tolist(),
                           quality=q, missing=missing, runs=runs, scores=scores)


@cleaning_bp.route("/<int:version_id>/quality")
def quality(version_id):
    version = db.session.get(TableVersion, version_id)
    if not version or (_user_id() and version.upload.user_id != _user_id()):
        flash("Not found.", "error")
        return redirect(url_for("upload.index"))
    df = load_dataframe(version.stored_path)
    engine = get_engine()
    q = engine.quality_score(df)
    return render_template("quality.html", version=version, quality=q)
