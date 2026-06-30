
from pathlib import Path

import pytest

from eightfold.pipeline import run

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "samples" / "recruiter.csv"
RESUMES = ROOT / "samples" / "resumes"


@pytest.fixture(scope="module")
def profiles() -> dict[str, dict]:
    if not (RESUMES / "jane_doe.pdf").exists():
        pytest.skip("sample resumes not generated; run samples/make_resumes.py")
    resumes = [
        RESUMES / "jane_doe.pdf",
        RESUMES / "john_smith.docx",
        RESUMES / "maria_garcia.pdf",
        RESUMES / "alex_turner.txt",
        RESUMES / "aryan.pdf",  
    ]
    out = run(
        csv_paths=[str(CSV)],
        resume_paths=[str(p) for p in resumes if p.exists()],
    )
    return {p["full_name"]: p for p in out}


def test_all_candidates_present(profiles):
    expected = {"Jane Doe", "John Smith", "Maria Garcia", "Bob Lee", "Alex Turner"}
    assert expected <= set(profiles)


def test_real_resume_skills_are_clean(profiles):
    """Regression guard: real-resume section headers must not bleed into skills."""
    aryan = profiles.get("Aryan Kumar")
    if aryan is None:
        pytest.skip("aryan.pdf not present")
    names = {s["name"] for s in aryan["skills"]}
    assert {"Java", "Python", "React", "MongoDB", "Docker"} <= names
    junk = {"Achievements", "Extracurriculars", "Member", "Teamwork", "Trees"}
    assert not (junk & names)
    assert all(len(n.split()) <= 4 for n in names)


def test_jane_merged_across_sources(profiles):
    jane = profiles["Jane Doe"]
    assert jane["emails"] == ["jane.doe@example.com"]
    assert jane["phones"] == ["+14155550182"]  # E.164
    assert jane["location"] == {"city": "San Francisco", "region": "CA", "country": "US"}
    companies = {e["company"] for e in jane["experience"]}
    assert {"Acme Corp", "Globex Industries"} <= companies
    sources = {p["source"] for p in jane["provenance"]}
    assert "recruiter_csv" in sources
    assert any(s.startswith("resume:") for s in sources)


def test_bob_garbage_phone_dropped(profiles):
    bob = profiles["Bob Lee"]
    assert bob["phones"] is None  
    assert bob["emails"] is None  


def test_alex_resume_only(profiles):
    alex = profiles["Alex Turner"]
    assert alex["emails"] == ["alex.turner@example.com"]
    assert alex["location"]["country"] == "DE"
    skill_names = {s["name"] for s in alex["skills"]}
    assert {"JavaScript", "TypeScript", "React"} <= skill_names


def test_phones_are_e164(profiles):
    john = profiles["John Smith"]
    assert john["phones"] == ["+442079460958"]
