

from __future__ import annotations

import hashlib
import sys

from eightfold import normalize
from eightfold.adapters.base import FieldValue, SourceRecord
from eightfold.merge.matching import cluster_records
from eightfold.normalize import canonicalize_skill
from eightfold.schema import (
    CanonicalProfile,
    Education,
    Experience,
    Links,
    Location,
    Provenance,
    Skill,
)


def _noisy_or(a: float, b: float) -> float:
    return round(min(1 - (1 - a) * (1 - b), 0.99), 4)


def _collect(records: list[SourceRecord], field: str) -> list[FieldValue]:
    out: list[FieldValue] = []
    for rec in records:
        out.extend(rec.get(field))
    return out


def merge_cluster(
    records: list[SourceRecord], default_region: str = "US"
) -> CanonicalProfile:
    provenance: list[Provenance] = []
    field_confidences: list[float] = []

    def note(field: str, fv: FieldValue) -> None:
        provenance.append(Provenance(field=field, source=fv.source, method=fv.method))

    full_name, name_conf = _merge_scalar(_collect(records, "full_name"))
    headline, headline_conf = _merge_scalar(_collect(records, "headline"))

    emails = _merge_list(
        _collect(records, "emails"), lambda v: normalize.normalize_email(str(v))
    )
    phones = _merge_list(
        _collect(records, "phones"),
        lambda v: normalize.normalize_phone(str(v), default_region),
    )

    location, loc_conf = _merge_location(_collect(records, "location"))

    links = _merge_links(records)

    skills = _merge_skills(_collect(records, "skills"))

    experience = _merge_experience(_collect(records, "experience"))
    education = _merge_education(_collect(records, "education"))

    years = _derive_years(experience)

    profile = CanonicalProfile(
        candidate_id=_candidate_id(full_name, emails),
        full_name=full_name,
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        headline=headline,
        years_experience=years,
        skills=skills,
        experience=experience,
        education=education,
    )

    if full_name:
        note("full_name", _best(_collect(records, "full_name")))
        field_confidences.append(name_conf)
    if headline:
        note("headline", _best(_collect(records, "headline")))
        field_confidences.append(headline_conf)
    for fv in _collect(records, "emails"):
        if normalize.normalize_email(str(fv.value)) in emails:
            note("emails", fv)
    if emails:
        field_confidences.append(_max_conf(_collect(records, "emails")))
    for fv in _collect(records, "phones"):
        if normalize.normalize_phone(str(fv.value), default_region) in phones:
            note("phones", fv)
    if phones:
        field_confidences.append(_max_conf(_collect(records, "phones")))
    if any([location.city, location.region, location.country]):
        loc_fvs = _collect(records, "location")
        if loc_fvs:
            note("location", _best(loc_fvs))
            field_confidences.append(loc_conf)
    if skills:
        for fv in _collect(records, "skills"):
            note("skills", fv)
        field_confidences.append(sum(s.confidence for s in skills) / len(skills))
    if experience:
        for fv in _collect(records, "experience"):
            note("experience", fv)
        field_confidences.append(_max_conf(_collect(records, "experience")))
    if education:
        for fv in _collect(records, "education"):
            note("education", fv)
        field_confidences.append(_max_conf(_collect(records, "education")))

    
    seen_prov: set[tuple[str, str, str]] = set()
    deduped: list[Provenance] = []
    for p in provenance:
        key = (p.field, p.source, p.method)
        if key not in seen_prov:
            seen_prov.add(key)
            deduped.append(p)
    profile.provenance = deduped
    profile.overall_confidence = (
        round(sum(field_confidences) / len(field_confidences), 4)
        if field_confidences
        else 0.0
    )
    return profile



def _best(values: list[FieldValue]) -> FieldValue:
    return max(values, key=lambda fv: fv.confidence)


def _max_conf(values: list[FieldValue]) -> float:
    return max((fv.confidence for fv in values), default=0.0)


def _merge_scalar(values: list[FieldValue]) -> tuple[str | None, float]:
    """Pick the strongest scalar value; boost when sources agree on it."""
    if not values:
        return None, 0.0
    groups: dict[str, list[FieldValue]] = {}
    for fv in values:
        key = str(fv.value).strip().lower()
        groups.setdefault(key, []).append(fv)

    best_key = max(
        groups,
        key=lambda k: (
            1 - _disagreement(groups[k]),  
            len({fv.source for fv in groups[k]}),  
        ),
    )
    chosen = _best(groups[best_key])
    conf = chosen.confidence
    for other in groups[best_key]:
        if other.source != chosen.source:
            conf = _noisy_or(conf, other.confidence)
    return str(chosen.value), conf


def _disagreement(group: list[FieldValue]) -> float:
    conf = 0.0
    for fv in sorted(group, key=lambda f: -f.confidence):
        conf = _noisy_or(conf, fv.confidence) if conf else fv.confidence
    return 1 - conf


def _merge_list(values: list[FieldValue], norm) -> list[str]:
    seen: dict[str, None] = {}
    for fv in values:
        normed = norm(fv.value)
        if normed:
            seen.setdefault(normed, None)
    return list(seen.keys())


def _merge_location(values: list[FieldValue]) -> tuple[Location, float]:
    if not values:
        return Location(), 0.0
    def completeness(fv: FieldValue) -> int:
        d = fv.value if isinstance(fv.value, dict) else normalize.parse_location(str(fv.value))
        return sum(1 for k in ("city", "region", "country") if d.get(k))

    best = max(values, key=lambda fv: (fv.confidence, completeness(fv)))
    d = best.value if isinstance(best.value, dict) else normalize.parse_location(str(best.value))
    return (
        Location(
            city=d.get("city"),
            region=d.get("region"),
            country=normalize.normalize_country(d.get("country")) or d.get("country"),
        ),
        best.confidence,
    )


def _merge_links(records: list[SourceRecord]) -> Links:
    links = Links()
    others: list[str] = []
    for rec in records:
        for field, fvs in rec.fields.items():
            if not field.startswith("link:"):
                continue
            label = field.split(":", 1)[1]
            for fv in fvs:
                url = str(fv.value)
                if label == "linkedin" and not links.linkedin:
                    links.linkedin = url
                elif label == "github" and not links.github:
                    links.github = url
                elif label == "portfolio" and not links.portfolio:
                    links.portfolio = url
                elif url not in others:
                    others.append(url)
    links.other = others
    return links


def _merge_skills(values: list[FieldValue]) -> list[Skill]:
    """Union skills across sources; confidence grows with corroboration."""
    acc: dict[str, dict] = {}
    for fv in values:
        name = canonicalize_skill(str(fv.value))
        if not name:
            continue
        entry = acc.setdefault(name, {"conf": 0.0, "sources": set()})
        entry["conf"] = _noisy_or(entry["conf"], fv.confidence) if entry["conf"] else fv.confidence
        entry["sources"].add(fv.source)
    return [
        Skill(name=name, confidence=round(e["conf"], 4), sources=sorted(e["sources"]))
        for name, e in sorted(acc.items())
    ]


def _merge_experience(values: list[FieldValue]) -> list[Experience]:
    """Dedupe by (company, title); merge a current-role hint with full details."""
    merged: dict[tuple, dict] = {}
    for fv in values:
        d = fv.value
        if not isinstance(d, dict):
            continue
        key = (
            (d.get("company") or "").strip().lower(),
            (d.get("title") or "").strip().lower(),
        )
        existing = merged.get(key)
        if existing is None:
            merged[key] = dict(d)
        else:
            for k, v in d.items():
                if v and not existing.get(k):
                    existing[k] = v
    return [
        Experience(
            company=d.get("company"),
            title=d.get("title"),
            start=d.get("start"),
            end=d.get("end"),
        )
        for d in merged.values()
    ]


def _merge_education(values: list[FieldValue]) -> list[Education]:
    merged: dict[tuple, dict] = {}
    for fv in values:
        d = fv.value
        if not isinstance(d, dict):
            continue
        key = (
            (d.get("institution") or "").strip().lower(),
            (d.get("degree") or "").strip().lower(),
        )
        existing = merged.get(key)
        if existing is None:
            merged[key] = dict(d)
        else:
            for k, v in d.items():
                if v and not existing.get(k):
                    existing[k] = v
    return [
        Education(
            institution=d.get("institution"),
            degree=d.get("degree"),
            field=d.get("field"),
            end_year=d.get("end_year"),
        )
        for d in merged.values()
    ]


def _derive_years(experience: list[Experience]) -> float | None:
    total = 0.0
    found = False
    for exp in experience:
        span = normalize.years_between(exp.start, exp.end)
        if span is not None:
            total += span
            found = True
    return round(total, 1) if found else None


def _candidate_id(full_name: str | None, emails: list[str]) -> str:
    """Deterministic id from the strongest stable identifier available."""
    basis = emails[0] if emails else (full_name or "unknown")
    digest = hashlib.sha1(basis.strip().lower().encode("utf-8")).hexdigest()
    return f"cand_{digest[:12]}"


def build_profiles(
    records: list[SourceRecord], default_region: str = "US"
) -> list[CanonicalProfile]:
  
    profiles: list[CanonicalProfile] = []
    for cluster in cluster_records(records):
        try:
            profiles.append(merge_cluster(cluster, default_region=default_region))
        except Exception as exc:  
            sources = ", ".join(sorted({r.source for r in cluster}))
            print(f"[warn] skipping unmergeable cluster ({sources}): {exc}", file=sys.stderr)
    return profiles
