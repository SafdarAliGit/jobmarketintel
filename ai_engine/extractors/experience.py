from __future__ import annotations

import re

WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "a": 1, "an": 1}
NUM = r"(\d{1,2}(?:\.\d)?|" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")"
YRS = r"(?:years?|yrs?)"

PATTERNS = [
    # 3-5 years / 3 to 5 years / 3–5+ yrs
    re.compile(rf"(?i)\b{NUM}\s*\+?\s*(?:-|to|–)\s*{NUM}\s*\+?\s*{YRS}"),
    # minimum of 5 years / at least five years / 5+ years / 5 or more years
    re.compile(rf"(?i)(?:(minimum|min\.?|at least|over|more than)\s+(?:of\s+)?)?\b{NUM}\s*(\+|plus|or more)?\s*{YRS}"),
]
CONTEXT = re.compile(r"(?i)experience|exp\b|background|working|professional|industry|hands-on|track record")
NEG_CONTEXT = re.compile(r"(?i)\b(old|company|founded|history|anniversary|warranty|contract term|years? ago)\b")


def _num(s: str) -> float:
    s = s.lower()
    return float(WORDS[s]) if s in WORDS else float(s)


def extract_experience(text: str) -> dict | None:
    """Return {"min": float|None, "max": float|None, "evidence": str} or None."""
    if not text:
        return None
    best = None
    for m in PATTERNS[0].finditer(text):
        win = text[max(0, m.start() - 80): m.end() + 80]
        if not CONTEXT.search(win) or NEG_CONTEXT.search(text[m.end(): m.end() + 25]):
            continue
        lo, hi = _num(m.group(1)), _num(m.group(2))
        if 0 <= lo <= hi <= 40:
            best = best or {"min": lo, "max": hi, "evidence": win.strip()[:200]}
    if best:
        return best
    for m in PATTERNS[1].finditer(text):
        win = text[max(0, m.start() - 80): m.end() + 80]
        if not CONTEXT.search(win) or NEG_CONTEXT.search(text[m.end(): m.end() + 25]):
            continue
        n = _num(m.group(2))
        if not 0 <= n <= 40:
            continue
        cand = {"min": n, "max": None, "evidence": win.strip()[:200]}
        if best is None or n < best["min"]:  # the first/lowest requirement is the entry bar
            best = cand
    return best
