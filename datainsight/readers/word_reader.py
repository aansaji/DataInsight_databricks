"""Extract tables from Word (.docx) documents using python-docx."""

from __future__ import annotations

import io
from typing import Tuple

import docx
import pandas as pd


def read_docx_tables(file_stream: io.BytesIO) -> Tuple[pd.DataFrame, dict]:
    meta = {"reader": "python-docx", "tables_found": 0}
    document = docx.Document(file_stream)
    frames = []
    for table in document.tables:
        meta["tables_found"] += 1
        rows = []
        for row in table.rows:
            rows.append([cell.text for cell in row.cells])
        if not rows or len(rows) < 2:
            continue
        header = [str(h) if h else f"col_{i}" for i, h in enumerate(rows[0])]
        data_rows = rows[1:]
        data_rows = [list(r) + [None] * (len(header) - len(r)) for r in data_rows]
        frames.append(pd.DataFrame(data_rows, columns=header))
    if not frames:
        raise ValueError("No tables found in this Word document.")
    df = pd.concat(frames, ignore_index=True)
    return df, meta
