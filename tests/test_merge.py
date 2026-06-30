from eightfold.merge import merge_cluster
from eightfold.adapters.base import SourceRecord


def _rec(source: str, **fields) -> SourceRecord:
    rec = SourceRecord(source=source)
    for name, (value, conf) in fields.items():
        rec.add(name, value, "test", conf)
    return rec


def test_scalar_picks_highest_confidence():
    a = _rec("csv", full_name=("Jane Doe", 0.9))
    b = _rec("resume", full_name=("J. Doe", 0.6))
    profile = merge_cluster([a, b])
    assert profile.full_name == "Jane Doe"


def test_agreement_boosts_confidence():
    a = _rec("csv", full_name=("Jane Doe", 0.8))
    b = _rec("resume", full_name=("jane doe", 0.7))  
    profile = merge_cluster([a, b])
    assert profile.overall_confidence > 0.8


def test_emails_union_and_dedupe():
    a = _rec("csv", emails=("Jane@Example.com", 0.9))
    b = _rec("resume", emails=("jane@example.com", 0.8))
    c = _rec("resume", emails=("jane.alt@example.com", 0.8))
    profile = merge_cluster([a, b, c])
    assert profile.emails == ["jane@example.com", "jane.alt@example.com"]


def test_garbage_phone_dropped_not_emitted():
    rec = _rec("csv", phones=("555", 0.9))
    profile = merge_cluster([rec])
    assert profile.phones == []
    assert all(p.field != "phones" for p in profile.provenance)


def test_skills_union_with_sources():
    a = _rec("resume", skills=("Python", 0.8))
    b = _rec("resume2", skills=("python", 0.7))
    profile = merge_cluster([a, b])
    py = next(s for s in profile.skills if s.name == "Python")
    assert set(py.sources) == {"resume", "resume2"}
    assert py.confidence > 0.8 


def test_empty_cluster_is_honestly_empty():
    profile = merge_cluster([_rec("csv", full_name=("Nobody", 0.5))])
    assert profile.emails == []
    assert profile.phones == []
    assert profile.overall_confidence > 0
