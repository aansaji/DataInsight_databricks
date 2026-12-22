"""Helpers: safe filenames, file-type detection, parsing uploads into tables."""

from __future__ import annotations

import io
import json
import os
from typing import Tuple

import filetype
import pandas as pd
from werkzeug.utils import secure_filename

from config import Config


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def extension(filename: str) -> str:
    return filename.rsplit(".", 1)[1].lower()


def safe_stored_name(filename: str) -> str:
    return secure_filename(filename)


def detect_kind(file_storage) -> str:
    """Best-effort kind detection by extension then magic bytes."""
    name = getattr(file_storage, "filename", "") or ""
    ext = extension(name)
    if ext in Config.ALLOWED_EXTENSIONS:
        return ext
    # fall back to magic bytes for anything without a trustworthy extension
    kind = filetype.guess(file_storage.stream.read(4096))
    file_storage.stream.seek(0)
    return kind.extension if kind else "unknown"


def parse_upload(file_storage, sheet_name: str | None = None) -> Tuple[pd.DataFrame, dict]:
    """Turn an uploaded file into a (DataFrame, metadata) pair.

    Every file type is converted into a table first, so downstream steps are
    identical regardless of source. Returns the dataframe and a metadata dict.
    """
    name = getattr(file_storage, "filename", "") or "upload"
    ext = extension(name)
    meta: dict = {"file_type": ext, "sheet_name": sheet_name}

    file_storage.stream.seek(0)
    raw = file_storage.stream.read()

    if ext == "csv":
        df = pd.read_csv(io.BytesIO(raw))
    elif ext == "tsv":
        df = pd.read_csv(io.BytesIO(raw), sep="\t")
    elif ext in ("xlsx", "xls"):
        xls = pd.ExcelFile(io.BytesIO(raw))
        sheet = sheet_name or xls.sheet_names[0]
        meta["sheet_name"] = sheet
        meta["available_sheets"] = xls.sheet_names
        df = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, engine="openpyxl")
    elif ext == "json":
        data = json.loads(raw)
        # Flatten deeply nested JSON into a list of records.
        if isinstance(data, list):
            df = pd.json_normalize(data)
        elif isinstance(data, dict):
            df = pd.json_normalize([data])
        else:
            df = pd.DataFrame({"value": [data]})
    elif ext == "pdf":
        from datainsight.readers.pdf_reader import read_pdf_tables
        df, pdf_meta = read_pdf_tables(io.BytesIO(raw))
        meta.update(pdf_meta)
    elif ext == "docx":
        from datainsight.readers.word_reader import read_docx_tables
        df, docx_meta = read_docx_tables(io.BytesIO(raw))
        meta.update(docx_meta)
    else:
        raise ValueError(f"Unsupported file type: {ext}")

    meta["row_count"] = int(len(df))
    meta["col_count"] = int(len(df.columns))
    meta["columns"] = [str(c) for c in df.columns]
    meta["dtypes"] = {str(c): str(t) for c, t in df.dtypes.items()}
    return df, meta


def save_dataframe(df: pd.DataFrame, stored_path: str) -> None:
    os.makedirs(os.path.dirname(stored_path), exist_ok=True)
    # Store versions as parquet when possible (fast, typed), else CSV.
    try:
        df.to_parquet(stored_path, index=False)
    except Exception:  # pragma: no cover - pyarrow missing fallback
        df.to_csv(stored_path, index=False)


def load_dataframe(stored_path: str) -> pd.DataFrame:
    if stored_path.endswith(".parquet"):
        return pd.read_parquet(stored_path)
    return pd.read_csv(stored_path)


def list_excel_sheets(stored_path: str) -> list:
    import pandas as pd
    xl = pd.ExcelFile(stored_path)
    return xl.sheet_names


def log_activity(user_id, action: str, details: str = None, ip: str = None) -> None:
    from flask import request as _request
    from datainsight import db
    from datainsight.models import ActivityLog
    try:
        entry = ActivityLog(
            user_id=user_id,
            action=action,
            details=details,
            ip=ip or (_request.remote_addr if _request else None),
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
