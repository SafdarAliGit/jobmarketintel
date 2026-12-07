from __future__ import annotations

import re
from dataclasses import dataclass

FIELD_RE = re.compile(
    r"(?i)\b(?:in|of)\s+((?:computer science|computer engineering|software engineering|data science|statistics|"
    r"mathematics|maths|math|applied mathematics|physics|electrical engineering|electronics|engineering|"
    r"information technology|information systems|economics|operations research|artificial intelligence|"
    r"machine learning|business|finance|bioinformatics|computational\s+\w+|a (?:related|quantitative|technical) field|"
    r"related field|quantitative field|stem)(?:\s*(?:,|or|/|and)\s*(?:computer science|statistics|mathematics|math|"
    r"physics|engineering|data science|economics|a related field|related field|information technology))*)")
OPTIONAL_RE = re.compile(r"(?i)preferred|a plus|nice to have|desirable|advantage|bonus|ideally")
REQUIRED_RE = re.compile(r"(?i)required|must|minimum|essential|mandatory")


@dataclass
class QualMatch:
    name: str
    kind: str
    level: str
    field_of_study: str
    is_required: bool | None
    evidence: str


class QualificationMatcher:
    def __init__(self, vocab: dict):
        self.items = []
        for d in vocab.get("degrees", []):
            self.items.append(("degree", d["name"], d.get("level", "n/a"), d.get("aliases", [])))
        for c in vocab.get("certifications", []):
            self.items.append(("certification", c["name"], "n/a", c.get("aliases", [])))
        self.patterns = []
        for kind, name, level, aliases in self.items:
            alts = sorted({a for a in aliases + [name]}, key=len, reverse=True)
            rx = "|".join(re.escape(a).replace(r"\ ", r"\s+") for a in alts)
            flags = re.IGNORECASE
            self.patterns.append((kind, name, level,
                                  re.compile(rf"(?<![A-Za-z0-9])(?:{rx})(?![A-Za-z0-9])", flags)))

    def extract(self, text: str) -> list[QualMatch]:
        out: dict[str, QualMatch] = {}
        if not text:
            return []
        for kind, name, level, rx in self.patterns:
            for m in rx.finditer(text):
                token = m.group(0)
                # avoid "MS Office"/"MS Excel"/"BS" noise and "master data" etc.
                after = text[m.end(): m.end() + 30].lower()
                if kind == "degree":
                    if token.lower() in ("ms degree", "bs degree") or len(token) > 3:
                        pass
                    if re.match(r"\s*(office|excel|word|teams|sql|azure|data management|data\b)", after):
                        continue
                    if token.lower() in ("master", "masters") and not re.match(r"\s*('?s)?\s*(degree|in|of)", after):
                        continue
                    if token.lower() in ("bachelor", "bachelors") and not re.match(r"\s*('?s)?\s*(degree|in|of)", after) \
                            and "degree" not in text[max(0, m.start() - 20): m.end() + 40].lower():
                        continue
                s0 = max(text.rfind("\n", 0, m.start()), text.rfind(". ", 0, m.start())) + 1
                e1 = min([i for i in (text.find("\n", m.end()), text.find(". ", m.end())) if i != -1] or [len(text)])
                sent = text[s0:e1]
                fm = FIELD_RE.search(text[m.start(): m.end() + 120]) if kind == "degree" else None
                req = False if OPTIONAL_RE.search(sent) else (True if REQUIRED_RE.search(sent) else None)
                q = QualMatch(name, kind, level, (fm.group(1).strip() if fm else "")[:150], req, sent.strip()[:300])
                if name not in out:
                    out[name] = q
                break
        return list(out.values())
