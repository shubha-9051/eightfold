import pytest

from eightfold.project import (
    MissingValueError,
    ProjectionConfig,
    load_config,
    project,
    resolve_path,
)
from eightfold.schema import CanonicalProfile, Links, Location, Skill


def _profile() -> CanonicalProfile:
    return CanonicalProfile(
        candidate_id="cand_x",
        full_name="Jane Doe",
        emails=["jane@example.com", "jane.alt@example.com"],
        phones=["+14155550182"],
        location=Location(city="San Francisco", region="CA", country="US"),
        links=Links(github="https://github.com/jane"),
        headline="Engineer",
        skills=[Skill(name="Python", confidence=0.8, sources=["resume"])],
        overall_confidence=0.81,
    )


def test_resolve_index_and_wildcard():
    p = _profile()
    assert resolve_path(p, "emails[0]") == "jane@example.com"
    assert resolve_path(p, "skills[].name") == ["Python"]
    assert resolve_path(p, "location.city") == "San Francisco"


def test_subset_and_rename():
    cfg = load_config(
        {
            "fields": [
                {"path": "name", "from": "full_name", "type": "string", "required": True},
                {"path": "primary_email", "from": "emails[0]", "type": "string"},
            ],
            "include_confidence": False,
            "include_provenance": False,
        }
    )
    out = project(_profile(), cfg)
    assert out == {"name": "Jane Doe", "primary_email": "jane@example.com"}


def test_on_missing_null_omit_error():
    base = {"path": "github", "from": "links.portfolio", "type": "string"}

    out_null = project(_profile(), load_config({"fields": [base], "on_missing": "null"}))
    assert out_null == {"github": None}

    out_omit = project(_profile(), load_config({"fields": [base], "on_missing": "omit"}))
    assert out_omit == {}

    with pytest.raises(MissingValueError):
        project(_profile(), load_config({"fields": [base], "on_missing": "error"}))


def test_required_missing_raises():
    cfg = load_config(
        {"fields": [{"path": "x", "from": "headline", "type": "string", "required": True}]}
    )
    p = _profile()
    p.headline = None
    with pytest.raises(MissingValueError):
        project(p, cfg)


def test_normalize_canonical_skills():
    p = _profile()
    p.skills = [Skill(name="js", confidence=0.8, sources=["r"])]
    cfg = load_config(
        {
            "fields": [
                {"path": "skills", "from": "skills[].name", "type": "string[]", "normalize": "canonical"}
            ]
        }
    )
    out = project(p, cfg)
    assert out["skills"] == ["JavaScript"]


def test_type_mismatch_raises():
    cfg = load_config({"fields": [{"path": "loc", "from": "location", "type": "string"}]})
    with pytest.raises(TypeError):
        project(_profile(), cfg)


def test_default_config_emits_full_schema():
    out = project(_profile(), ProjectionConfig.default())
    assert out["full_name"] == "Jane Doe"
    assert "provenance" in out
    assert "overall_confidence" in out
