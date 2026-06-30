

from __future__ import annotations

import csv  
import sys
from pathlib import Path

from eightfold.adapters.base import SourceRecord

SOURCE = "recruiter_csv"


_CONF_CONTACT = 0.9
_CONF_NAME = 0.85
_CONF_EMPLOYMENT = 0.8


def _col(row: dict[str, str], *names: str) -> str | None:
    
    lowered = {k.strip().lower(): v for k, v in row.items() if k}
    for name in names:
        val = lowered.get(name)
        if val and val.strip():
            return val.strip()
    return None


def parse_csv(path: str | Path) -> list[SourceRecord]:
    path = Path(path)
    records: list[SourceRecord] = []
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            for i, row in enumerate(reader, start=2): 
                try:
                    rec = _parse_row(row)
                except Exception as exc:  
                    print(f"[warn] {path.name} row {i}: skipped ({exc})", file=sys.stderr)
                    continue
                if rec.fields:
                    records.append(rec)
    except FileNotFoundError:
        print(f"[warn] CSV not found, skipping: {path}", file=sys.stderr)
    except Exception as exc:  
        print(f"[warn] could not read CSV {path}: {exc}", file=sys.stderr)
    return records


def _parse_row(row: dict[str, str]) -> SourceRecord:
    rec = SourceRecord(source=SOURCE)
    rec.add("full_name", _col(row, "name", "full_name", "candidate"), "csv_direct", _CONF_NAME)
    rec.add("emails", _col(row, "email", "email_address"), "csv_direct", _CONF_CONTACT)
    rec.add("phones", _col(row, "phone", "phone_number", "mobile"), "csv_direct", _CONF_CONTACT)

    company = _col(row, "current_company", "company", "employer")
    title = _col(row, "title", "current_title", "role")
    if company or title:
        rec.add(
            "experience",
            {"company": company, "title": title, "current": True},
            "csv_direct",
            _CONF_EMPLOYMENT,
        )
    if title:
        rec.add("headline", title, "csv_direct", _CONF_EMPLOYMENT)
    return rec
