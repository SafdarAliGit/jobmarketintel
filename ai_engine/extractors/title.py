from __future__ import annotations

import re

SENIORITY_PATTERNS = [
    ("intern", re.compile(r"(?i)\b(intern|internship|trainee|apprentice|working student|werkstudent)\b")),
    ("principal", re.compile(r"(?i)\b(principal|distinguished|chief|head of|director|vp|vice president|staff)\b")),
    ("lead", re.compile(r"(?i)\b(lead|team lead|tech lead|manager)\b")),
    ("senior", re.compile(r"(?i)\b(senior|sr\.?|snr|iii|level 3|l3)\b")),
    ("junior", re.compile(r"(?i)\b(junior|jr\.?|entry[- ]level|graduate|associate|new grad|i\b|level 1)\b")),
    ("mid", re.compile(r"(?i)\b(mid[- ]?level|intermediate|ii\b|level 2)\b")),
]
NOISE = re.compile(r"(?i)\s*[\(\[][^)\]]*(m/w/d|f/m/d|m/f/d|w/m/d|all genders|h/f|remote|hybrid|on-?site)[^)\]]*[\)\]]")


def clean_title(title: str) -> str:
    t = NOISE.sub("", title or "")
    t = re.sub(r"\s*[-|–]\s*(remote|hybrid|on-?site|urgent|immediate start)\b.*$", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" -|,")


def normalize_title(title: str) -> str:
    t = clean_title(title).lower()
    t = re.sub(r"\b(sr\.?|snr)\b", "senior", t)
    t = re.sub(r"\bjr\.?\b", "junior", t)
    t = re.sub(r"\bml\b", "machine learning", t)
    t = re.sub(r"\bai\b", "ai", t)
    t = re.sub(r"[^a-z0-9+#/ ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def seniority(title: str, exp_min: float | None = None) -> str:
    t = title or ""
    for level, rx in SENIORITY_PATTERNS:
        if rx.search(t):
            return level
    if exp_min is not None:
        if exp_min >= 8:
            return "lead"
        if exp_min >= 5:
            return "senior"
        if exp_min >= 2:
            return "mid"
        return "junior"
    return "unknown"
