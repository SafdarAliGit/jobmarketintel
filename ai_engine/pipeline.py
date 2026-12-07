"""End-to-end extraction for one job record. Stateless apart from cached matchers."""
from __future__ import annotations

import logging
import threading
from dataclasses import asdict
from pathlib import Path

from . import ENGINE_VERSION
from .classify.model import ModelClassifier
from .classify.rules import RuleClassifier
from .extractors import location as loc
from .extractors.experience import extract_experience
from .extractors.qualifications import QualificationMatcher
from .extractors.salary import extract_salary, parse_salary_fields
from .extractors.skills import SkillMatcher
from .extractors.title import clean_title, normalize_title, seniority
from .preprocessing import clean

log = logging.getLogger("jmi.nlp")


class Engine:
    def __init__(self, spacy_model: str = "en_core_web_sm"):
        self.spacy_model = spacy_model
        self._lock = threading.Lock()
        self._matchers: dict[str, SkillMatcher] = {}
        self._qual: tuple[str, QualificationMatcher] | None = None
        self._rules: tuple[str, RuleClassifier] | None = None
        self._model: ModelClassifier | None = None

    # ------------------------------------------------------------- caches
    def matcher(self, taxonomy: list[dict], key: str | None = None) -> SkillMatcher:
        key = key or SkillMatcher.taxonomy_hash(taxonomy)
        with self._lock:
            m = self._matchers.get(key)
            if m is None:
                m = SkillMatcher(taxonomy)
                self._matchers = {key: m}  # keep only the latest taxonomy
            return m

    def qual_matcher(self, vocab: dict) -> QualificationMatcher:
        import hashlib
        import json
        key = hashlib.sha256(json.dumps(vocab, sort_keys=True).encode()).hexdigest()
        with self._lock:
            if self._qual is None or self._qual[0] != key:
                self._qual = (key, QualificationMatcher(vocab))
            return self._qual[1]

    def rules(self, categories: list[dict]) -> RuleClassifier:
        import hashlib
        import json
        key = hashlib.sha256(json.dumps(categories, sort_keys=True).encode()).hexdigest()
        with self._lock:
            if self._rules is None or self._rules[0] != key:
                self._rules = (key, RuleClassifier(categories))
            return self._rules[1]

    def model(self, path: str | None) -> ModelClassifier | None:
        if not path or not Path(path).exists():
            return None
        with self._lock:
            mtime = Path(path).stat().st_mtime
            if self._model is None or str(self._model.path) != str(path) or self._model.mtime != mtime:
                try:
                    self._model = ModelClassifier(Path(path))
                except Exception:  # noqa: BLE001
                    log.exception("failed to load classifier model")
                    self._model = None
            return self._model

    # ------------------------------------------------------------- processing
    def process(self, job: dict, ctx: dict) -> dict:
        taxonomy, categories = ctx["taxonomy"], ctx.get("categories", [])
        matcher = self.matcher(taxonomy, ctx.get("taxonomy_hash"))
        title_raw = job.get("title") or ""
        text = clean(job.get("description") or "")
        full = f"{clean_title(title_raw)}\n{text}"

        skills = []
        for m in matcher.extract(full):
            skills.append({"skill": m.skill, "confidence": round(m.confidence, 3), "method": "phrase",
                           "is_required": m.is_required, "evidence": m.evidence})
        found = {s["skill"] for s in skills}
        unknown_terms = []
        for term in job.get("source_skills") or []:
            canon = matcher.lookup(term)
            if canon and canon not in found:
                skills.append({"skill": canon, "confidence": 1.0, "method": "source", "is_required": None,
                               "evidence": f"listed by source: {term}"[:300]})
                found.add(canon)
            elif not canon and term.strip():
                unknown_terms.append(term.strip()[:120])

        llm = ctx.get("llm")
        llm_error = None
        if llm and text:
            from .providers import ProviderConfig, get_provider
            try:
                prov = get_provider(ProviderConfig(**llm))
                for term in prov.extract_skills(full):
                    canon = matcher.lookup(term)
                    if canon and canon not in found:
                        skills.append({"skill": canon, "confidence": 0.7, "method": "llm", "is_required": None,
                                       "evidence": f"LLM-suggested: {term}"[:300]})
                        found.add(canon)
                    elif not canon:
                        unknown_terms.append(term[:120])
            except Exception as exc:  # noqa: BLE001 - LLM is optional; local results still stand
                llm_error = str(exc)[:300]

        exp = extract_experience(text)
        exp_min = exp["min"] if exp else None

        salary = None
        if any(job.get(k) not in (None, "") for k in ("salary_min", "salary_max")):
            salary = parse_salary_fields(job.get("salary_min"), job.get("salary_max"),
                                         job.get("salary_currency") or ctx.get("default_currency"),
                                         job.get("salary_period"))
            if salary:
                salary["method"] = "field"
        if salary is None and job.get("salary_raw"):
            salary = extract_salary(job["salary_raw"], job.get("salary_currency") or ctx.get("default_currency"))
            if salary:
                salary["method"] = "field"
        if salary is None:
            salary = extract_salary(text, job.get("salary_currency"))
            if salary:
                salary["method"] = "pattern"

        quals = []
        if ctx.get("qualifications"):
            quals = [asdict(q) for q in self.qual_matcher(ctx["qualifications"]).extract(text)]

        location = None
        rt = loc.remote_type(job.get("location_raw") or "", title_raw, text[:3000])
        if not job.get("has_location") and ctx.get("infer_location", True) and text:
            try:
                ents = loc.locations_from_text(text, self.spacy_model)
            except Exception:  # noqa: BLE001 - spaCy model missing → skip NER
                ents = []
            if ents:
                location = loc.parse_location(", ".join(ents[:2]))
                location["raw"] = ", ".join(ents[:2])

        category = None
        skill_names = [s["skill"] for s in skills]
        model = self.model(ctx.get("model_path"))
        if model is not None:
            slug, conf = model.predict(title_raw, text, skill_names)
            if slug:
                category = {"slug": slug, "confidence": conf, "method": "model"}
        if category is None and categories:
            slug, conf, _ = self.rules(categories).predict(title_raw, text, skill_names)
            if slug:
                category = {"slug": slug, "confidence": conf, "method": "rule"}

        return {
            "id": job.get("id"),
            "title_clean": clean_title(title_raw)[:300],
            "normalized_title": normalize_title(title_raw)[:300],
            "seniority": seniority(title_raw, exp_min),
            "skills": skills,
            "unknown_terms": sorted(set(unknown_terms))[:50],
            "qualifications": quals,
            "experience": exp,
            "salary": salary,
            "remote_type": rt,
            "location": location,
            "category": category,
            "llm_error": llm_error,
            "engine_version": ENGINE_VERSION,
        }

    def process_batch(self, jobs: list[dict], ctx: dict) -> list[dict]:
        out = []
        for j in jobs:
            try:
                out.append(self.process(j, ctx))
            except Exception as exc:  # noqa: BLE001
                log.exception("processing job %s failed", j.get("id"))
                out.append({"id": j.get("id"), "error": str(exc)[:300]})
        return out


_default: Engine | None = None


def default_engine() -> Engine:
    global _default
    if _default is None:
        _default = Engine()
    return _default
