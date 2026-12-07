"""Keyword-rule classifier used until enough confirmed labels exist to train a model."""
from __future__ import annotations

import re


class RuleClassifier:
    def __init__(self, categories: list[dict]):
        """categories: [{slug, name, keywords: [...], title_keywords: [...]}]"""
        self.cats = []
        for c in categories:
            kw = [k for k in c.get("keywords", []) if k]
            tk = [k for k in c.get("title_keywords", []) if k]
            def rx(words):
                if not words:
                    return None
                alts = "|".join(re.escape(w).replace(r"\ ", r"[\s\-]+") for w in sorted(set(words), key=len, reverse=True))
                return re.compile(rf"(?<![A-Za-z0-9])(?:{alts})(?![A-Za-z0-9])", re.IGNORECASE)
            self.cats.append((c["slug"], rx(kw), rx(tk)))

    def scores(self, title: str, text: str, skills: list[str] | None = None) -> dict[str, float]:
        skills_txt = " ; ".join(skills or [])
        out = {}
        for slug, kw, tk in self.cats:
            s = 0.0
            if tk:
                s += 4.0 * len(set(m.group(0).lower() for m in tk.finditer(title or "")))
            if kw:
                s += 1.5 * len(set(m.group(0).lower() for m in kw.finditer(title or "")))
                s += 1.0 * min(8, len(set(m.group(0).lower() for m in kw.finditer(text or ""))))
                s += 0.5 * len(set(m.group(0).lower() for m in kw.finditer(skills_txt)))
            out[slug] = s
        return out

    def predict(self, title: str, text: str, skills: list[str] | None = None, min_score: float = 3.0):
        sc = self.scores(title, text, skills)
        if not sc:
            return None, 0.0, sc
        best = max(sc, key=sc.get)
        total = sum(sc.values())
        if sc[best] < min_score:
            return None, 0.0, sc
        return best, round(sc[best] / total, 3) if total else 0.0, sc
