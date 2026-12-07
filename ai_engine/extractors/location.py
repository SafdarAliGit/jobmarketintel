from __future__ import annotations

import re

from jmi_shared import geo

REMOTE_RE = re.compile(r"(?i)\b(fully remote|100% remote|remote[- ]first|remote(?: work| role| position| job)?|"
                       r"work from home|wfh|telecommute|anywhere)\b")
HYBRID_RE = re.compile(r"(?i)\bhybrid\b|\b\d\s*days? (?:in|at) (?:the )?office\b|partially remote")
ONSITE_RE = re.compile(r"(?i)\b(on[- ]?site|in[- ]office|office[- ]based|in person)\b")


def remote_type(*texts: str) -> str:
    joined = " ".join(t for t in texts if t)
    if HYBRID_RE.search(joined):
        return "hybrid"
    if REMOTE_RE.search(joined):
        return "remote"
    if ONSITE_RE.search(joined):
        return "onsite"
    return "unknown"


def parse_location(raw: str | None) -> dict:
    """Parse a free-text location such as 'Berlin, Germany', 'Austin, TX', 'Remote - UK'."""
    out = {"city": "", "region": "", "country_code": "", "country": "", "remote_type": "unknown"}
    if not raw:
        return out
    text = raw.strip()
    out["remote_type"] = remote_type(text)
    cleaned = REMOTE_RE.sub(" ", HYBRID_RE.sub(" ", ONSITE_RE.sub(" ", text)))
    parts = [p.strip(" -–()/|") for p in re.split(r"[,;/|]|\s[-–]\s|\(|\)", cleaned)]
    parts = [p for p in parts if p and p.lower() not in ("or", "and", "in", "based")]
    cc = None
    remaining = []
    for p in reversed(parts):
        if cc is None:
            c = geo.country_code(p)
            if c and not (len(p) == 2 and p.upper() in geo.US_STATES and len(parts) > 1 and p.upper() != "CA" and c != "US"):
                cc = c
                continue
            if len(p) == 2 and p.upper() in geo.US_STATES and len(parts) > 1:
                cc = "US"
                remaining.insert(0, p.upper())
                continue
        remaining.insert(0, p)
    if remaining:
        out["city"] = remaining[0][:120]
        if len(remaining) > 1:
            out["region"] = remaining[1][:100]
    if cc is None and out["city"]:
        cc = geo.CITY_HINTS.get(out["city"].lower())
    if cc:
        out["country_code"] = cc
        out["country"] = geo.country_name(cc)
    return out


_nlp = None


def _spacy(model: str):
    global _nlp
    if _nlp is None:
        import spacy
        _nlp = spacy.load(model, disable=["lemmatizer"])
    return _nlp


def locations_from_text(text: str, model: str = "en_core_web_sm") -> list[str]:
    """GPE entities via spaCy NER (used only when the source has no location field)."""
    if not text:
        return []
    doc = _spacy(model)(text[:5000])
    seen, out = set(), []
    for ent in doc.ents:
        if ent.label_ == "GPE" and ent.text not in seen:
            seen.add(ent.text)
            out.append(ent.text)
    return out
