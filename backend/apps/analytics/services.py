"""Analytics computed exclusively from stored job records. Every result carries its sample size."""
from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
from django.db.models import Count, DateField, Max, Min, Q
from django.db.models.functions import Cast, Coalesce

from ai_engine.analytics import stats
from jmi_shared import geo

from ..core.models import AppSettings
from ..imports.models import ImportBatch
from ..jobs.models import Category, CurrencyRate, Job, JobSkill, Salary


@dataclass
class Filters:
    category: str | None = None      # slug
    country: str | None = None       # alpha-2
    date_from: date | None = None
    date_to: date | None = None
    seniority: str | None = None
    remote_type: str | None = None
    source: int | None = None
    include_soft: bool = False

    @classmethod
    def from_params(cls, **kw):
        def d(v):
            return date.fromisoformat(v) if isinstance(v, str) and v else v
        return cls(category=kw.get("category") or None, country=(kw.get("country") or "").upper() or None,
                   date_from=d(kw.get("date_from")), date_to=d(kw.get("date_to")),
                   seniority=kw.get("seniority") or None, remote_type=kw.get("remote_type") or None,
                   source=kw.get("source") or None, include_soft=bool(kw.get("include_soft")))

    def as_dict(self):
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in self.__dict__.items() if v not in (None, False)}


def _eff_date():
    return Coalesce("posted_at", Cast("collected_at", DateField()))


def jobs_qs(f: Filters, apply_category: bool = True):
    qs = Job.objects.filter(duplicate_of__isnull=True).annotate(eff_date=_eff_date())
    if apply_category and f.category:
        qs = qs.filter(category__slug=f.category)
    if f.country:
        qs = qs.filter(location__country_code=f.country)
    if f.date_from:
        qs = qs.filter(eff_date__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(eff_date__lte=f.date_to)
    if f.seniority:
        qs = qs.filter(seniority=f.seniority)
    if f.remote_type:
        qs = qs.filter(location__remote_type=f.remote_type)
    if f.source:
        qs = qs.filter(source_id=f.source)
    return qs


def _skill_pairs(qs, f: Filters) -> pd.DataFrame:
    js = JobSkill.objects.filter(job__in=qs.values("id"))
    if not f.include_soft:
        js = js.exclude(skill__kind="soft")
    rows = list(js.values_list("job_id", "skill__name"))
    return pd.DataFrame(rows, columns=["job_id", "skill"])


def _jobs_dates(qs) -> pd.DataFrame:
    """Time-series analytics use real posting dates only (undated jobs are excluded and reported)."""
    return pd.DataFrame(list(qs.filter(posted_at__isnull=False).values_list("id", "posted_at")), columns=["job_id", "date"])


# ------------------------------------------------------------------ overview
def overview(f: Filters) -> dict:
    qs = jobs_qs(f)
    n = qs.count()
    last = ImportBatch.objects.filter(status="done").order_by("-finished_at").first()
    with_salary = qs.filter(salary__isnull=False).count()
    dated = qs.filter(posted_at__isnull=False).count()
    rng = qs.aggregate(first=Min("eff_date"), last=Max("eff_date"))
    return {
        "jobs": n,
        "companies": qs.exclude(company__isnull=True).values("company").distinct().count(),
        "distinct_skills": JobSkill.objects.filter(job__in=qs.values("id")).values("skill").distinct().count(),
        "with_salary": with_salary, "salary_coverage": round(100 * with_salary / n, 1) if n else 0,
        "with_posted_date": dated,
        "nlp_pending": qs.filter(nlp_status__in=["pending", "stale"]).count(),
        "nlp_failed": qs.filter(nlp_status="failed").count(),
        "uncategorized": qs.filter(category__isnull=True).count(),
        "date_range": [rng["first"].isoformat() if rng["first"] else None, rng["last"].isoformat() if rng["last"] else None],
        "last_import": {"id": last.id, "file": last.original_filename, "date": last.finished_at.isoformat(),
                        "rows": last.rows_imported} if last else None,
        "by_category": [{"category": r["category__name"] or "Uncategorized", "slug": r["category__slug"],
                         "jobs": r["c"]} for r in qs.values("category__name", "category__slug")
                        .annotate(c=Count("id")).order_by("-c")],
        "filters": f.as_dict(),
    }


# ------------------------------------------------------------------ skills
def top_skills(f: Filters, n: int = 10) -> dict:
    qs = jobs_qs(f)
    total = qs.count()
    js = JobSkill.objects.filter(job__in=qs.values("id"))
    if not f.include_soft:
        js = js.exclude(skill__kind="soft")
    rows = js.values("skill__name", "skill__kind").annotate(jobs=Count("job", distinct=True)).order_by("-jobs", "skill__name")[:n]
    items = [{"rank": i, "skill": r["skill__name"], "kind": r["skill__kind"], "jobs": r["jobs"],
              "share": round(100 * r["jobs"] / total, 2) if total else 0} for i, r in enumerate(rows, 1)]
    return {"total_jobs": total, "items": items, "filters": f.as_dict()}


def top_by_target_categories(f: Filters, n: int = 10) -> list[dict]:
    out = []
    for c in Category.objects.filter(is_target=True, active=True).order_by("name"):
        sub = Filters(**{**f.__dict__, "category": c.slug})
        out.append({"category": c.name, "slug": c.slug, **top_skills(sub, n)})
    return out


def skill_frequency(f: Filters, kind: str | None = None, limit: int = 200) -> dict:
    qs = jobs_qs(f)
    total = qs.count()
    js = JobSkill.objects.filter(job__in=qs.values("id"))
    if kind:
        js = js.filter(skill__kind=kind)
    elif not f.include_soft:
        js = js.exclude(skill__kind="soft")
    rows = js.values("skill__id", "skill__name", "skill__kind", "skill__category__name").annotate(
        jobs=Count("job", distinct=True),
        required=Count("job", filter=Q(is_required=True), distinct=True)).order_by("-jobs")[:limit]
    return {"total_jobs": total, "items": [{
        "id": r["skill__id"], "skill": r["skill__name"], "kind": r["skill__kind"],
        "category": r["skill__category__name"], "jobs": r["jobs"], "required_jobs": r["required"],
        "share": round(100 * r["jobs"] / total, 2) if total else 0} for r in rows]}


def trends(f: Filters, skills: list[str] | None = None, granularity: str = "month", top: int = 5) -> dict:
    qs = jobs_qs(f)
    if not skills:
        skills = [i["skill"] for i in top_skills(f, top)["items"]]
    freq = {"week": "W", "month": "MS", "quarter": "Q"}.get(granularity, "MS")
    res = stats.trend_table(_skill_pairs(qs, f), _jobs_dates(qs), freq=freq, skills=skills)
    res["granularity"] = granularity
    res["undated_jobs"] = qs.filter(posted_at__isnull=True).count()
    return res


def category_trend(f: Filters, granularity: str = "month") -> dict:
    qs = jobs_qs(f, apply_category=False)
    df = pd.DataFrame(list(qs.filter(posted_at__isnull=False).values_list("id", "posted_at", "category__name")),
                      columns=["job_id", "date", "category"])
    undated = qs.filter(posted_at__isnull=True).count()
    if df.empty:
        return {"periods": [], "series": {}, "undated_jobs": undated}
    df["category"] = df["category"].fillna("Uncategorized")
    code = {"week": "W", "month": "M", "quarter": "Q"}.get(granularity, "M")
    df["period"] = pd.to_datetime(df["date"]).dt.to_period(code).dt.start_time
    tab = df.pivot_table(index="period", columns="category", values="job_id", aggfunc="count", fill_value=0).sort_index()
    return {"periods": [p.date().isoformat() for p in tab.index],
            "series": {c: [int(v) for v in tab[c].values] for c in tab.columns}, "undated_jobs": undated}


def emerging(f: Filters, as_of: date | None = None) -> dict:
    qs = jobs_qs(f)
    jobs = _jobs_dates(qs)
    th = AppSettings.get().thresholds
    if as_of is None:
        as_of = jobs["date"].max() if not jobs.empty else date.today()
    res = stats.emerging(_skill_pairs(qs, f), jobs, pd.Timestamp(as_of), window_months=int(th["window_months"]),
                         min_support=int(th["min_support"]), min_delta_pp=float(th["min_delta_pp"]),
                         min_relative_growth=float(th["min_relative_growth"]))
    res["thresholds"] = th
    res["undated_jobs"] = qs.filter(posted_at__isnull=True).count()
    return res


def correlation(f: Filters, n: int = 15) -> dict:
    qs = jobs_qs(f)
    total = qs.count()
    skills = [i["skill"] for i in top_skills(f, n)["items"]]
    res = stats.cooccurrence(_skill_pairs(qs, f), skills, total)
    res["total_jobs"] = total
    return res


# ------------------------------------------------------------------ skill gap
def skill_gap(user_skills: list[dict], f: Filters, n: int = 20) -> dict:
    qs = jobs_qs(f)
    total = qs.count()
    demand = top_skills(f, n)["items"]
    have = {s["name"].casefold(): s.get("proficiency", 3) for s in user_skills}
    rows, weight_total, weight_have = [], 0.0, 0.0
    for d in demand:
        p = have.get(d["skill"].casefold())
        level = None
        if p is None:
            level = "HIGH" if d["share"] >= 30 else ("MEDIUM" if d["share"] >= 10 else "LOW")
        elif p <= 2:
            level = "IMPROVE"
        weight_total += d["share"]
        if p is not None:
            weight_have += d["share"] * min(1.0, p / 3)
        rows.append({**d, "has": p is not None, "proficiency": p, "gap": level})
    top10 = rows[:10]
    pairs = _skill_pairs(qs, f)
    related = stats.related_skills(pairs, [s["name"] for s in user_skills if s["name"]], total,
                                   min_support=max(2, total // 200), limit=10)
    return {"total_jobs": total, "items": rows, "top10_covered": sum(1 for r in top10 if r["has"]),
            "top10_size": len(top10),
            "weighted_coverage": round(100 * weight_have / weight_total, 1) if weight_total else None,
            "related": related, "filters": f.as_dict()}


# ------------------------------------------------------------------ salary & experience
def _rates() -> dict[str, float]:
    return {r.currency: float(r.rate_to_base) for r in CurrencyRate.objects.all()}


def _q(values, p):
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 2)


def salary(f: Filters, currency: str | None = None) -> dict:
    """Annualised salary stats. Converts to base currency only with user-entered rates."""
    qs = jobs_qs(f, apply_category=False)
    if f.category:
        qs = qs.filter(category__slug=f.category)
    base = AppSettings.get().base_currency
    rates = _rates()
    rows = list(Salary.objects.filter(job__in=qs.values("id")).exclude(annual_min__isnull=True, annual_max__isnull=True)
                .values("job_id", "annual_min", "annual_max", "currency", "job__category__name",
                        "job__exp_min_years", "job__seniority", "job__location__country_code"))
    currencies = {}
    for r in rows:
        currencies[r["currency"] or "?"] = currencies.get(r["currency"] or "?", 0) + 1
    target = currency or (base if rates else (max(currencies, key=currencies.get) if currencies else base))
    pts = []
    for r in rows:
        vals = [float(v) for v in (r["annual_min"], r["annual_max"]) if v is not None]
        mid = sum(vals) / len(vals)
        cur = r["currency"] or "?"
        if cur != target:
            if target == base and cur in rates:
                mid *= rates[cur]
            elif cur in rates and target in rates and rates[target]:
                mid = mid * rates[cur] / rates[target]
            else:
                continue
        pts.append({"job_id": r["job_id"], "value": round(mid, 2), "category": r["job__category__name"] or "Uncategorized",
                    "exp": float(r["job__exp_min_years"]) if r["job__exp_min_years"] is not None else None,
                    "seniority": r["job__seniority"], "country": r["job__location__country_code"] or ""})
    by_cat = {}
    for p in pts:
        by_cat.setdefault(p["category"], []).append(p["value"])
    by_sen = {}
    for p in pts:
        by_sen.setdefault(p["seniority"], []).append(p["value"])

    def summ(vals):
        return {"n": len(vals), "min": round(min(vals), 2), "q1": _q(vals, .25), "median": round(statistics.median(vals), 2),
                "q3": _q(vals, .75), "max": round(max(vals), 2), "mean": round(statistics.fmean(vals), 2)}
    return {"currency": target, "base_currency": base, "rates_available": sorted(rates), "currencies": currencies,
            "total_jobs": qs.count(), "jobs_with_salary": len(rows), "points_in_currency": len(pts),
            "by_category": {k: summ(v) for k, v in sorted(by_cat.items())},
            "by_seniority": {k: summ(v) for k, v in sorted(by_sen.items())},
            "values": {k: v for k, v in by_cat.items()},
            "scatter": [p for p in pts if p["exp"] is not None][:3000], "filters": f.as_dict()}


def experience(f: Filters) -> dict:
    qs = jobs_qs(f)
    vals = [float(v) for v in qs.exclude(exp_min_years__isnull=True).values_list("exp_min_years", flat=True)]
    buckets = {"0-1": 0, "2-3": 0, "4-5": 0, "6-8": 0, "9+": 0}
    for v in vals:
        k = "0-1" if v < 2 else "2-3" if v < 4 else "4-5" if v < 6 else "6-8" if v < 9 else "9+"
        buckets[k] += 1
    sen = list(qs.values("seniority").annotate(c=Count("id")).order_by("-c"))
    return {"total_jobs": qs.count(), "with_experience": len(vals),
            "median": statistics.median(vals) if vals else None, "buckets": buckets,
            "by_seniority": [{"seniority": r["seniority"], "jobs": r["c"]} for r in sen]}


# ------------------------------------------------------------------ locations
def locations(f: Filters, top_cities: int = 20) -> dict:
    qs = jobs_qs(f)
    total = qs.count()
    countries = [{"code": r["location__country_code"], "alpha3": geo.alpha3(r["location__country_code"]),
                  "name": geo.country_name(r["location__country_code"]), "jobs": r["c"]}
                 for r in qs.exclude(location__country_code="").exclude(location__isnull=True)
                 .values("location__country_code").annotate(c=Count("id")).order_by("-c")]
    cities = list(qs.exclude(location__city="").exclude(location__isnull=True)
                  .values("location__city", "location__country_code").annotate(c=Count("id")).order_by("-c")[:top_cities])
    out_c = []
    for c in cities:
        ids = qs.filter(location__city=c["location__city"], location__country_code=c["location__country_code"]).values("id")
        js = JobSkill.objects.filter(job__in=ids)
        if not f.include_soft:
            js = js.exclude(skill__kind="soft")
        top = js.values("skill__name").annotate(n=Count("job", distinct=True)).order_by("-n").first()
        out_c.append({"city": c["location__city"], "country": c["location__country_code"], "jobs": c["c"],
                      "top_skill": top["skill__name"] if top else None})
    remote = {r["location__remote_type"] or "unknown": r["c"] for r in
              qs.values("location__remote_type").annotate(c=Count("id"))}
    if None in remote:
        remote["unknown"] = remote.pop(None) + remote.get("unknown", 0)
    top_sk = [i["skill"] for i in top_skills(f, 10)["items"]]
    top_cc = [c["code"] for c in countries[:10]]
    heat = []
    if top_sk and top_cc:
        js = JobSkill.objects.filter(job__in=qs.filter(location__country_code__in=top_cc).values("id"),
                                     skill__name__in=top_sk).values("skill__name", "job__location__country_code") \
            .annotate(n=Count("job", distinct=True))
        cnt = {(r["skill__name"], r["job__location__country_code"]): r["n"] for r in js}
        totals = {c["code"]: c["jobs"] for c in countries[:10]}
        heat = [[round(100 * cnt.get((s, c), 0) / totals[c], 1) if totals[c] else 0 for c in top_cc] for s in top_sk]
    return {"total_jobs": total, "countries": countries, "cities": out_c, "remote": remote,
            "unknown_location": qs.filter(Q(location__isnull=True) | Q(location__country_code="")).count(),
            "heatmap": {"skills": top_sk, "countries": top_cc, "share": heat}}


# ------------------------------------------------------------------ snapshots
def compute_snapshots(granularity: str = "month") -> int:
    from .models import SkillTrendSnapshot
    qs = Job.objects.filter(duplicate_of__isnull=True, posted_at__isnull=False)
    jobs = pd.DataFrame(list(qs.values_list("id", "posted_at", "category_id")), columns=["job_id", "date", "category_id"])
    SkillTrendSnapshot.objects.filter(granularity=granularity).delete()
    if jobs.empty:
        return 0
    code = {"week": "W", "month": "M", "quarter": "Q"}[granularity]
    jobs["period"] = pd.to_datetime(jobs["date"]).dt.to_period(code).dt.start_time.dt.date
    pairs = pd.DataFrame(list(JobSkill.objects.values_list("job_id", "skill_id")), columns=["job_id", "skill_id"])
    m = pairs.merge(jobs, on="job_id")
    objs = []
    for cat_key, jsub, msub in [(None, jobs, m)] + [
            (cid, jobs[jobs["category_id"] == cid], m[m["category_id"] == cid]) for cid in jobs["category_id"].dropna().unique()]:
        totals = jsub.groupby("period")["job_id"].nunique()
        counts = msub.groupby(["skill_id", "period"])["job_id"].nunique()
        for (sid, period), c in counts.items():
            t = int(totals.get(period, 0))
            objs.append(SkillTrendSnapshot(skill_id=int(sid), category_id=int(cat_key) if cat_key is not None else None,
                                           granularity=granularity, period_start=period, country_code="",
                                           job_count=int(c), total_jobs=t, share=round(c / t, 5) if t else 0))
    SkillTrendSnapshot.objects.bulk_create(objs, batch_size=2000)
    return len(objs)
