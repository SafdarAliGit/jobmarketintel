from __future__ import annotations

import re
import unicodedata

from jmi_shared import geo

_SUFFIXES = re.compile(
    r"[,.\s]+(inc|incorporated|llc|l\.l\.c|ltd|limited|plc|gmbh|ag|sa|s\.a|sarl|bv|b\.v|nv|oy|ab|as|srl|spa|"
    r"pvt|private|co|corp|corporation|company|pty|kk|se|lp|llp|group|holdings?)\.?$", re.I)


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", " ", s).strip()


def normalize_company(name: str) -> str:
    n = fold(name).lower()
    n = n.replace("&", " and ")
    prev = None
    while prev != n:
        prev = n
        n = _SUFFIXES.sub("", n).strip(" ,.-")
    n = re.sub(r"[^\w\s+#]", "", n)
    return re.sub(r"\s+", " ", n).strip()


EMPLOYMENT_MAP = [
    ("internship", re.compile(r"(?i)intern|trainee|apprentice|werkstudent|working student")),
    ("part_time", re.compile(r"(?i)part[\s_-]?time|teilzeit")),
    ("contract", re.compile(r"(?i)contract|freelance|contractor|consultant|fixed[\s-]term|c2c|1099")),
    ("temporary", re.compile(r"(?i)temporary|temp\b|seasonal")),
    ("full_time", re.compile(r"(?i)full[\s_-]?time|permanent|vollzeit|regular|\bfte\b")),
]


def normalize_employment(value: str) -> str:
    for code, rx in EMPLOYMENT_MAP:
        if rx.search(value or ""):
            return code
    return "unknown"


def normalize_remote(value: str) -> str:
    v = (value or "").lower()
    if "hybrid" in v:
        return "hybrid"
    if any(k in v for k in ("remote", "wfh", "work from home", "telecommute", "anywhere")) or v in ("true", "yes", "1"):
        return "remote"
    if any(k in v for k in ("onsite", "on-site", "on site", "office", "in person")) or v in ("false", "no", "0"):
        return "onsite"
    return "unknown"


def normalize_seniority(value: str) -> str:
    from ai_engine.extractors.title import seniority  # optional coupling to keep one vocabulary
    return seniority(value)


def location_key(city: str, region: str, country_code: str, remote_type: str) -> str:
    parts = [fold(city).lower(), fold(region).lower(), (country_code or "").upper(), remote_type or "unknown"]
    return "|".join(parts)[:400]


def resolve_location(record: dict) -> dict:
    """Combine city/region/country/location_raw/remote_type fields into a normalised location."""
    from ai_engine.extractors.location import parse_location, remote_type as rt
    city, region, country = record.get("city", ""), record.get("region", ""), record.get("country", "")
    raw = record.get("location_raw", "")
    parsed = parse_location(raw) if raw else {"city": "", "region": "", "country_code": "", "country": "",
                                               "remote_type": "unknown"}
    cc = geo.country_code(country) if country else None
    if not cc and country:
        cc = geo.find_country_in_text(country)
    cc = cc or parsed["country_code"] or None
    city = fold(city) or parsed["city"]
    region = fold(region) or parsed["region"]
    if "," in city and not region:  # e.g. "Austin, TX" in a city column
        sub = parse_location(city)
        city, region = sub["city"] or city, sub["region"] or region
        cc = cc or sub["country_code"] or None
    if not cc and city:
        cc = geo.CITY_HINTS.get(city.lower())
    remote = record.get("remote_type") or "unknown"
    if remote == "unknown":
        remote = parsed["remote_type"] if parsed["remote_type"] != "unknown" else rt(raw)
    return {"city": city[:120], "region": region[:100], "country_code": cc or "",
            "country": geo.country_name(cc) if cc else fold(country)[:100], "remote_type": remote}
