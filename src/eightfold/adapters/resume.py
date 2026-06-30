

from __future__ import annotations

import re
import sys
from pathlib import Path

from eightfold import normalize
from eightfold.adapters.base import SourceRecord
from eightfold.normalize import canonicalize_skills


_CONF_NAME = 0.7
_CONF_CONTACT = 0.8  # regex-extracted email/phone are reliable when found
_CONF_HEADLINE = 0.75
_CONF_SECTION = 0.8
_CONF_SKILL = 0.8
_CONF_LINK = 0.85


_SECTION_HEADERS = {
    "summary": ("summary", "objective", "profile", "about", "about me"),
    "experience": (
        "experience",
        "work experience",
        "employment",
        "professional experience",
        "work history",
    ),
    "education": ("education", "academic background", "academics", "qualifications"),
    "skills": (
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "skills & tools",
    ),
    "projects": ("projects", "personal projects", "academic projects"),
}

_BOUNDARY_HEADERS = (
    "achievements",
    "accomplishments",
    "awards",
    "honors",
    "certifications",
    "certificates",
    "licenses",
    "publications",
    "extracurriculars",
    "extracurricular activities",
    "activities",
    "volunteering",
    "interests",
    "hobbies",
    "references",
    "languages known",
    "contact",
    "links",
    "positions of responsibility",
    "position of responsibility",
    "leadership",
    "summary of achievements",
)

_URL_RE = re.compile(r"(https?://[^\s,;]+|(?:www\.)?(?:linkedin\.com|github\.com)/[^\s,;]+)", re.I)

_DATE_RANGE_RE = re.compile(
    r"(?P<start>[A-Za-z]{0,9}\.?\s*\d{4})\s*[-–to]+\s*(?P<end>present|current|[A-Za-z]{0,9}\.?\s*\d{4})",
    re.IGNORECASE,
)




def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(path)
    if suffix in (".docx",):
        return _extract_docx(path)
    if suffix in (".txt",):
        return path.read_text(encoding="utf-8", errors="ignore")
    raise ValueError(f"unsupported resume type: {suffix}")


def _extract_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_hyperlinks(path: Path) -> list[str]:
    """Pull clickable URLs from a PDF's link annotations.

    Resumes show links as anchor text ("github", "linkedin") while the real URL
    lives in a link annotation that text extraction drops. We recover them here.
    """
    if path.suffix.lower() != ".pdf":
        return []
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        urls: list[str] = []
        seen: set[str] = set()
        for page in reader.pages:
            for annot in page.get("/Annots", []) or []:
                obj = annot.get_object()
                action = obj.get("/A")
                uri = action.get("/URI") if action else None
                if uri and uri not in seen:
                    seen.add(uri)
                    urls.append(str(uri))
        return urls
    except Exception: 
        return []


def _extract_docx(path: Path) -> str:
    import docx

    document = docx.Document(str(path))
    return "\n".join(p.text for p in document.paragraphs)




def parse_resume(path: str | Path) -> list[SourceRecord]:
    path = Path(path)
    source = f"resume:{path.name}"
    try:
        text = extract_text(path)
    except FileNotFoundError:
        print(f"[warn] resume not found, skipping: {path}", file=sys.stderr)
        return []
    except Exception as exc: 
        print(f"[warn] could not read resume {path}: {exc}", file=sys.stderr)
        return []

    if not text.strip():
        print(f"[warn] resume {path.name} produced no text, skipping", file=sys.stderr)
        return []

    rec = SourceRecord(source=source)
    lines = [ln.rstrip() for ln in text.splitlines()]
    nonblank = [ln for ln in lines if ln.strip()]

    
    for email in normalize.find_emails(text):
        rec.add("emails", email, "resume_regex", _CONF_CONTACT)
    for phone in _find_phones(text):
        rec.add("phones", phone, "resume_regex", _CONF_CONTACT)
    
    link_text = text + "\n" + "\n".join(extract_hyperlinks(path))
    for label, url in _find_links(link_text):
        rec.add(f"link:{label}", url, "resume_regex", _CONF_LINK)

  
    name = _guess_name(nonblank)
    if name:
        rec.add("full_name", name, "resume_header", _CONF_NAME)

   
    header_zone = nonblank[: first_section_index(nonblank)]
    loc = _guess_location(header_zone[:6])
    if loc:
        rec.add("location", loc, "resume_header", 0.6)

    sections = _split_sections(lines)

    if sections.get("summary"):
        summary = " ".join(sections["summary"]).strip()
        if summary:
            rec.add("headline", _first_sentence(summary), "resume_parse", _CONF_HEADLINE)

    for exp in _parse_experience(sections.get("experience", [])):
        rec.add("experience", exp, "resume_parse", _CONF_SECTION)

    
    proj_exp, proj_skills = _parse_projects(sections.get("projects", []))
    for exp in proj_exp:
        rec.add("experience", exp, "resume_project", _CONF_HEADLINE)
    for skill in proj_skills:
        rec.add("skills", skill, "resume_project", 0.7)

    for edu in _parse_education(sections.get("education", [])):
        rec.add("education", edu, "resume_parse", _CONF_SECTION)

    for skill in _parse_skills(sections.get("skills", [])):
        rec.add("skills", skill, "resume_parse", _CONF_SKILL)

    return [rec] if rec.fields else []


def _find_phones(text: str) -> list[str]:
    import phonenumbers

    seen: dict[str, None] = {}
    for match in phonenumbers.PhoneNumberMatcher(text, "US"):
        e164 = phonenumbers.format_number(
            match.number, phonenumbers.PhoneNumberFormat.E164
        )
        seen.setdefault(e164, None)
    return list(seen.keys())


def _find_links(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for raw in _URL_RE.findall(text):
        url = raw if raw.startswith("http") else f"https://{raw}"
        if url in seen:
            continue
        seen.add(url)
        low = url.lower()
        if "linkedin.com" in low:
            out.append(("linkedin", url))
        elif "github.com" in low:
            out.append(("github", url))
        else:
            out.append(("portfolio", url))
    return out


def _guess_name(nonblank: list[str]) -> str | None:
    for line in nonblank[:4]:
        stripped = line.strip()
        if "@" in stripped or _URL_RE.search(stripped) or any(c.isdigit() for c in stripped):
            continue
        words = stripped.split()
        if 1 < len(words) <= 4 and all(w[0].isalpha() for w in words if w):
            
            return stripped
    return None


def _guess_location(top_lines: list[str]) -> dict | None:
    for line in top_lines:
        if "@" in line or _URL_RE.search(line) or _DATE_RANGE_RE.search(line):
            continue
        if "," in line and len(line) < 60:
            parsed = normalize.parse_location(line.strip())
            
            if parsed.get("country"):
                return parsed
    return None


def _build_header_lookup() -> dict[str, str]:
    lookup: dict[str, str] = {}
    for canonical, aliases in _SECTION_HEADERS.items():
        for alias in aliases:
            lookup[alias] = canonical
    for alias in _BOUNDARY_HEADERS:
        
        lookup[alias] = "_boundary"
    return lookup


_HEADER_LOOKUP = _build_header_lookup()


def _split_sections(lines: list[str]) -> dict[str, list[str]]:
    """Bucket lines under the section header they fall beneath."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines:
        key = _match_header(line)
        if key:
            current = None if key == "_boundary" else key
            if current:
                sections.setdefault(current, [])
            continue
        if current and line.strip():
            sections[current].append(line.strip())
    return sections


def first_section_index(lines: list[str]) -> int:
    """Index of the first recognized section header (len(lines) if none)."""
    for i, line in enumerate(lines):
        if _match_header(line):
            return i
    return len(lines)


def _match_header(line: str) -> str | None:
   
  
    stripped = line.strip().rstrip(":").strip().lower()
    if not stripped or len(stripped) > 40 or len(stripped.split()) > 6:
        return None
    if stripped[0] in "•-–*·" or stripped[0].isdigit():
        return None 
    if stripped.endswith((".", ",")):
        return None

    nospace = stripped.replace(" ", "")
    for alias, section in _HEADER_LOOKUP.items():
        alias_nospace = alias.replace(" ", "")
        if (
            stripped == alias
            or nospace == alias_nospace  
            or stripped.startswith(alias + " ")  
        ):
            return section
    return None


def _first_sentence(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return parts[0][:300] if parts else text[:300]


def _parse_experience(lines: list[str]) -> list[dict]:
    """Parse experience blocks: a header line with a date range starts a block."""
    blocks: list[dict] = []
    current: dict | None = None
    for line in lines:
        m = _DATE_RANGE_RE.search(line)
        if m:
            if current:
                blocks.append(current)
            header = line[: m.start()].strip(" –-|,(")
            company, title = _split_company_title(header)
            current = {
                "title": title,
                "company": company,
                "start": normalize.normalize_month(m.group("start")),
                "end": normalize.normalize_month(m.group("end")),
                "summary": None,
            }
        elif current is not None:
           
            extra = _strip_bullet(line)
            if extra:
                current["summary"] = (
                    f"{current['summary']} {extra}".strip() if current["summary"] else extra
                )
    if current:
        blocks.append(current)
    for b in blocks:
        b["summary"] = _cap_summary(b.get("summary"))
    return blocks


_MAX_SUMMARY = 600


def _cap_summary(text: str | None) -> str | None:
    """Collapse whitespace and bound length so a summary stays a tidy field."""
    if not text:
        return None
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= _MAX_SUMMARY:
        return text
    return text[:_MAX_SUMMARY].rsplit(" ", 1)[0] + "…"


def _parse_projects(lines: list[str]) -> tuple[list[dict], list[str]]:
   
    projects: list[dict] = []
    skills: list[str] = []
    current: dict | None = None
    for line in lines:
        if "|" in line:
            if current:
                projects.append(current)
            name, _, tech = line.partition("|")
            
            tech = re.sub(r"(github|gitlab|link|demo|live|code)\s*$", "", tech, flags=re.IGNORECASE)
            techs = [_clean_skill_token(t) for t in re.split(r"[,;]", tech)]
            techs = [t for t in techs if t]
            skills.extend(techs)
            current = {
                "company": None,
                "title": _strip_bullet(name.strip(" |")),
                "start": None,
                "end": None,
                "summary": None,
                "tech": techs,
            }
        elif current is not None:
            extra = _strip_bullet(line)
            if extra:
                current["summary"] = (
                    f"{current['summary']} {extra}".strip() if current["summary"] else extra
                )
    if current:
        projects.append(current)

    
    for p in projects:
        techs = p.pop("tech", [])
        if techs:
            prefix = "Project: " + ", ".join(techs) + "."
            p["summary"] = f"{prefix} {p['summary']}".strip() if p.get("summary") else prefix
        p["summary"] = _cap_summary(p.get("summary"))
    return projects, canonicalize_skills(skills)


def _strip_bullet(line: str) -> str:
    """Drop leading bullet glyphs (incl. PDF replacement chars) and tidy text."""
    cleaned = re.sub(r"^[^0-9A-Za-z]+", "", line)  # leading non-alphanumerics
    return cleaned.replace("�", "").strip()


def _split_company_title(header: str) -> tuple[str | None, str | None]:
    header = header.strip()
    if not header:
        return None, None
    header = _strip_bullet(header)
   
    for sep in ("–", "—", " - "):
        if sep in header:
            title, company = header.split(sep, 1)
            return company.strip() or None, title.strip() or None
    if re.search(r"\bat\b", header, re.IGNORECASE):
        title, company = re.split(r"\bat\b", header, maxsplit=1, flags=re.IGNORECASE)
        return company.strip() or None, title.strip() or None
    if "," in header:
        title, company = header.split(",", 1)
        return company.strip() or None, title.strip() or None
    return None, header or None


_DEGREE_RE = re.compile(
    r"\b("
    r"b\.?s\.?|b\.?a\.?|b\.?e\.?|b\.?tech|b\.?sc|b\.?c\.?a|"
    r"m\.?s\.?|m\.?a\.?|m\.?e\.?|m\.?tech|m\.?sc|m\.?c\.?a|mba|"
    r"bachelor|master|ph\.?d\.?|doctorate|diploma|"
    r"secondary education|higher secondary"
    r")\b",
    re.IGNORECASE,
)
_INSTITUTION_RE = re.compile(
    r"\b(university|college|institute|institution|school|academy|"
    r"vidyalaya|mandir|polytechnic)\b",
    re.IGNORECASE,
)


def _parse_education(lines: list[str]) -> list[dict]:
    """Pair an institution line with its following degree/detail line.

    Real resumes split one education entry across two lines: the institution on
    one, the degree + grade + dates on the next. We pair them; a standalone
    degree line (no preceding institution) still yields an entry.
    """
    blocks: list[dict] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""

        if _INSTITUTION_RE.search(line) and not _DEGREE_RE.search(line):
            institution = _institution_name(line)
            detail = nxt if _is_detail_line(nxt) else ""
            degree, field = _degree_and_field(detail or line)
            blocks.append(
                {
                    "institution": institution,
                    "degree": degree,
                    "field": field,
                    "end_year": _last_year(line) or _last_year(detail),
                }
            )
            i += 2 if detail else 1
            continue

        if _DEGREE_RE.search(line):
            degree, field = _degree_and_field(line)
            blocks.append(
                {
                
                    "institution": _institution_from_same_line(line),
                    "degree": degree,
                    "field": field,
                    "end_year": _last_year(line),
                }
            )
        i += 1
    return blocks


def _institution_from_same_line(line: str) -> str | None:
    """If a degree line also names the institution, pull it out of its comma part."""
    for part in line.split(","):
        if _INSTITUTION_RE.search(part):
            return _institution_name(part)
    return None


def _is_detail_line(line: str) -> bool:
    low = line.lower()
    return bool(
        _DEGREE_RE.search(line)
        or normalize.extract_year(line)
        or "grade" in low
        or "cgpa" in low
        or "gpa" in low
    )


def _institution_name(line: str) -> str:
  
    name = _strip_bullet(line).split(",")[0]
    name = re.split(r"\b(?:19|20)\d{2}\b", name)[0]
    return name.strip(" -–·").strip()


def _degree_and_field(line: str) -> tuple[str | None, str | None]:
    degree = re.split(r"\bCGPA\b|\bGPA\b|\bPercentage\b|\(", line, flags=re.IGNORECASE)[0]
    degree = _strip_bullet(degree).split(",")[0].strip(" -–:").strip() or None
    field = None
    fm = re.search(r"\bin\s+([A-Za-z &]+)", line, re.IGNORECASE)
    if fm:
        field = fm.group(1).strip()
    return degree, field


def _last_year(text: str) -> int | None:
    years = [int(m.group(0)) for m in re.finditer(r"\b(?:19|20)\d{2}\b", text or "")]
    return max(years) if years else None


def _parse_skills(lines: list[str]) -> list[str]:
    raw: list[str] = []
    for line in lines:
        if ":" in line:
            line = line.split(":", 1)[1]
        for token in re.split(r"[,;|•/]", line):
            token = _clean_skill_token(token)
            if token:
                raw.append(token)
    return canonicalize_skills(raw)


def _clean_skill_token(token: str) -> str | None:
    token = token.strip("•-* \t.")
    token = re.sub(r"\s*\([^)]*\)\s*$", "", token).strip()
    if not token or not any(c.isalpha() for c in token):
        return None
    if len(token) > 30 or len(token.split()) > 4:
        return None
    return token
