"""Taxonomy-driven skill extraction.

Aliases are compiled into two alternation regexes (case-insensitive / case-sensitive)
with technology-aware word boundaries so tokens like ``C#``, ``.NET``, ``Node.js``,
``scikit-learn`` and ``CI/CD`` match correctly. Aliases flagged ``ambiguous`` (R, C, Go,
Spark, Excel…) are only accepted when other technical evidence is nearby.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from ..preprocessing import sentences

LEFT = r"(?<![A-Za-z0-9_])"
RIGHT = r"(?![A-Za-z0-9_+#])(?!\.[A-Za-z0-9])"

CONTEXT_RE = re.compile(
    r"(?i)\b(programming|language|languages|framework|frameworks|librar(?:y|ies)|tools?|stack|"
    r"experience (?:in|with)|proficien\w*|knowledge of|skills?|developer|engineer(?:ing)?|coding|code|"
    r"scripting|platform|technolog\w+|software|develop\w*|data|analytics|cloud|sql|python|java|"
    r"using|expertise|familiarity|hands-on)\b")

OPTIONAL_RE = re.compile(r"(?i)\b(nice to have|nice-to-have|preferred|a plus|is a plus|bonus|desirable|"
                         r"advantageous|would be great|optional|good to have|ideally|familiarity with)\b")
REQUIRED_RE = re.compile(r"(?i)\b(required|requirements?|must have|must-have|must|minimum|essential|"
                         r"mandatory|strong|proficien\w+|expert|solid|you have|you will need|qualifications?|\d+\+?\s*(?:years?|yrs?)|experience (?:with|in|using))\b")


_SPACE_RE = re.compile(r"[\s\-]+")


def _norm(s: str) -> str:
    return _SPACE_RE.sub(" ", s)


@dataclass
class SkillMatch:
    skill: str
    alias: str
    start: int
    end: int
    confidence: float
    is_required: bool | None
    evidence: str
    method: str = "phrase"


@dataclass
class SkillMatcher:
    taxonomy: list[dict]
    _ci: re.Pattern | None = field(default=None, init=False)
    _cs: re.Pattern | None = field(default=None, init=False)
    _lookup_ci: dict = field(default_factory=dict, init=False)
    _lookup_cs: dict = field(default_factory=dict, init=False)

    def __post_init__(self):
        ci, cs = [], []
        for item in self.taxonomy:
            for a in item["aliases"]:
                alias = a["alias"].strip()
                if not alias:
                    continue
                rec = (item["name"], bool(a.get("ambiguous")))
                if a.get("case_sensitive"):
                    self._lookup_cs[_norm(alias)] = rec
                    cs.append(alias)
                else:
                    self._lookup_ci[_norm(alias).casefold()] = rec
                    ci.append(alias)

        def build(aliases, flags):
            if not aliases:
                return None
            alts = []
            for a in sorted(set(aliases), key=len, reverse=True):
                esc = re.sub(r"(?:\\[ \-])+", r"[\\s\\-]+", re.escape(a))
                alts.append(esc)
            return re.compile(LEFT + "(" + "|".join(alts) + ")" + RIGHT, flags)

        self._ci = build(ci, re.IGNORECASE)
        self._cs = build(cs, 0)

    @staticmethod
    def taxonomy_hash(taxonomy: list[dict]) -> str:
        return hashlib.sha256(json.dumps(taxonomy, sort_keys=True).encode()).hexdigest()[:16]

    def _raw_matches(self, text: str):
        out = []
        if self._ci:
            for m in self._ci.finditer(text):
                rec = self._lookup_ci.get(_norm(m.group(1)).casefold())
                if rec:
                    out.append((m.start(1), m.end(1), m.group(1), rec[0], rec[1]))
        if self._cs:
            for m in self._cs.finditer(text):
                rec = self._lookup_cs.get(_norm(m.group(1)))
                if rec:
                    out.append((m.start(1), m.end(1), m.group(1), rec[0], rec[1]))
        # resolve overlaps: prefer longer spans
        out.sort(key=lambda x: (x[0], -(x[1] - x[0])))
        res, last_end = [], -1
        for item in out:
            if item[0] >= last_end:
                res.append(item)
                last_end = item[1]
        return res

    def extract(self, text: str) -> list[SkillMatch]:
        if not text:
            return []
        raw = self._raw_matches(text)
        sent_spans = sentences(text)
        strong_positions = [r[0] for r in raw if not r[4]]
        by_skill: dict[str, SkillMatch] = {}
        for start, end, alias, skill, ambiguous in raw:
            conf = 1.0
            if ambiguous:
                win = text[max(0, start - 60): end + 60]
                near_strong = any(abs(p - start) <= 60 for p in strong_positions)
                listy = bool(re.search(r"[,/|•(]\s*$", text[max(0, start - 3):start])) or \
                    bool(re.match(r"^\s*[,/|)]", text[end:end + 3]))
                if not (near_strong or (CONTEXT_RE.search(win) and listy) or
                        (CONTEXT_RE.search(win) and alias.isupper() and len(alias) <= 2 and listy)):
                    continue
                conf = 0.8 if near_strong else 0.7
                # single-letter languages need very strong evidence: list context AND nearby skills
                if len(alias) == 1 and not (near_strong and listy):
                    continue
                if alias.lower() == "spark" and re.search(r"(?i)\ba\s+$", text[max(0, start - 3):start]):
                    continue
                if alias in ("Go",) and re.match(r"^\s+(to|ahead|live|beyond|back|through|above)\b", text[end:end + 12]):
                    continue
            s0, s1 = next(((a, b) for a, b in sent_spans if a <= start < b), (max(0, start - 80), end + 80))
            sent = text[s0:s1]
            req: bool | None = None
            if OPTIONAL_RE.search(sent):
                req = False
            elif REQUIRED_RE.search(sent):
                req = True
            evidence = sent.strip()
            if len(evidence) > 280:
                rel = start - s0
                evidence = sent[max(0, rel - 120): rel + 140].strip()
            prev = by_skill.get(skill)
            if prev is None or conf > prev.confidence or (prev.is_required is not True and req is True):
                by_skill[skill] = SkillMatch(skill, alias, start, end, max(conf, prev.confidence if prev else 0),
                                             req if prev is None else (req if req is not None else prev.is_required),
                                             evidence[:300])
        return sorted(by_skill.values(), key=lambda m: m.start)

    def lookup(self, term: str) -> str | None:
        """Map a free-text skill term (e.g. from a 'skills' column) to a canonical skill."""
        t = _norm(term.strip())
        if not t:
            return None
        rec = self._lookup_cs.get(t) or self._lookup_ci.get(t.casefold())
        if rec is None:
            rec = self._lookup_ci.get(re.sub(r"[_]+", " ", t).casefold())
        return rec[0] if rec else None
