"""File upload (Module 2): validate, parse into a table, preview, sheet picker."""

from __future__ import annotations

import os
from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)
from werkzeug.utils import secure_filename

from datainsight import db
from datainsight.engines import get_engine
from datainsight.models import TableVersion, Upload
from datainsight.utils import (allowed_file, extension, list_excel_sheets,
                               load_dataframe, log_activity, parse_upload,
                               save_dataframe)

upload_bp = Blueprint("upload", __name__, url_prefix="/upload")


def _user_id():
    return session.get("user_id")


@upload_bp.route("/")
def index():
    uploads = []
    if _user_id():
        uploads = (db.session.query(Upload).filter_by(user_id=_user_id())
                   .order_by(Upload.uploaded_at.desc()).all())
    return render_template("upload.html", uploads=uploads)


@upload_bp.route("/new", methods=["GET", "POST"])
def new():
    if request.method == "POST":
        file_storage = request.files.get("file")
        sheet_name = request.form.get("sheet_name") or None
        if not file_storage or file_storage.filename == "":
            flash("Please choose a file.", "error")
            return redirect(url_for("upload.new"))
        if not allowed_file(file_storage.filename):
            flash("File type not accepted. Use CSV, TSV, Excel (.xlsx), JSON, PDF or Word (.docx).",
                  "error")
            return redirect(url_for("upload.new"))

        filename = secure_filename(file_storage.filename)
        ext = extension(filename)
        size_limit_mb = current_app.config.get("DEFAULT_SIZE_LIMITS", {}).get(ext, 25)
        file_storage.seek(0, os.SEEK_END)
        size_mb = file_storage.tell() / (1024 * 1024)
        file_storage.seek(0)
        if size_mb > size_limit_mb:
            flash(f"File too large for {ext}: limit is {size_limit_mb} MB.", "error")
            return redirect(url_for("upload.new"))

        stored_name = f"{os.urandom(8).hex()}_{filename}"
        stored_path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name)
        file_storage.save(stored_path)

        try:
            with open(stored_path, "rb") as fh:
                class _FS:
                    filename = filename
                    stream = fh
                df, meta = parse_upload(_FS, sheet_name=sheet_name)
        except ValueError as exc:
            flash(str(exc), "error")
            os.remove(stored_path)
            return redirect(url_for("upload.new"))
        except Exception as exc:  # pragma: no cover
            flash(f"Could not read the file: {exc}", "error")
            os.remove(stored_path)
            return redirect(url_for("upload.new"))

        engine = get_engine()
        engine.profile(df)

        upload = Upload(
            user_id=_user_id(),
            original_filename=filename,
            stored_filename=stored_name,
            file_type=ext,
            sheet_name=meta.get("sheet_name"),
            row_count=meta["row_count"],
            col_count=meta["col_count"],
            stored_path=stored_path,
        )
        db.session.add(upload)
        db.session.flush()

        raw_version = TableVersion(
            upload_id=upload.id,
            version_number=0,
            is_current=True,
            is_raw=True,
            stored_path=stored_path,
            row_count=meta["row_count"],
            col_count=meta["col_count"],
            note="Raw upload",
        )
        db.session.add(raw_version)
        db.session.commit()

        log_activity(_user_id(), "upload", f"Uploaded {filename} ({ext})")
        flash(f"Uploaded {filename} — {meta['row_count']} rows x {meta['col_count']} columns.",
              "success")
        return redirect(url_for("upload.preview", upload_id=upload.id))

    return render_template("upload_new.html")


@upload_bp.route("/<int:upload_id>/preview")
def preview(upload_id):
    upload = db.session.get(Upload, upload_id)
    if not upload or (_user_id() and upload.user_id != _user_id()):
        flash("Upload not found.", "error")
        return redirect(url_for("upload.index"))
    version = upload.current_version()
    df = load_dataframe(version.stored_path)
    engine = get_engine()
    profile = engine.profile(df)
    sheets = list_excel_sheets(version.stored_path) if upload.file_type in ("xlsx", "xls") else []
    return render_template("preview.html", upload=upload, version=version,
                           profile=profile, columns=df.columns.tolist(),
                           head=df.head(10).to_dict("records"), sheets=sheets)


@upload_bp.route("/<int:upload_id>/sheet", methods=["POST"])
def pick_sheet(upload_id):
    upload = db.session.get(Upload, upload_id)
    if not upload or upload.file_type not in ("xlsx", "xls"):
        flash("Sheet picker only applies to Excel files.", "error")
        return redirect(url_for("upload.preview", upload_id=upload_id))
    sheet_name = request.form.get("sheet_name")
    if not sheet_name:
        flash("Choose a sheet.", "error")
        return redirect(url_for("upload.preview", upload_id=upload_id))

    stored_path = upload.stored_path
    try:
        with open(stored_path, "rb") as fh:
            class _FS:
                filename = upload.original_filename
                stream = fh
            df, meta = parse_upload(_FS, sheet_name=sheet_name)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("upload.preview", upload_id=upload_id))
    except Exception as exc:  # pragma: no cover
        flash(f"Could not read sheet '{sheet_name}': {exc}", "error")
        return redirect(url_for("upload.preview", upload_id=upload_id))

    save_dataframe(df, stored_path)
    version = upload.current_version()
    version.sheet_name = sheet_name
    version.row_count = meta["row_count"]
    version.col_count = meta["col_count"]
    upload.row_count = meta["row_count"]
    upload.col_count = meta["col_count"]
    db.session.commit()
    log_activity(_user_id(), "sheet_pick", f"Upload {upload.id}: sheet '{sheet_name}'")
    flash(f"Using sheet '{sheet_name}' — {meta['row_count']} rows x {meta['col_count']} columns.", "success")
    return redirect(url_for("cleaning.new", upload_id=upload.id, sheet=sheet_name))
