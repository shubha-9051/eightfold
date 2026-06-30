from eightfold import normalize
from eightfold.normalize import canonicalize_skill, canonicalize_skills


def test_phone_e164_us():
    assert normalize.normalize_phone("(415) 555-0182", "US") == "+14155550182"


def test_phone_garbage_returns_none():
    assert normalize.normalize_phone("not-a-phone") is None
    assert normalize.normalize_phone("555") is None
    assert normalize.normalize_phone("") is None


def test_month_normalization():
    assert normalize.normalize_month("Jan 2021") == "2021-01"
    assert normalize.normalize_month("2019") == "2019-01"
    assert normalize.normalize_month("Present") is None
    assert normalize.normalize_month("") is None


def test_skill_canonicalization():
    assert canonicalize_skill("js") == "JavaScript"
    assert canonicalize_skill("PYTHON") == "Python"
    assert canonicalize_skill("golang") == "Go"
    assert canonicalize_skill("  ") is None


def test_skills_dedupe_and_order():
    assert canonicalize_skills(["JS", "javascript", "Python"]) == ["JavaScript", "Python"]


def test_country_iso():
    assert normalize.normalize_country("United States") == "US"
    assert normalize.normalize_country("uk") == "GB"
    assert normalize.normalize_country("Germany") == "DE"
    assert normalize.normalize_country("Atlantis") is None


def test_parse_location_us_state_not_canada():
    loc = normalize.parse_location("San Francisco, CA")
    assert loc == {"city": "San Francisco", "region": "CA", "country": "US"}


def test_parse_location_city_country():
    loc = normalize.parse_location("London, United Kingdom")
    assert loc["city"] == "London"
    assert loc["country"] == "GB"
