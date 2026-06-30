

from __future__ import annotations


_COUNTRY_TO_ISO: dict[str, str] = {
    "united states": "US",
    "usa": "US",
    "us": "US",
    "u.s.a.": "US",
    "united states of america": "US",
    "united kingdom": "GB",
    "uk": "GB",
    "great britain": "GB",
    "england": "GB",
    "india": "IN",
    "canada": "CA",
    "germany": "DE",
    "france": "FR",
    "spain": "ES",
    "italy": "IT",
    "netherlands": "NL",
    "ireland": "IE",
    "australia": "AU",
    "singapore": "SG",
    "japan": "JP",
    "china": "CN",
    "brazil": "BR",
    "mexico": "MX",
}

_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID",
    "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS",
    "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK",
    "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV",
    "WI", "WY", "DC",
}


def normalize_country(raw: str | None) -> str | None:
    """Map a country name (or 2-letter code) to ISO-3166 alpha-2."""
    if not raw:
        return None
    key = raw.strip().lower()
    if key in _COUNTRY_TO_ISO:
        return _COUNTRY_TO_ISO[key]
    upper = raw.strip().upper()
    if len(upper) == 2 and upper.isalpha():
        return upper
    return None


def parse_location(raw: str | None) -> dict[str, str | None]:
   
    result: dict[str, str | None] = {"city": None, "region": None, "country": None}
    if not raw or not raw.strip():
        return result
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        return result
    if len(parts) == 1:
        
        country = normalize_country(parts[0])
        if country:
            result["country"] = country
        else:
            result["city"] = parts[0]
        return result

    result["city"] = parts[0]
    tail = parts[-1]
    
    if tail.upper() in _US_STATES:
        result["region"] = tail.upper()
        result["country"] = "US"
    elif (country := normalize_country(tail)) is not None:
        result["country"] = country
        if len(parts) >= 3:
            result["region"] = parts[1]
    else:
        result["region"] = tail
    return result
