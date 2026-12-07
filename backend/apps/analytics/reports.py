"""PDF (ReportLab) and CSV report generation — fully offline."""
from __future__ import annotations

import csv
import hashlib
import io
from datetime import datetime
from pathlib import Path

from django.utils import timezone

from jmi_shared.paths import get_paths
from jmi_shared.version import __version__

from ..jobs.models import Job
from . import services as S

REPORT_TYPES = ("top_skills", "trends", "emerging", "skill_gap", "salary", "location", "jobs")


def csv_safe(v) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def _filters(params) -> S.Filters:
    return S.Filters.from_params(**params.get("filters", {}))


def build_tables(report_type: str, params: dict, user=None) -> tuple[str, list[tuple[str, list[str], list[list]]], dict]:
    """Return (title, [(section, header, rows)], extra)."""
    f = _filters(params)
    extra = {}
    if report_type == "top_skills":
        sections = []
        if f.category:
            res = S.top_skills(f, int(params.get("n", 10)))
            sections.append((f"Top skills — {f.category} (n = {res['total_jobs']} jobs)", ["Rank", "Skill", "Jobs", "Share %"],
                             [[i["rank"], i["skill"], i["jobs"], i["share"]] for i in res["items"]]))
            extra["chart"] = res["items"]
        else:
            for c in S.top_by_target_categories(f, int(params.get("n", 10))):
                sections.append((f"Top skills — {c['category']} (n = {c['total_jobs']} jobs)",
                                 ["Rank", "Skill", "Jobs", "Share %"],
                                 [[i["rank"], i["skill"], i["jobs"], i["share"]] for i in c["items"]]))
            res = S.top_skills(f, int(params.get("n", 10)))
            extra["chart"] = res["items"]
            sections.insert(0, (f"Top skills — all categories (n = {res['total_jobs']} jobs)",
                                ["Rank", "Skill", "Jobs", "Share %"],
                                [[i["rank"], i["skill"], i["jobs"], i["share"]] for i in res["items"]]))
        return "Top demanded skills", sections, extra
    if report_type == "trends":
        res = S.trends(f, params.get("skills"), params.get("granularity", "month"))
        header = ["Period", "Jobs (n)"] + [f"{s} %" for s in res["series"]]
        rows = [[p, t] + [res["series"][s]["shares"][i] for s in res["series"]]
                for i, (p, t) in enumerate(zip(res["periods"], res["totals"]))]
        return "Skill demand trends", [("Share of jobs mentioning each skill per period", header, rows)], extra
    if report_type == "emerging":
        res = S.emerging(f)
        rows = [[i["skill"], i["previous_share"], i["recent_share"], i["delta_pp"], i["recent_jobs"]] for i in res["items"]]
        return "Emerging technologies", [(
            f"Recent {res.get('recent_period')} (n = {res['recent_n']}) vs previous {res.get('previous_period')} "
            f"(n = {res['previous_n']})", ["Skill", "Previous %", "Recent %", "Δ pp", "Recent jobs"], rows)], extra
    if report_type == "skill_gap":
        from ..accounts.models import StudentSkill, User
        uid = params.get("user_id") or (user.id if user else None)
        target = User.objects.get(pk=uid)
        skills = [{"name": s.skill.name, "proficiency": s.proficiency} for s in StudentSkill.objects.filter(user=target).select_related("skill")]
        skills += params.get("extra_skills", [])
        res = S.skill_gap(skills, f)
        rows = [[i["rank"], i["skill"], i["share"], "yes" if i["has"] else "no", i["proficiency"] or "", i["gap"] or ""]
                for i in res["items"]]
        rel = [[r["skill"], r["co_jobs"], r["lift"]] for r in res["related"]]
        extra["summary"] = (f"Student: {target.get_full_name() or target.username}. Coverage of top-10 demanded skills: "
                            f"{res['top10_covered']}/{res['top10_size']}. Weighted coverage: {res['weighted_coverage']}%.")
        return "Skill gap analysis", [
            (f"Market demand (n = {res['total_jobs']} jobs)", ["Rank", "Skill", "Demand %", "Has", "Proficiency", "Gap"], rows),
            ("Skills frequently co-required with yours", ["Skill", "Co-occurring jobs", "Lift"], rel)], extra
    if report_type == "salary":
        res = S.salary(f, params.get("currency"))
        rows = [[k, v["n"], v["min"], v["q1"], v["median"], v["q3"], v["max"]] for k, v in res["by_category"].items()]
        rows2 = [[k, v["n"], v["median"]] for k, v in res["by_seniority"].items()]
        extra["summary"] = (f"{res['jobs_with_salary']} of {res['total_jobs']} jobs include salary data; "
                            f"{res['points_in_currency']} are expressed in or convertible to {res['currency']} (annualised).")
        return f"Salary analysis ({res['currency']}, annual)", [
            ("By category", ["Category", "n", "Min", "Q1", "Median", "Q3", "Max"], rows),
            ("By seniority", ["Seniority", "n", "Median"], rows2)], extra
    if report_type == "location":
        res = S.locations(f)
        return "Location analytics", [
            (f"Jobs by country (n = {res['total_jobs']}; unknown location: {res['unknown_location']})",
             ["Country", "Jobs"], [[c["name"] or c["code"], c["jobs"]] for c in res["countries"][:30]]),
            ("Top cities", ["City", "Country", "Jobs", "Top skill"],
             [[c["city"], c["country"], c["jobs"], c["top_skill"] or ""] for c in res["cities"]]),
            ("Work arrangement", ["Type", "Jobs"], [[k, v] for k, v in res["remote"].items()])], extra
    if report_type == "jobs":
        qs = S.jobs_qs(f).select_related("company", "location", "category", "source").prefetch_related("job_skills__skill")[:50000]
        rows = [[j.id, j.title, j.company.name if j.company else "", j.location.label() if j.location else "",
                 j.category.name if j.category else "", j.seniority, j.posted_at or "", j.employment_type,
                 "; ".join(js.skill.name for js in j.job_skills.all()), j.url] for j in qs]
        return "Job export", [("Jobs", ["ID", "Title", "Company", "Location", "Category", "Seniority", "Posted",
                                        "Employment", "Skills", "URL"], rows)], extra
    raise ValueError(f"unknown report type {report_type}")


def write_csv(path: Path, sections) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        for i, (title, header, rows) in enumerate(sections):
            if len(sections) > 1:
                if i:
                    w.writerow([])
                w.writerow([csv_safe(title)])
            w.writerow([csv_safe(h) for h in header])
            for r in rows:
                w.writerow([csv_safe(c) for c in r])


def write_pdf(path: Path, title: str, sections, extra: dict, filters: dict) -> None:
    from reportlab.graphics.charts.barcharts import HorizontalBarChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    wide = any(len(h) > 6 for _, h, _ in sections)
    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4) if wide else A4, title=title,
                            leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    st = getSampleStyleSheet()
    small = st["BodyText"].clone("small", fontSize=8, leading=10)
    story = [Paragraph(escape(title), st["Title"]),
             Paragraph(f"Generated {timezone.localtime():%Y-%m-%d %H:%M} · JMI {__version__} · "
                       f"Filters: {escape(str(filters) if filters else 'none')}", small),
             Paragraph("All figures are computed from the job records stored in this installation.", small),
             Spacer(1, 10)]
    if extra.get("summary"):
        story += [Paragraph(escape(extra["summary"]), st["BodyText"]), Spacer(1, 8)]
    chart = extra.get("chart")
    if chart:
        d = Drawing(460, 22 * len(chart) + 30)
        bc = HorizontalBarChart()
        bc.x, bc.y, bc.width, bc.height = 120, 15, 320, 22 * len(chart)
        bc.data = [[i["share"] for i in reversed(chart)]]
        bc.categoryAxis.categoryNames = [i["skill"][:24] for i in reversed(chart)]
        bc.valueAxis.valueMin = 0
        bc.bars[0].fillColor = colors.HexColor("#2563eb")
        bc.categoryAxis.labels.fontSize = 8
        bc.valueAxis.labels.fontSize = 7
        d.add(bc)
        story += [Paragraph("Share of jobs (%)", st["Heading4"]), d, Spacer(1, 8)]
    for sec_title, header, rows in sections:
        story.append(Paragraph(escape(sec_title), st["Heading3"]))
        if not rows:
            story += [Paragraph("No data for this selection.", st["Italic"]), Spacer(1, 8)]
            continue
        data = [[Paragraph(escape(str(h)), small) for h in header]] + \
               [[Paragraph(escape(str(c))[:300], small) for c in r] for r in rows[:2000]]
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#94a3b8")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")])]))
        story += [t, Spacer(1, 12)]
    doc.build(story)


def generate(report) -> Path:
    title, sections, extra = build_tables(report.report_type, report.params, report.created_by)
    out_dir = get_paths().reports / datetime.now().strftime("%Y-%m")
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"jmi-{report.report_type}-{report.id}.{report.kind}"
    if report.kind == "csv":
        write_csv(path, sections)
    else:
        write_pdf(path, title, sections, extra, report.params.get("filters", {}))
    report.file_path = str(path)
    report.file_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    report.status = "done"
    report.save()
    return path
