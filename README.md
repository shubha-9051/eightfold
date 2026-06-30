## Video Link: https://drive.google.com/file/d/1ff4800YzM7AQIhNrYOezEraJYrQnPj0r/view
## Requirements

- Python ≥ 3.12, [uv](https://docs.astral.sh/uv/)

## Run steps & produced outputs

### 0. Install

```bash
uv sync
```

### 1. Default canonical schema (one candidate)

```bash
uv run python main.py \
  --csv samples/recruiter.csv \
  --resume samples/resumes/jane_doe.pdf \
  --candidate jane.doe@example.com \
  --format json
```

Produces the full canonical record (skills/provenance arrays abbreviated here with
`…`; run the command to see them in full):


### 2. Custom projection config (the runtime "twist")

```bash
uv run python main.py \
  --csv samples/recruiter.csv \
  --resume samples/resumes/jane_doe.pdf \
  --candidate jane.doe@example.com \
  --config recruiter_view --format json
```

Same engine, reshaped output (subset + rename + normalize + nested paths):


### 3. Pretty terminal view (default when interactive)

```bash
uv run python main.py --csv samples/recruiter.csv --resume samples/resumes/jane_doe.pdf --candidate jane.doe@example.com
```

```
╭─ Jane Doe  cand_a3caddb38202 ────────────────────────────────────────────────╮
│           emails  jane.doe@example.com                                       │
│           phones  +14155550182                                               │
│         location  San Francisco, CA, US                                      │
│            links  linkedin · github                                          │
│         headline  Senior Software Engineer                                   │
│ years_experience  3.5 yrs                                                    │
│       confidence  ████████░░  82%                                            │
│ Skills   AWS, Go, GraphQL, Kubernetes, PostgreSQL, Python, React             │
│ Experience                                                                   │
│   Acme Corp — Senior Software Engineer  (2018-06 → 2021-12)                  │
│   Globex Industries — Staff Software Engineer  (2022-01 → present)           │
│ Education                                                                     │
│   Stanford University — B.S. in Computer Science  (2016)                     │
╰──────────────────────────────────────────────────────────────────────────────╯
```

### 4. Whole folder, all candidates, streamed to a file

```bash
uv run python main.py --csv samples/recruiter.csv --resume samples/resumes/ \
  --config recruiter_view --format jsonl --workers 4 --out profiles.jsonl
```

`--resume samples/resumes/` ingests every `.pdf/.docx/.txt` in the folder; `jsonl`
writes one profile per line (stream-friendly for large batches).

### Flags

- `--csv` / `--resume` — a **file, directory, or glob** (repeatable).
- `--config NAME|PATH` — built-in config name (`--list-configs`) or a JSON path.
- `--format pretty|json|jsonl|auto` — default `auto` = pretty in a terminal, json when piped/`--out`.
- `--workers N` — parse N files in parallel · `--candidate <id|email|name>` — filter to one.
- `--default-region CC` (phone region, default `US`) · `--out PATH` · `--indent` · `--quiet`.

---


## Tests

```bash
uv run pytest
```

Expected:

```
27 passed
```

Coverage:
- **normalize** — phone→E.164, date→`YYYY-MM`, skill canonicalization, country/US-state.
- **merge** — conflict resolution (highest confidence), agreement boost, list dedupe,
  garbage-value dropping, skills-with-sources.
- **projection** — subset/rename, indexed & wildcard paths, `on_missing` null/omit/error,
  required-missing errors, type coercion.
- **gold profile (end-to-end)** — runs the pipeline over the sample inputs and asserts
  the edge cases: conflicting employer kept with provenance, garbage phone dropped,
  single-source candidate, and a real resume's skills stay clean (no section bleed).

## Regenerate sample resumes

The PDF/DOCX/TXT fixtures are generated:

```bash
uv run python samples/make_resumes.py
```
