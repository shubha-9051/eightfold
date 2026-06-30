

from __future__ import annotations

import re

from eightfold.adapters.base import SourceRecord
from eightfold.normalize import normalize_email


def _norm_name(name: str | None) -> str | None:
    if not name:
        return None
    cleaned = re.sub(r"[^a-z ]", "", name.lower()).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or None


def _record_emails(rec: SourceRecord) -> set[str]:
    out: set[str] = set()
    for fv in rec.get("emails"):
        norm = normalize_email(str(fv.value))
        if norm:
            out.add(norm)
    return out


def cluster_records(records: list[SourceRecord]) -> list[list[SourceRecord]]:
    """Return clusters of records that refer to the same candidate."""
    n = len(records)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_email: dict[str, int] = {}
    by_name: dict[str, int] = {}

    for i, rec in enumerate(records):
        linked = False
        for email in _record_emails(rec):
            if email in by_email:
                union(by_email[email], i)
                linked = True
            else:
                by_email[email] = i

        name_fvs = rec.get("full_name")
        name = _norm_name(str(name_fvs[0].value)) if name_fvs else None
        if name:
            
            if name in by_name and not linked:
                union(by_name[name], i)
            by_name.setdefault(name, i)

    clusters: dict[int, list[SourceRecord]] = {}
    for i, rec in enumerate(records):
        clusters.setdefault(find(i), []).append(rec)
    return list(clusters.values())
