

from __future__ import annotations

import sys
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from eightfold.adapters.base import SourceRecord
from eightfold.adapters.csv import parse_csv
from eightfold.adapters.resume import parse_resume
from eightfold.merge import build_profiles
from eightfold.project import ProjectionConfig, project
from eightfold.schema import CanonicalProfile

_RESUME_EXTS = {".pdf", ".docx", ".txt"}
_CSV_EXTS = {".csv"}



def discover_inputs(patterns: list[str], exts: set[str]) -> list[str]:
    
    out: list[str] = []
    seen: set[str] = set()

    def add(p: Path) -> None:
        key = str(p)
        if key not in seen:
            seen.add(key)
            out.append(key)

    for raw in patterns or []:
        path = Path(raw)
        if path.is_dir():
            for f in sorted(path.rglob("*")):
                if f.is_file() and f.suffix.lower() in exts:
                    add(f)
        elif any(ch in raw for ch in "*?["):
            for f in sorted(Path().glob(raw)):
                if f.is_file():
                    add(f)
        else:
            add(path)
    return out



def _parse_one(kind_and_path: tuple[str, str]) -> list[SourceRecord]:
    kind, path = kind_and_path
    return parse_csv(path) if kind == "csv" else parse_resume(path)


def gather_records(
    csv_paths: list[str] | None = None,
    resume_paths: list[str] | None = None,
    workers: int = 1,
) -> list[SourceRecord]:
    
    tasks: list[tuple[str, str]] = [("csv", p) for p in (csv_paths or [])]
    tasks += [("resume", p) for p in (resume_paths or [])]

    records: list[SourceRecord] = []
    if workers and workers > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for chunk in pool.map(_parse_one, tasks):
                records.extend(chunk)
    else:
        for task in tasks:
            records.extend(_parse_one(task))
    return records



def iter_profiles(
    csv_paths: list[str] | None = None,
    resume_paths: list[str] | None = None,
    config: ProjectionConfig | None = None,
    default_region: str = "US",
    candidate: str | None = None,
    workers: int = 1,
) -> Iterator[dict]:
    records = gather_records(csv_paths, resume_paths, workers=workers)
    profiles = build_profiles(records, default_region=default_region)
    if candidate:
        profiles = [p for p in profiles if _matches(p, candidate)]

    for prof in profiles:
        try:
            yield project(prof, config)
        except Exception as exc: 
            print(f"[warn] skipping profile {prof.candidate_id}: {exc}", file=sys.stderr)


def run(
    csv_paths: list[str] | None = None,
    resume_paths: list[str] | None = None,
    config: ProjectionConfig | None = None,
    default_region: str = "US",
    candidate: str | None = None,
    workers: int = 1,
) -> list[dict]:
    return list(
        iter_profiles(
            csv_paths=csv_paths,
            resume_paths=resume_paths,
            config=config,
            default_region=default_region,
            candidate=candidate,
            workers=workers,
        )
    )


def _matches(profile: CanonicalProfile, needle: str) -> bool:
    needle = needle.strip().lower()
    if needle == profile.candidate_id.lower():
        return True
    if any(needle == e.lower() for e in profile.emails):
        return True
    return bool(profile.full_name and needle in profile.full_name.lower())
