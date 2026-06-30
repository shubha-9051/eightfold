

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import eightfold.schema as schema_pkg
from eightfold.pipeline import (
    _CSV_EXTS,
    _RESUME_EXTS,
    build_profiles,
    discover_inputs,
    gather_records,
)
from eightfold.project import ProjectionConfig, load_config, project

_CONFIG_DIR = Path(schema_pkg.__file__).parent / "configs"


def _builtin_configs() -> dict[str, Path]:
    if not _CONFIG_DIR.is_dir():
        return {}
    return {p.stem: p for p in sorted(_CONFIG_DIR.glob("*.json"))}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eightfold",
        description="Transform messy candidate sources into clean canonical profiles.",
    )
    parser.add_argument(
        "--csv",
        action="append",
        default=[],
        metavar="PATH",
        help="Recruiter CSV: a file, directory, or glob. Repeatable.",
    )
    parser.add_argument(
        "--resume",
        action="append",
        default=[],
        metavar="PATH",
        help="Resume (.pdf/.docx/.txt): a file, directory, or glob. Repeatable.",
    )
    parser.add_argument(
        "--config",
        metavar="NAME|PATH",
        help="Projection config: a built-in name (see --list-configs) or a JSON path. "
        "Omit for the full default schema.",
    )
    parser.add_argument(
        "--list-configs",
        action="store_true",
        help="List the built-in projection configs and exit.",
    )
    parser.add_argument(
        "--format",
        choices=("auto", "pretty", "json", "jsonl"),
        default="auto",
        help="Output format: 'pretty' (human-readable cards), 'json' (one array), "
        "'jsonl' (one object per line, streamed). 'auto' (default) = pretty in a "
        "terminal, json when piped or written to --out.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        metavar="N",
        help="Parse this many files in parallel (processes). Default: 1.",
    )
    parser.add_argument(
        "--default-region",
        default="US",
        metavar="CC",
        help="ISO region for phone numbers lacking a country code (default: US).",
    )
    parser.add_argument(
        "--candidate",
        metavar="ID|EMAIL|NAME",
        help="Only emit the candidate matching this id, email, or name substring.",
    )
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="Write output here instead of stdout.",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="JSON indent for --format json (default: 2). Ignored for jsonl.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress the run summary on stderr.",
    )
    return parser


def _resolve_config(value: str) -> ProjectionConfig:
    builtins = _builtin_configs()
    path = builtins.get(value, Path(value))
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return load_config(raw)


def _force_utf8() -> None:
    """Make stdout/stderr UTF-8 so box-drawing/Unicode never crashes on Windows."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - older/odd streams; best-effort
            pass


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = build_parser().parse_args(argv)

    if args.list_configs:
        builtins = _builtin_configs()
        if builtins:
            print("Built-in projection configs:")
            for name, path in builtins.items():
                print(f"  {name:16s} {path}")
        else:
            print("No built-in configs found.")
        return 0

    if not args.csv and not args.resume:
        print("[error] provide at least one --csv or --resume input", file=sys.stderr)
        return 2

    config: ProjectionConfig | None = None
    if args.config:
        try:
            config = _resolve_config(args.config)
        except FileNotFoundError:
            print(f"[error] config not found: {args.config}", file=sys.stderr)
            return 2
        except Exception as exc:  # noqa: BLE001
            print(f"[error] invalid config {args.config}: {exc}", file=sys.stderr)
            return 2

    started = time.perf_counter()
    csv_files = discover_inputs(args.csv, _CSV_EXTS)
    resume_files = discover_inputs(args.resume, _RESUME_EXTS)
    if not args.quiet:
        print(
            f"[info] {len(csv_files)} CSV + {len(resume_files)} resume file(s); "
            f"workers={args.workers}",
            file=sys.stderr,
        )

    records = gather_records(csv_files, resume_files, workers=args.workers)
    profiles = build_profiles(records, default_region=args.default_region)
    if args.candidate:
        needle = args.candidate.strip().lower()
        profiles = [p for p in profiles if _matches(p, needle)]

    fmt = args.format
    if fmt == "auto":
        fmt = "pretty" if (not args.out and sys.stdout.isatty()) else "json"

    out_fh = open(args.out, "w", encoding="utf-8") if args.out else sys.stdout
    emitted = skipped = 0
    try:
        batch = []
        for prof in profiles:
            try:
                batch.append(_project(prof, config))
                emitted += 1
            except Exception as exc: 
                skipped += 1
                print(f"[warn] skipping {prof.candidate_id}: {exc}", file=sys.stderr)

        if fmt == "pretty":
            from eightfold.render import render_profiles

            render_profiles(batch, file=None if out_fh is sys.stdout else out_fh)
        elif fmt == "jsonl":
            for obj in batch:
                out_fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
        else:  
            out_fh.write(json.dumps(batch, indent=args.indent, ensure_ascii=False))
            if out_fh is sys.stdout:
                out_fh.write("\n")
    finally:
        if out_fh is not sys.stdout:
            out_fh.close()

    if not args.quiet:
        elapsed = time.perf_counter() - started
        dest = args.out or "stdout"
        print(
            f"[info] {emitted} profile(s) emitted, {skipped} skipped, "
            f"from {len(profiles)} merged -> {dest} in {elapsed:.2f}s",
            file=sys.stderr,
        )
    return 0


def _project(prof, config):
    return project(prof, config)


def _matches(profile, needle: str) -> bool:
    if needle == profile.candidate_id.lower():
        return True
    if any(needle == e.lower() for e in profile.emails):
        return True
    return bool(profile.full_name and needle in profile.full_name.lower())


if __name__ == "__main__":
    raise SystemExit(main())
