
from __future__ import annotations

import re

from dateutil import parser as date_parser

_PRESENT_RE = re.compile(r"\b(present|current|now|ongoing)\b", re.IGNORECASE)
_YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")


def normalize_month(raw: str | None) -> str | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text or _PRESENT_RE.search(text):
        return None
    try:
        dt = date_parser.parse(text, default=date_parser.parse("2000-01-01"))
    except (ValueError, OverflowError):
        m = _YEAR_RE.search(text)
        return f"{m.group(0)}-01" if m else None
    return f"{dt.year:04d}-{dt.month:02d}"


def extract_year(raw: str | None) -> int | None:
    if not raw:
        return None
    m = _YEAR_RE.search(raw)
    return int(m.group(0)) if m else None


def years_between(start: str | None, end: str | None) -> float | None:
    if not start:
        return None
    sy, sm = _split_ym(start)
    if sy is None:
        return None
    if end:
        ey, em = _split_ym(end)
    else:
        ey, em = None, None
    if ey is None:
        return None
    months = (ey - sy) * 12 + (em - sm)
    return round(max(months, 0) / 12.0, 1)


def _split_ym(ym: str) -> tuple[int | None, int]:
    m = re.match(r"(\d{4})-(\d{2})", ym)
    if not m:
        return None, 1
    return int(m.group(1)), int(m.group(2))
