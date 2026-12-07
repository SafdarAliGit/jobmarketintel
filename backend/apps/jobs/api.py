import random
from datetime import date

from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from ninja import Router, Schema
from ninja.errors import HttpError

from ..analytics.services import Filters, jobs_qs
from ..core.api_utils import auth, paginate, require
from ..core.audit import audit
from ..core.tasks import enqueue
from .models import (Category, CurrencyRate, Job, JobSkill, ProcessingRun, Qualification, Skill, SkillAlias,
                     SkillAnnotation, SkillCandidate, Source)
from .services import search_jobs

router = Router(tags=["jobs & skills"])


def job_row(j: Job):
    return {"id": j.id, "title": j.title, "company": j.company.name if j.company else None,
            "location": j.location.label() if j.location else None,
            "country": j.location.country_code if j.location else None,
            "remote_type": j.location.remote_type if j.location else "unknown",
            "category": j.category.name if j.category else None, "category_slug": j.category.slug if j.category else None,
            "seniority": j.seniority, "employment_type": j.employment_type,
            "posted_at": j.posted_at.isoformat() if j.posted_at else None, "nlp_status": j.nlp_status,
            "skills": [js.skill.name for js in j.job_skills.all()][:12], "source": j.source.name,
            "has_salary": hasattr(j, "salary")}


@router.get("/jobs", auth=auth)
@require("view_jobs")
def list_jobs(request, q: str = "", category: str = "", country: str = "", skill: str = "", seniority: str = "",
              remote_type: str = "", employment_type: str = "", exp_min: float | None = None,
              exp_max: float | None = None, has_salary: bool = False, date_from: str = "", date_to: str = "",
              nlp_status: str = "", source: int | None = None, import_batch: int | None = None,
              uncategorized: bool = False, sort: str = "-posted", page: int = 1, page_size: int = 25):
    f = Filters.from_params(category=category, country=country, date_from=date_from, date_to=date_to,
                            seniority=seniority, remote_type=remote_type, source=source)
    qs = jobs_qs(f)
    qs = search_jobs(qs, q)
    if skill:
        for s in [x for x in skill.split(",") if x]:
            qs = qs.filter(job_skills__skill__name=s)
    if employment_type:
        qs = qs.filter(employment_type=employment_type)
    if exp_min is not None:
        qs = qs.filter(exp_min_years__gte=exp_min)
    if exp_max is not None:
        qs = qs.filter(exp_min_years__lte=exp_max)
    if has_salary:
        qs = qs.filter(salary__isnull=False)
    if nlp_status:
        qs = qs.filter(nlp_status=nlp_status)
    if import_batch:
        qs = qs.filter(import_batch_id=import_batch)
    if uncategorized:
        qs = qs.filter(category__isnull=True)
    order = {"-posted": ["-eff_date", "-id"], "posted": ["eff_date", "id"], "title": ["title"], "-id": ["-id"],
             "company": ["company__name"]}.get(sort, ["-eff_date", "-id"])
    qs = qs.distinct().order_by(*order).select_related("company", "location", "category", "source", "salary") \
        .prefetch_related("job_skills__skill")
    res = paginate(qs, page, page_size)
    res["items"] = [job_row(j) for j in res["items"]]
    return res


@router.get("/jobs/{jid}", auth=auth)
@require("view_jobs")
def job_detail(request, jid: int):
    j = get_object_or_404(Job.objects.select_related("company", "location", "category", "source", "import_batch"), pk=jid)
    sal = getattr(j, "salary", None)
    d = job_row(j)
    d.update({
        "description": j.description, "url": j.url, "external_id": j.external_id,
        "exp_min_years": float(j.exp_min_years) if j.exp_min_years is not None else None,
        "exp_max_years": float(j.exp_max_years) if j.exp_max_years is not None else None,
        "category_confidence": j.category_confidence, "category_method": j.category_method,
        "collected_at": j.collected_at.isoformat(), "import_batch": j.import_batch_id, "nlp_error": j.nlp_error,
        "skills_detail": [{"id": js.id, "skill_id": js.skill_id, "skill": js.skill.name, "kind": js.skill.kind,
                           "confidence": js.confidence, "method": js.method, "is_required": js.is_required,
                           "evidence": js.evidence} for js in j.job_skills.select_related("skill").order_by("skill__name")],
        "qualifications": [{"name": q.qualification.name, "kind": q.qualification.kind, "field": q.field_of_study,
                            "is_required": q.is_required, "evidence": q.evidence}
                           for q in j.job_qualifications.select_related("qualification")],
        "salary": {"min": float(sal.min_amount) if sal.min_amount is not None else None,
                   "max": float(sal.max_amount) if sal.max_amount is not None else None, "currency": sal.currency,
                   "period": sal.period, "annual_min": float(sal.annual_min) if sal.annual_min is not None else None,
                   "annual_max": float(sal.annual_max) if sal.annual_max is not None else None,
                   "raw_text": sal.raw_text, "method": sal.method} if sal else None,
        "annotation": {"gold_skills": j.annotation.gold_skills, "notes": j.annotation.notes}
        if hasattr(j, "annotation") else None,
    })
    return d


class JobPatch(Schema):
    category_slug: str | None = None
    seniority: str | None = None


@router.patch("/jobs/{jid}", auth=auth)
@require("edit_jobs")
def patch_job(request, jid: int, data: JobPatch):
    j = get_object_or_404(Job, pk=jid)
    changes = {}
    if data.category_slug is not None:
        cat = Category.objects.filter(slug=data.category_slug).first() if data.category_slug else None
        if data.category_slug and cat is None:
            raise HttpError(400, "unknown category")
        changes["category"] = [j.category.slug if j.category else None, data.category_slug]
        j.category, j.category_method, j.category_confidence = cat, "manual" if cat else "", 1.0 if cat else None
    if data.seniority:
        if data.seniority not in dict(Job.SENIORITY):
            raise HttpError(400, "invalid seniority")
        changes["seniority"] = [j.seniority, data.seniority]
        j.seniority = data.seniority
    j.save()
    audit(request, "job.update", j, changes)
    return job_detail(request, jid)


class SkillAdd(Schema):
    skill_id: int
    is_required: bool | None = None


@router.post("/jobs/{jid}/skills", auth=auth)
@require("edit_jobs")
def add_job_skill(request, jid: int, data: SkillAdd):
    j = get_object_or_404(Job, pk=jid)
    sk = get_object_or_404(Skill, pk=data.skill_id)
    JobSkill.objects.update_or_create(job=j, skill=sk, defaults={"method": "manual", "confidence": 1.0,
                                                               "is_required": data.is_required, "evidence": "added manually"})
    audit(request, "job.skill_add", j, {"skill": sk.name})
    return {"ok": True}


@router.delete("/jobs/{jid}/skills/{skill_id}", auth=auth)
@require("edit_jobs")
def remove_job_skill(request, jid: int, skill_id: int):
    j = get_object_or_404(Job, pk=jid)
    JobSkill.objects.filter(job=j, skill_id=skill_id).delete()
    audit(request, "job.skill_remove", j, {"skill_id": skill_id})
    return {"ok": True}


@router.delete("/jobs/{jid}", auth=auth)
@require("edit_jobs")
def delete_job(request, jid: int):
    j = get_object_or_404(Job, pk=jid)
    audit(request, "job.delete", j, {"title": j.title})
    j.delete()
    return {"ok": True}


# ------------------------------------------------------------- reference lists
@router.get("/meta/filters", auth=auth)
def filter_options(request):
    return {
        "categories": [{"slug": c.slug, "name": c.name, "is_target": c.is_target}
                       for c in Category.objects.filter(active=True).order_by("-is_target", "name")],
        "countries": [{"code": r["location__country_code"], "jobs": r["c"]} for r in
                      Job.objects.exclude(location__country_code="").exclude(location__isnull=True)
                      .values("location__country_code").annotate(c=Count("id")).order_by("-c")],
        "sources": [{"id": s.id, "name": s.name, "kind": s.kind} for s in Source.objects.order_by("name")],
        "seniority": [k for k, _ in Job.SENIORITY], "employment_types": [k for k, _ in Job.EMPLOYMENT],
        "remote_types": ["onsite", "hybrid", "remote", "unknown"],
    }


@router.get("/skills", auth=auth)
@require("view_jobs")
def list_skills(request, q: str = "", kind: str = "", category: str = "", page: int = 1, page_size: int = 100,
                include_inactive: bool = False):
    qs = Skill.objects.select_related("category").annotate(jobs=Count("job_skills__job", distinct=True))
    if not include_inactive:
        qs = qs.filter(active=True)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(aliases__alias__icontains=q)).distinct()
    if kind:
        qs = qs.filter(kind=kind)
    if category:
        qs = qs.filter(category__slug=category)
    res = paginate(qs.order_by("-jobs", "name"), page, page_size, max_size=1000)
    res["items"] = [{"id": s.id, "name": s.name, "kind": s.kind, "category": s.category.name if s.category else None,
                     "category_slug": s.category.slug if s.category else None, "active": s.active, "jobs": s.jobs}
                    for s in res["items"]]
    return res


@router.get("/skills/{sid}", auth=auth)
@require("view_jobs")
def skill_detail(request, sid: int):
    s = get_object_or_404(Skill, pk=sid)
    return {"id": s.id, "name": s.name, "kind": s.kind, "category_slug": s.category.slug if s.category else None,
            "active": s.active, "aliases": [{"id": a.id, "alias": a.alias, "case_sensitive": a.case_sensitive,
                                             "ambiguous": a.ambiguous} for a in s.aliases.order_by("alias")],
            "jobs": s.job_skills.values("job").distinct().count()}


class AliasIn(Schema):
    alias: str
    case_sensitive: bool = False
    ambiguous: bool = False


class SkillIn(Schema):
    name: str
    kind: str = "tool"
    category_slug: str | None = None
    active: bool = True
    aliases: list[AliasIn] = []


def _save_skill(s: Skill, data: SkillIn):
    if data.kind not in dict(Skill.KIND):
        raise HttpError(400, "invalid kind")
    s.name, s.kind, s.active = data.name.strip(), data.kind, data.active
    s.slug = s.slug or slugify(data.name.replace("+", "plus").replace("#", "sharp").replace(".", "dot")) or slugify(data.name)
    s.category = Category.objects.filter(slug=data.category_slug).first() if data.category_slug else None
    s.save()
    keep = []
    for a in data.aliases:
        key = a.alias.casefold().strip()
        if not key:
            continue
        other = SkillAlias.objects.filter(alias_key=key).exclude(skill=s).first()
        if other:
            raise HttpError(400, f"alias '{a.alias}' already belongs to skill '{other.skill.name}'")
        obj, _ = SkillAlias.objects.update_or_create(skill=s, alias_key=key, defaults={
            "alias": a.alias.strip(), "case_sensitive": a.case_sensitive, "ambiguous": a.ambiguous})
        keep.append(obj.id)
    if not SkillAlias.objects.filter(skill=s, alias_key=s.name.casefold()).exists() and \
            not SkillAlias.objects.filter(alias_key=s.name.casefold()).exists():
        keep.append(SkillAlias.objects.create(skill=s, alias=s.name).id)
    SkillAlias.objects.filter(skill=s).exclude(id__in=keep).delete()


@router.post("/skills", auth=auth)
@require("manage_taxonomy")
def create_skill(request, data: SkillIn):
    if Skill.objects.filter(name__iexact=data.name.strip()).exists():
        raise HttpError(400, "skill already exists")
    s = Skill()
    _save_skill(s, data)
    Job.objects.filter(nlp_status="done").update(nlp_status="stale")
    audit(request, "skill.create", s, {"name": s.name})
    return skill_detail(request, s.id)


@router.put("/skills/{sid}", auth=auth)
@require("manage_taxonomy")
def update_skill(request, sid: int, data: SkillIn):
    s = get_object_or_404(Skill, pk=sid)
    _save_skill(s, data)
    Job.objects.filter(nlp_status="done").update(nlp_status="stale")
    audit(request, "skill.update", s, {"name": s.name, "aliases": [a.alias for a in data.aliases]})
    return skill_detail(request, s.id)


@router.post("/skills/{sid}/merge/{into_id}", auth=auth)
@require("manage_taxonomy")
def merge_skill(request, sid: int, into_id: int):
    src, dst = get_object_or_404(Skill, pk=sid), get_object_or_404(Skill, pk=into_id)
    if src.pk == dst.pk:
        raise HttpError(400, "cannot merge a skill into itself")
    for js in JobSkill.objects.filter(skill=src):
        if not JobSkill.objects.filter(job_id=js.job_id, skill=dst).exists():
            js.skill = dst
            js.save(update_fields=["skill"])
    JobSkill.objects.filter(skill=src).delete()
    SkillAlias.objects.filter(skill=src).update(skill=dst)
    audit(request, "skill.merge", dst, {"merged": src.name})
    src.delete()
    return {"ok": True}


@router.get("/skill-candidates", auth=auth)
@require("manage_taxonomy")
def candidates(request, status: str = "pending", page: int = 1, page_size: int = 50):
    res = paginate(SkillCandidate.objects.filter(status=status).order_by("-occurrences"), page, page_size)
    from rapidfuzz import fuzz, process
    names = list(Skill.objects.values_list("name", flat=True))
    res["items"] = [{"id": c.id, "term": c.term, "occurrences": c.occurrences, "status": c.status,
                     "suggestion": (lambda m: m[0] if m and m[1] >= 80 else None)(
                         process.extractOne(c.term, names, scorer=fuzz.WRatio))} for c in res["items"]]
    return res


class CandidateAction(Schema):
    action: str  # approve | merge | reject
    skill_id: int | None = None
    kind: str = "tool"
    category_slug: str | None = None


@router.post("/skill-candidates/{cid}", auth=auth)
@require("manage_taxonomy")
def act_candidate(request, cid: int, data: CandidateAction):
    c = get_object_or_404(SkillCandidate, pk=cid)
    if data.action == "approve":
        if SkillAlias.objects.filter(alias_key=c.term.casefold()).exists():
            raise HttpError(400, "term already known as an alias")
        s = Skill()
        _save_skill(s, SkillIn(name=c.term, kind=data.kind, category_slug=data.category_slug))
        c.status, c.suggested_skill = "approved", s
    elif data.action == "merge":
        s = get_object_or_404(Skill, pk=data.skill_id)
        if not SkillAlias.objects.filter(alias_key=c.term.casefold()).exists():
            SkillAlias.objects.create(skill=s, alias=c.term)
        c.status, c.suggested_skill = "merged", s
    elif data.action == "reject":
        c.status = "rejected"
    else:
        raise HttpError(400, "action must be approve, merge or reject")
    c.save()
    if c.status in ("approved", "merged"):
        Job.objects.filter(nlp_status="done").update(nlp_status="stale")
    audit(request, f"skill_candidate.{data.action}", c, {"term": c.term})
    return {"ok": True}


@router.get("/categories", auth=auth)
def categories(request):
    return [{"id": c.id, "name": c.name, "slug": c.slug, "is_target": c.is_target, "active": c.active,
             "keywords": c.keywords, "title_keywords": c.title_keywords, "jobs": c.jobs.count(),
             "parent": c.parent.slug if c.parent else None} for c in Category.objects.order_by("-is_target", "name")]


class CategoryIn(Schema):
    name: str
    is_target: bool = False
    active: bool = True
    keywords: list[str] = []
    title_keywords: list[str] = []
    parent_slug: str | None = None


@router.post("/categories", auth=auth)
@require("manage_taxonomy")
def save_category(request, data: CategoryIn, slug: str | None = None):
    c = Category.objects.filter(slug=slug).first() if slug else Category()
    if c is None:
        raise HttpError(404, "not found")
    c.name, c.is_target, c.active = data.name.strip(), data.is_target, data.active
    c.keywords = [k.strip() for k in data.keywords if k.strip()]
    c.title_keywords = [k.strip() for k in data.title_keywords if k.strip()]
    c.slug = c.slug or slugify(data.name)
    c.parent = Category.objects.filter(slug=data.parent_slug).first() if data.parent_slug else None
    c.save()
    audit(request, "category.save", c, {"name": c.name, "is_target": c.is_target})
    return {"ok": True, "slug": c.slug}


@router.get("/qualifications", auth=auth)
def qualifications(request):
    return [{"id": q.id, "name": q.name, "kind": q.kind, "level": q.level, "aliases": q.aliases,
             "jobs": q.job_qualifications.count()} for q in Qualification.objects.order_by("kind", "name")]


# ------------------------------------------------------------- currency
@router.get("/currency-rates", auth=auth)
def rates(request):
    return [{"currency": r.currency, "rate_to_base": float(r.rate_to_base), "as_of": r.as_of.isoformat(),
             "source": r.source} for r in CurrencyRate.objects.order_by("currency")]


class RateIn(Schema):
    currency: str
    rate_to_base: float
    as_of: date


@router.post("/currency-rates", auth=auth)
@require("manage_settings")
def set_rate(request, data: RateIn):
    cur = data.currency.upper()
    if len(cur) != 3 or data.rate_to_base <= 0:
        raise HttpError(400, "currency must be ISO-4217 and rate positive")
    CurrencyRate.objects.update_or_create(currency=cur, defaults={"rate_to_base": data.rate_to_base, "as_of": data.as_of,
                                                                 "source": "user-entered"})
    audit(request, "currency_rate.set", object_type="CurrencyRate", object_id=cur, changes={"rate": data.rate_to_base})
    return {"ok": True}


@router.delete("/currency-rates/{cur}", auth=auth)
@require("manage_settings")
def del_rate(request, cur: str):
    CurrencyRate.objects.filter(currency=cur.upper()).delete()
    return {"ok": True}


# ------------------------------------------------------------- NLP control
class NLPRun(Schema):
    scope: str = "pending"  # pending | all | ids
    job_ids: list[int] = []


@router.post("/nlp/process", auth=auth)
@require("run_nlp")
def nlp_process(request, data: NLPRun):
    payload = {"job_ids": data.job_ids} if data.scope == "ids" else {"all": data.scope == "all"}
    t = enqueue("nlp.process_jobs", payload, user=request.user)
    audit(request, "nlp.process", changes={"scope": data.scope, "count": len(data.job_ids)})
    return {"task_id": t.id}


@router.post("/nlp/train-classifier", auth=auth)
@require("run_nlp")
def nlp_train(request):
    t = enqueue("nlp.train_classifier", {}, user=request.user)
    return {"task_id": t.id}


@router.get("/nlp/runs", auth=auth)
@require("run_nlp")
def nlp_runs(request, kind: str = "", page: int = 1, page_size: int = 20):
    qs = ProcessingRun.objects.all()
    if kind:
        qs = qs.filter(kind=kind)
    res = paginate(qs, page, page_size)
    res["items"] = [{"id": r.id, "kind": r.kind, "engine": r.engine, "model": r.model_name, "status": r.status,
                     "items_total": r.items_total, "items_ok": r.items_ok, "items_failed": r.items_failed,
                     "metrics": r.metrics, "params": r.params, "started_at": r.started_at.isoformat(),
                     "finished_at": r.finished_at.isoformat() if r.finished_at else None} for r in res["items"]]
    return res


@router.get("/nlp/annotation-sample", auth=auth)
@require("run_nlp")
def annotation_sample(request, n: int = 1, seed: int | None = None):
    """Random processed job without annotation (stratified sampling left to repeated draws)."""
    ids = list(Job.objects.filter(nlp_status="done", annotation__isnull=True).values_list("id", flat=True))
    if not ids:
        return {"items": [], "remaining": 0, "annotated": SkillAnnotation.objects.count()}
    rnd = random.Random(seed)
    pick = rnd.sample(ids, min(n, len(ids)))
    return {"items": pick, "remaining": len(ids), "annotated": SkillAnnotation.objects.count()}


class AnnotationIn(Schema):
    gold_skills: list[str]
    notes: str = ""


@router.put("/jobs/{jid}/annotation", auth=auth)
@require("run_nlp")
def save_annotation(request, jid: int, data: AnnotationIn):
    j = get_object_or_404(Job, pk=jid)
    valid = set(Skill.objects.filter(name__in=data.gold_skills).values_list("name", flat=True))
    unknown = sorted(set(data.gold_skills) - valid)
    if unknown:
        raise HttpError(400, f"unknown skills: {', '.join(unknown)} (add them to the taxonomy first)")
    SkillAnnotation.objects.update_or_create(job=j, defaults={"gold_skills": sorted(valid), "notes": data.notes,
                                                              "annotated_by": request.user})
    return {"ok": True, "annotated": SkillAnnotation.objects.count()}


@router.delete("/jobs/{jid}/annotation", auth=auth)
@require("run_nlp")
def delete_annotation(request, jid: int):
    SkillAnnotation.objects.filter(job_id=jid).delete()
    return {"ok": True}


@router.post("/nlp/evaluate", auth=auth)
@require("run_nlp")
def nlp_evaluate(request):
    from .evaluation import evaluate_annotations
    if not SkillAnnotation.objects.exists():
        raise HttpError(400, "no annotated jobs yet")
    return evaluate_annotations(user_id=request.user.id)
