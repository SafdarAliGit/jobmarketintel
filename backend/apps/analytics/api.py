from django.http import FileResponse
from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError

from ..accounts.models import StudentSkill, User
from ..accounts.rbac import can_view_student, has_perm
from ..core.api_utils import auth, paginate, require
from ..core.audit import audit
from ..core.tasks import enqueue
from . import services as S
from .models import Report
from .reports import REPORT_TYPES

router = Router(tags=["analytics & reports"])


def F(category="", country="", date_from="", date_to="", seniority="", remote_type="", source=None, include_soft=False):
    try:
        return S.Filters.from_params(category=category, country=country, date_from=date_from, date_to=date_to,
                                     seniority=seniority, remote_type=remote_type, source=source,
                                     include_soft=include_soft)
    except ValueError as exc:
        raise HttpError(400, f"invalid filter: {exc}") from exc


@router.get("/analytics/overview", auth=auth)
@require("view_analytics")
def overview(request, category: str = "", country: str = "", date_from: str = "", date_to: str = "",
             seniority: str = "", remote_type: str = "", source: int | None = None):
    return S.overview(F(category, country, date_from, date_to, seniority, remote_type, source))


@router.get("/analytics/top-skills", auth=auth)
@require("view_analytics")
def top_skills(request, n: int = 10, category: str = "", country: str = "", date_from: str = "", date_to: str = "",
               seniority: str = "", remote_type: str = "", source: int | None = None, include_soft: bool = False):
    return S.top_skills(F(category, country, date_from, date_to, seniority, remote_type, source, include_soft), min(n, 100))


@router.get("/analytics/top-skills-by-category", auth=auth)
@require("view_analytics")
def top_by_cat(request, n: int = 10, country: str = "", date_from: str = "", date_to: str = "",
               include_soft: bool = False):
    return S.top_by_target_categories(F("", country, date_from, date_to, include_soft=include_soft), min(n, 50))


@router.get("/analytics/skill-frequency", auth=auth)
@require("view_analytics")
def frequency(request, kind: str = "", category: str = "", country: str = "", date_from: str = "", date_to: str = "",
              include_soft: bool = False):
    return S.skill_frequency(F(category, country, date_from, date_to, include_soft=include_soft), kind or None)


@router.get("/analytics/trends", auth=auth)
@require("view_analytics")
def trends(request, skills: str = "", granularity: str = "month", top: int = 5, category: str = "", country: str = "",
           date_from: str = "", date_to: str = "", include_soft: bool = False):
    sk = [s for s in skills.split(",") if s] or None
    return S.trends(F(category, country, date_from, date_to, include_soft=include_soft), sk, granularity, min(top, 15))


@router.get("/analytics/category-trend", auth=auth)
@require("view_analytics")
def category_trend(request, granularity: str = "month", country: str = "", date_from: str = "", date_to: str = ""):
    return S.category_trend(F("", country, date_from, date_to), granularity)


@router.get("/analytics/emerging", auth=auth)
@require("view_analytics")
def emerging(request, category: str = "", country: str = "", include_soft: bool = False):
    return S.emerging(F(category, country, include_soft=include_soft))


@router.get("/analytics/correlation", auth=auth)
@require("view_analytics")
def correlation(request, n: int = 15, category: str = "", country: str = "", date_from: str = "", date_to: str = ""):
    return S.correlation(F(category, country, date_from, date_to), min(n, 30))


@router.get("/analytics/salary", auth=auth)
@require("view_analytics")
def salary(request, currency: str = "", category: str = "", country: str = "", date_from: str = "", date_to: str = "",
           seniority: str = ""):
    return S.salary(F(category, country, date_from, date_to, seniority), currency.upper() or None)


@router.get("/analytics/experience", auth=auth)
@require("view_analytics")
def experience(request, category: str = "", country: str = "", date_from: str = "", date_to: str = ""):
    return S.experience(F(category, country, date_from, date_to))


@router.get("/analytics/locations", auth=auth)
@require("view_analytics")
def locations(request, category: str = "", date_from: str = "", date_to: str = "", remote_type: str = "",
              include_soft: bool = False):
    return S.locations(F(category, "", date_from, date_to, "", remote_type, include_soft=include_soft))


class GapIn(Schema):
    user_id: int | None = None
    extra_skills: list[dict] = []
    category: str = ""
    country: str = ""
    seniority: str = ""
    date_from: str = ""
    date_to: str = ""
    n: int = 20


@router.post("/analytics/skill-gap", auth=auth)
def skill_gap(request, data: GapIn):
    target = request.user if not data.user_id else get_object_or_404(User, pk=data.user_id)
    if not can_view_student(request.user, target):
        raise HttpError(403, "you may not analyse this student")
    skills = [{"name": s.skill.name, "proficiency": s.proficiency}
              for s in StudentSkill.objects.filter(user=target).select_related("skill")]
    skills += [{"name": str(s.get("name", ""))[:120], "proficiency": int(s.get("proficiency", 3))} for s in data.extra_skills]
    res = S.skill_gap(skills, F(data.category, data.country, data.date_from, data.date_to, data.seniority), min(data.n, 50))
    res["student"] = {"id": target.id, "username": target.username, "name": target.get_full_name()}
    res["student_skills"] = skills
    return res


# ------------------------------------------------------------- reports
class ReportIn(Schema):
    report_type: str
    kind: str = "pdf"
    filters: dict = {}
    params: dict = {}


@router.post("/reports", auth=auth)
@require("generate_reports")
def create_report(request, data: ReportIn):
    if data.report_type not in REPORT_TYPES:
        raise HttpError(400, f"report_type must be one of {REPORT_TYPES}")
    if data.kind not in ("pdf", "csv"):
        raise HttpError(400, "kind must be pdf or csv")
    u = request.user
    if not has_perm(u, "view_analytics") and data.report_type != "skill_gap":
        raise HttpError(403, "you may only generate your own skill-gap report")
    if data.report_type == "skill_gap":
        uid = data.params.get("user_id") or u.id
        target = get_object_or_404(User, pk=uid)
        if not can_view_student(u, target):
            raise HttpError(403, "you may not report on this student")
        data.params["user_id"] = target.id
    r = Report.objects.create(kind=data.kind, report_type=data.report_type,
                              params={"filters": data.filters, **data.params}, created_by=u)
    t = enqueue("reports.generate", {"report_id": r.id}, user=u, priority=4, max_attempts=1)
    audit(request, "report.create", r, {"type": r.report_type, "kind": r.kind})
    return {"id": r.id, "task_id": t.id, "status": Report.objects.get(pk=r.pk).status}


def report_dict(r: Report):
    return {"id": r.id, "kind": r.kind, "report_type": r.report_type, "params": r.params, "status": r.status,
            "error": r.error[:500], "created_by": r.created_by.username if r.created_by else None,
            "created_at": r.created_at.isoformat(), "has_file": bool(r.file_path)}


@router.get("/reports", auth=auth)
@require("generate_reports")
def list_reports(request, page: int = 1, page_size: int = 25):
    qs = Report.objects.select_related("created_by")
    if not has_perm(request.user, "manage_settings"):
        qs = qs.filter(created_by=request.user)
    res = paginate(qs, page, page_size)
    res["items"] = [report_dict(r) for r in res["items"]]
    return res


@router.get("/reports/{rid}/download", auth=auth)
@require("generate_reports")
def download(request, rid: int):
    r = get_object_or_404(Report, pk=rid)
    if r.created_by_id != request.user.id and not has_perm(request.user, "manage_settings"):
        raise HttpError(403, "permission denied")
    if not r.file_path:
        raise HttpError(404, "report not ready")
    ctype = "application/pdf" if r.kind == "pdf" else "text/csv"
    return FileResponse(open(r.file_path, "rb"), as_attachment=True, content_type=ctype,
                        filename=f"jmi-{r.report_type}-{r.id}.{r.kind}")


@router.delete("/reports/{rid}", auth=auth)
@require("generate_reports")
def delete_report(request, rid: int):
    import os
    r = get_object_or_404(Report, pk=rid)
    if r.created_by_id != request.user.id and not has_perm(request.user, "manage_settings"):
        raise HttpError(403, "permission denied")
    if r.file_path and os.path.exists(r.file_path):
        os.remove(r.file_path)
    r.delete()
    return {"ok": True}
