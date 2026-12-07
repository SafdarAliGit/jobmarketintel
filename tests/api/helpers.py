"""Create small synthetic job sets directly through the ORM for analytics tests (test-only data)."""
from datetime import date, datetime, timezone

from backend.apps.jobs.models import Category, Company, Job, JobSkill, Location, Salary, Skill, Source


def make_jobs(specs):
    """specs: list of dicts {title, cat, skills, country, posted, salary:(min,max,cur), exp}"""
    src, _ = Source.objects.get_or_create(name="Test source")
    out = []
    for i, s in enumerate(specs):
        loc = None
        if s.get("country"):
            loc, _ = Location.objects.get_or_create(normalized_key=f"|{s.get('city','').lower()}|{s['country']}|unknown",
                                                    defaults={"country_code": s["country"], "city": s.get("city", "")})
        comp, _ = Company.objects.get_or_create(normalized_name=f"c{i % 3}", defaults={"name": f"Company {i % 3}"})
        j = Job.objects.create(title=s.get("title", f"Job {i}"), normalized_title=s.get("title", f"job {i}").lower(),
                               source=src, company=comp, location=loc,
                               category=Category.objects.get(slug=s["cat"]) if s.get("cat") else None,
                               posted_at=s.get("posted"), collected_at=datetime(2025, 6, 1, tzinfo=timezone.utc),
                               dedupe_hash=f"h{i}-{s.get('title','')}-{s.get('posted')}", nlp_status="done",
                               exp_min_years=s.get("exp"), seniority=s.get("seniority", "unknown"))
        for name in s.get("skills", []):
            JobSkill.objects.create(job=j, skill=Skill.objects.get(name=name), method="phrase")
        if s.get("salary"):
            lo, hi, cur = s["salary"]
            Salary.objects.create(job=j, min_amount=lo, max_amount=hi, currency=cur, period="year", annual_min=lo, annual_max=hi)
        out.append(j)
    return out
