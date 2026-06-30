
from __future__ import annotations

import re

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def normalize_email(raw: str) -> str | None:
    if not raw:
        return None
    candidate = raw.strip().lower()
    return candidate if _EMAIL_RE.fullmatch(candidate) else None


def find_emails(text: str) -> list[str]:
    seen: dict[str, None] = {}
    for m in _EMAIL_RE.findall(text or ""):
        seen.setdefault(m.lower(), None)
    return list(seen.keys())
