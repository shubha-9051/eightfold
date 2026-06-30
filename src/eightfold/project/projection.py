

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

from eightfold import normalize
from eightfold.normalize import canonicalize_skill
from eightfold.schema import CanonicalProfile
from eightfold.validate import MissingValueError, coerce_value, validate_output


class FieldSpec(BaseModel):
    path: str  
    from_: str | None = Field(default=None, alias="from")  
    type: str | None = None  
    required: bool = False
    normalize: str | None = None  
    model_config = {"populate_by_name": True}

    @property
    def source_path(self) -> str:
        return self.from_ or self.path


class ProjectionConfig(BaseModel):
    fields: list[FieldSpec]
    include_confidence: bool = False
    include_provenance: bool = False
    on_missing: Literal["null", "omit", "error"] = "null"

    @classmethod
    def default(cls) -> "ProjectionConfig":
        """The full canonical schema, provenance + confidence on."""
        paths = [
            "candidate_id",
            "full_name",
            "emails",
            "phones",
            "location",
            "links",
            "headline",
            "years_experience",
            "skills",
            "experience",
            "education",
        ]
        return cls(
            fields=[FieldSpec(path=p) for p in paths],
            include_confidence=True,
            include_provenance=True,
            on_missing="null",
        )


_MISSING = object()



_INDEX_RE = re.compile(r"^(?P<name>\w+)\[(?P<idx>\d+)\]$")
_WILDCARD_RE = re.compile(r"^(?P<name>\w+)\[\]$")


def resolve_path(profile: CanonicalProfile, path: str) -> Any:
    
    return _resolve(profile.model_dump(), path.split("."))


def _resolve(current: Any, segments: list[str]) -> Any:
    if not segments:
        return current
    segment, rest = segments[0], segments[1:]

    wildcard = _WILDCARD_RE.match(segment)
    if wildcard:
        container = _get(current, wildcard.group("name"))
        if not isinstance(container, list):
            return _MISSING
        out = []
        for item in container:
            resolved = _resolve(item, rest)
            if resolved is not _MISSING and resolved is not None:
                out.append(resolved)
        return out

    index = _INDEX_RE.match(segment)
    if index:
        container = _get(current, index.group("name"))
        idx = int(index.group("idx"))
        if not isinstance(container, list) or idx >= len(container):
            return _MISSING
        return _resolve(container[idx], rest)

    nxt = _get(current, segment)
    if nxt is _MISSING:
        return _MISSING
    if nxt is None:
        return _MISSING if rest else None
    return _resolve(nxt, rest)


def _get(obj: Any, key: str) -> Any:
    if key == "":
        return obj
    if isinstance(obj, dict):
        return obj.get(key, _MISSING)
    return _MISSING



def _apply_normalize(value: Any, kind: str) -> Any:
    if value is None:
        return None
    if kind == "E164":
        if isinstance(value, list):
            return [normalize.normalize_phone(str(v)) for v in value]
        return normalize.normalize_phone(str(value))
    if kind == "canonical":
        if isinstance(value, list):
            return [canonicalize_skill(str(v)) for v in value]
        return canonicalize_skill(str(value))
    return value



def _set_nested(target: dict, dotted: str, value: Any) -> None:
    keys = dotted.split(".")
    cur = target
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value


def project(profile: CanonicalProfile, config: ProjectionConfig | None = None) -> dict:
    config = config or ProjectionConfig.default()
    out: dict[str, Any] = {}

    for spec in config.fields:
        raw = resolve_path(profile, spec.source_path)
        missing = raw is _MISSING or raw is None or (isinstance(raw, list) and not raw)

        if missing:
            if spec.required:
                raise MissingValueError(
                    f"required field '{spec.path}' missing (from '{spec.source_path}')"
                )
            if config.on_missing == "omit":
                continue
            if config.on_missing == "error":
                raise MissingValueError(
                    f"field '{spec.path}' missing (from '{spec.source_path}')"
                )
            _set_nested(out, spec.path, None) 
            continue

        value = raw
        if spec.normalize:
            value = _apply_normalize(value, spec.normalize)
            if isinstance(value, list):
                value = [v for v in value if v is not None]
        value = coerce_value(value, spec.type, spec.path)
        _set_nested(out, spec.path, value)

    if config.include_provenance:
        out["provenance"] = [p.model_dump() for p in profile.provenance]
    if config.include_confidence:
        out["overall_confidence"] = profile.overall_confidence

    validate_output(out, config.fields)
    return out


def load_config(raw: dict) -> ProjectionConfig:
    return ProjectionConfig.model_validate(raw)
