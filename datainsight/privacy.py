"""Privacy protection: find personal data, hide selected columns.

Detection uses regex patterns plus column-name rules. Only column names,
types, summary statistics and masked samples are ever exposed.
"""

from __future__ import annotations

import re
from typing import Dict, List

import pandas as pd

PATTERNS = {
    "email": re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"),
    "phone": re.compile(r"^(\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{4}$"),
    "id_number": re.compile(r"^\d{6,}[-]?\d{0,4}$"),
}

COLUMN_NAME_HINTS = {
    "email": ["email", "e-mail", "mail"],
    "phone": ["phone", "tel", "telephone", "mobile", "cell"],
    "id": ["id", "identifier", "ssn", "national_id", "passport", "license"],
}


def detect_personal_data(df: pd.DataFrame) -> Dict[str, list]:
    """Return {column: [detected_types]} for columns that look personal."""
    findings: Dict[str, list] = {}
    for col in df.columns:
        col_l = str(col).lower()
        series = df[col].dropna().astype(str)
        if series.empty:
            continue
        hits = set()

        # column-name hints
        for dtype, hints in COLUMN_NAME_HINTS.items():
            if any(h in col_l for h in hints):
                hits.add(dtype)

        # content regex on a sample
        sample = series.head(50)
        for dtype, pat in PATTERNS.items():
            if dtype in hits:
                continue
            matched = sample.str.match(pat).sum()
            if matched and matched / len(sample) >= 0.6:
                hits.add(dtype)

        if hits:
            findings[str(col)] = sorted(hits)
    return findings


def masked_sample(df: pd.DataFrame, column: str, n: int = 5) -> list:
    """Return a masked sample of a column (never raw personal values)."""
    series = df[column].dropna().astype(str).head(n)
    return [("***" if v and v != "nan" else "") for v in series]
