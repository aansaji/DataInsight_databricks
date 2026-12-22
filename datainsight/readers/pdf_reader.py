"""Extract tables from text-based PDFs using pdfplumber.

Scanned/image PDFs are not supported (OCR was dropped from this project).
"""

from __future__ import annotations

import io
from typing import Tuple

import pdfplumber
import pandas as pd


def read_pdf_tables(file_stream: io.BytesIO) -> Tuple[pd.DataFrame, dict]:
    meta = {"reader": "pdfplumber", "pages": 0, "tables_found": 0}
    frames = []
    with pdfplumber.open(file_stream) as pdf:
        meta["pages"] = len(pdf.pages)
        for page in pdf.pages:
            tables = page.extract_tables()
            if not tables:
                continue
            meta["tables_found"] += len(tables)
            for table in tables:
                if not table or len(table) < 2:
                    continue
                header = [str(h) if h is not None else f"col_{i}" for i, h in enumerate(table[0])]
                rows = table[1:]
                # pad rows to header length
                rows = [list(r) + [None] * (len(header) - len(r)) for r in rows]
                frames.append(pd.DataFrame(rows, columns=header))
    if not frames:
        raise ValueError("No tables found in this PDF. Only text-based PDFs with real tables are supported.")
    df = pd.concat(frames, ignore_index=True)
    return df, meta
