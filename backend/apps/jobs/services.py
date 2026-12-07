"""Job persistence helpers, NLP integration and search."""
from __future__ import annotations

import json
import logging
import os
import re
from decimal import Decimal

import httpx
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from data_import.normalize import location_key, normalize_company
from jmi_shared.config import load_config
from jmi_shared.paths import get_paths

from ..core.models import AppSettings
from .models import (Category, Company, Job, JobQualification, JobSkill, Location, ProcessingRun, Qualification,
                     Salary, Skill, SkillAlias, SkillCandidate, Source)

log = logging.getLogger("jmi.jobs")


class NLPUnavailable(RuntimeError):
    pass


# ------------------------------------------------------------------ entity helpers
class EntityCache:
    """Per-import caches to avoid repeated get_or_create round-trips."""

    def __init__(self):
        self.companies: dict[str, Company] = {}
        self.locations: dict[str, Location] = {}
        self.sources: dict[str, Source] = {}

    def company(self, name: str) -> Company | None:
        name = (name or "").strip()
        if not name:
            return None
        key = normalize_company(name) or name.lower()
        if key not in self.companies:
            obj, _ = Company.objects.get_or_create(normalized_name=key[:255], defaults={"name": name[:255]})
            self.companies[key] = obj
        return self.companies[key]

    def location(self, loc: dict) -> Location | None:
        if not any(loc.get(k) for k in ("city", "region", "country_code", "country")) and \
                loc.get("remote_type", "unknown") == "unknown":
            return None
        key = location_key(loc.get("city", ""), loc.get("region", ""), loc.get("country_code", ""),
                           loc.get("remote_type", "unknown"))
        if key not in self.locations:
            obj, _ = Location.objects.get_or_create(normalized_key=key, defaults={
                "city": loc.get("city", "")[:120], "region": loc.get("region", "")[:100],
                "country_code": (loc.get("country_code") or "")[:2], "country": loc.get("country", "")[:100],
                "remote_type": loc.get("remote_type", "unknown")})
            self.locations[key] = obj
        return self.locations[key]

    def source(self, name: str, kind: str = "file_import") -> Source:
        name = (name or "File import").strip()[:150]
        if name not in self.sources:
            obj, _ = Source.objects.get_or_create(name=name, defaults={"kind": kind})
            self.sources[name] = obj
        return self.sources[name]


def resolve_category(raw: str) -> Category | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    from django.utils.text import slugify
    return Category.objects.filter(Q(name__iexact=raw) | Q(slug=slugify(raw))).first()


# ------------------------------------------------------------------ NLP context
_tax_cache: dict = {"key": None, "payload": None}


def taxonomy_payload() -> tuple[list[dict], str]:
    key = (Skill.objects.filter(active=True).count(), SkillAlias.objects.count(),
           str(Skill.objects.aggregate(m=Max("updated_at"))["m"]),
           str(SkillAlias.objects.aggregate(m=Max("updated_at"))["m"]))
    if _tax_cache["key"] != key:
        skills = {s.id: {"name": s.name, "aliases": []} for s in Skill.objects.filter(active=True)}
        for a in SkillAlias.objects.filter(skill__active=True).values("skill_id", "alias", "case_sensitive", "ambiguous"):
            skills[a["skill_id"]]["aliases"].append(
                {"alias": a["alias"], "case_sensitive": a["case_sensitive"], "ambiguous": a["ambiguous"]})
        payload = sorted(skills.values(), key=lambda x: x["name"])
        import hashlib
        h = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        _tax_cache.update(key=key, payload=(payload, h))
    return _tax_cache["payload"]


def categories_payload() -> list[dict]:
    return [{"slug": c.slug, "name": c.name, "keywords": c.keywords or [], "title_keywords": c.title_keywords or []}
            for c in Category.objects.filter(active=True)]


def qualifications_payload() -> dict:
    out = {"degrees": [], "certifications": []}
    for q in Qualification.objects.all():
        item = {"name": q.name, "level": q.level, "aliases": q.aliases or []}
        out["degrees" if q.kind == "degree" else "certifications"].append(item)
    return out


def classifier_path():
    return get_paths().models / "category_classifier.joblib"


def llm_config() -> dict | None:
    from ..online.models import AIProviderConfig
    s = AppSettings.get()
    prov = AIProviderConfig.objects.filter(enabled=True, use_for_extraction=True).exclude(provider="local").first()
    if prov is None:
        return None
    from jmi_shared import netguard
    if prov.provider != "ollama" and not (s.online_mode and s.external_ai_enabled):
        return None
    if prov.provider == "ollama" and not netguard.is_loopback_host(
            (prov.endpoint or "http://127.0.0.1").split("//")[-1].split(":")[0].split("/")[0]) and \
            not (s.online_mode and s.external_ai_enabled):
        return None
    return {"provider": prov.provider, "endpoint": prov.endpoint, "model": prov.model,
            "api_key": prov.get_api_key() if prov.api_key_encrypted else "", "timeout_s": prov.timeout_s}


def nlp_context(use_llm: bool = True) -> dict:
    tax, h = taxonomy_payload()
    return {"taxonomy": tax, "taxonomy_hash": h, "categories": categories_payload(),
            "qualifications": qualifications_payload(), "model_path": str(classifier_path()),
            "default_currency": "", "llm": llm_config() if use_llm else None}


def job_payload(job: Job) -> dict:
    rec = job.raw_record.get("_mapped", {}) if isinstance(job.raw_record, dict) else {}
    return {"id": job.id, "title": job.title, "description": job.description,
            "has_location": job.location_id is not None and (job.location.city or job.location.country_code),
            "location_raw": rec.get("location_raw", ""), "source_skills": job.source_skills or [],
            "salary_raw": rec.get("salary_raw", ""), "salary_min": rec.get("salary_min"),
            "salary_max": rec.get("salary_max"), "salary_currency": rec.get("salary_currency", ""),
            "salary_period": rec.get("salary_period", "")}


def run_nlp(jobs: list[dict], ctx: dict) -> list[dict]:
    """Call the NLP service (or run in-process when configured)."""
    cfg = load_config()
    if os.environ.get("JMI_NLP_INPROCESS") == "1" or cfg["nlp"].get("mode") == "inprocess":
        from ai_engine.pipeline import default_engine
        return default_engine().process_batch(jobs, ctx)
    from ai_engine.server import get_token
    url = f"http://127.0.0.1:{cfg['server']['nlp_port']}/process"
    try:
        r = httpx.post(url, json={"jobs": jobs, "context": ctx}, headers={"X-JMI-Token": get_token()},
                       timeout=600)
    except httpx.TransportError as exc:
        raise NLPUnavailable(f"NLP engine not reachable on port {cfg['server']['nlp_port']}: {exc}") from exc
    if r.status_code != 200:
        raise NLPUnavailable(f"NLP engine error {r.status_code}: {r.text[:200]}")
    return r.json()["results"]


def nlp_engine_status() -> dict:
    cfg = load_config()
    if os.environ.get("JMI_NLP_INPROCESS") == "1" or cfg["nlp"].get("mode") == "inprocess":
        return {"mode": "inprocess", "ok": True}
    try:
        r = httpx.get(f"http://127.0.0.1:{cfg['server']['nlp_port']}/health", timeout=2)
        return {"mode": "service", "ok": r.status_code == 200, **r.json()}
    except Exception as exc:  # noqa: BLE001
        return {"mode": "service", "ok": False, "error": str(exc)[:200]}


# ------------------------------------------------------------------ applying results
def _dec(v):
    return None if v is None else Decimal(str(round(float(v), 2)))


@transaction.atomic
def apply_result(job: Job, res: dict, run: ProcessingRun, skills_by_name: dict[str, Skill],
                 quals_by_name: dict[str, Qualification], cats_by_slug: dict[str, Category]) -> None:
    if res.get("error"):
        job.nlp_status, job.nlp_error = "failed", res["error"][:300]
        job.save(update_fields=["nlp_status", "nlp_error", "updated_at"])
        return
    JobSkill.objects.filter(job=job).exclude(method="manual").delete()
    manual = set(JobSkill.objects.filter(job=job, method="manual").values_list("skill__name", flat=True))
    JobSkill.objects.bulk_create([
        JobSkill(job=job, skill=skills_by_name[s["skill"]], confidence=s["confidence"], method=s["method"],
                 is_required=s["is_required"], evidence=s["evidence"][:300], processing_run=run)
        for s in res["skills"] if s["skill"] in skills_by_name and s["skill"] not in manual], ignore_conflicts=True)
    for term in res.get("unknown_terms", []):
        cand, created = SkillCandidate.objects.get_or_create(term=term[:120])
        if not created:
            SkillCandidate.objects.filter(pk=cand.pk).update(occurrences=cand.occurrences + 1)
    JobQualification.objects.filter(job=job).delete()
    JobQualification.objects.bulk_create([
        JobQualification(job=job, qualification=quals_by_name[q["name"]], field_of_study=q["field_of_study"][:150],
                         is_required=q["is_required"], evidence=q["evidence"][:300])
        for q in res.get("qualifications", []) if q["name"] in quals_by_name], ignore_conflicts=True)
    sal = res.get("salary")
    if sal:
        Salary.objects.update_or_create(job=job, defaults={
            "min_amount": _dec(sal["min"]), "max_amount": _dec(sal["max"]), "currency": (sal["currency"] or "")[:3],
            "period": sal["period"], "annual_min": _dec(sal["annual_min"]), "annual_max": _dec(sal["annual_max"]),
            "raw_text": sal["raw_text"][:300], "method": sal.get("method", "pattern")})
    exp = res.get("experience")
    job.exp_min_years = _dec(exp["min"]) if exp and exp.get("min") is not None else None
    job.exp_max_years = _dec(exp["max"]) if exp and exp.get("max") is not None else None
    job.normalized_title = res["normalized_title"] or job.normalized_title
    if job.seniority == "unknown" or not job.raw_record.get("_mapped", {}).get("seniority"):
        job.seniority = res["seniority"]
    cat = res.get("category")
    if job.category_method not in ("manual", "source") and cat and cat["slug"] in cats_by_slug:
        job.category = cats_by_slug[cat["slug"]]
        job.category_confidence = cat["confidence"]
        job.category_method = cat["method"]
    elif job.category_method not in ("manual", "source") and not cat:
        job.category, job.category_confidence, job.category_method = None, None, ""
    loc = res.get("location")
    if loc and (job.location is None or not (job.location.city or job.location.country_code)):
        loc["remote_type"] = res.get("remote_type") or loc.get("remote_type", "unknown")
        job.location = EntityCache().location(loc)
    elif job.location is not None and job.location.remote_type == "unknown" and res.get("remote_type") not in (None, "unknown"):
        job.location = EntityCache().location({"city": job.location.city, "region": job.location.region,
                                               "country_code": job.location.country_code,
                                               "country": job.location.country, "remote_type": res["remote_type"]})
    job.nlp_status, job.nlp_error = "done", (res.get("llm_error") or "")[:300]
    job.save()


def process_jobs(job_ids: list[int], user=None, progress=None, batch_size: int = 100) -> dict:
    s = AppSettings.get()
    if not s.local_nlp_enabled:
        raise NLPUnavailable("Local NLP is disabled in settings")
    ctx = nlp_context()
    from ai_engine import ENGINE_VERSION
    run = ProcessingRun.objects.create(kind="nlp_extract", engine="local+llm" if ctx.get("llm") else "local",
                                       model_name=load_config()["nlp"]["spacy_model"],
                                       engine_version=ENGINE_VERSION, items_total=len(job_ids),
                                       triggered_by=user if user is not None and getattr(user, "is_authenticated", False) else None,
                                       params={"llm": bool(ctx.get("llm")), "taxonomy_hash": ctx["taxonomy_hash"]})
    skills = {s.name: s for s in Skill.objects.filter(active=True)}
    quals = {q.name: q for q in Qualification.objects.all()}
    cats = {c.slug: c for c in Category.objects.filter(active=True)}
    ok = failed = 0
    try:
        for i in range(0, len(job_ids), batch_size):
            chunk = list(Job.objects.filter(id__in=job_ids[i:i + batch_size]).select_related("location"))
            results = {r["id"]: r for r in run_nlp([job_payload(j) for j in chunk], ctx)}
            for job in chunk:
                res = results.get(job.id, {"error": "no result"})
                apply_result(job, res, run, skills, quals, cats)
                if res.get("error"):
                    failed += 1
                else:
                    ok += 1
            if progress:
                progress(int(100 * min(len(job_ids), i + batch_size) / max(1, len(job_ids))),
                         f"processed {ok + failed}/{len(job_ids)} jobs")
        run.status = "done"
    except NLPUnavailable:
        run.status = "failed"
        raise
    finally:
        run.items_ok, run.items_failed, run.finished_at = ok, failed, timezone.now()
        if run.status == "running":
            run.status = "failed"
        run.save()
    return {"run_id": run.id, "ok": ok, "failed": failed}


# ------------------------------------------------------------------ search
def fts_query(q: str) -> str:
    terms = re.findall(r"[\w+#.]+", q)
    return " ".join('"' + t.replace('"', '""') + '"' for t in terms[:12])


def search_jobs(qs, q: str):
    from django.db import connection
    q = (q or "").strip()
    if not q:
        return qs
    if connection.vendor == "sqlite":
        match = fts_query(q)
        if not match:
            return qs
        from django.db.models.expressions import RawSQL
        return qs.filter(Q(id__in=RawSQL("SELECT rowid FROM job_fts WHERE job_fts MATCH %s", [match])) |
                         Q(company__name__icontains=q))
    from django.contrib.postgres.search import SearchQuery, SearchVector
    return qs.annotate(_sv=SearchVector("title", "description")).filter(
        Q(_sv=SearchQuery(q, search_type="websearch")) | Q(company__name__icontains=q))
