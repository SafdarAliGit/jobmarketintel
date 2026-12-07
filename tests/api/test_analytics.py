import json
from datetime import date

import pytest
from django.db import connection

from backend.apps.analytics import services as S
from backend.apps.analytics.models import Report, SkillTrendSnapshot

from .helpers import make_jobs

pytestmark = pytest.mark.django_db


def dataset():
    specs = []
    for m in range(1, 13):  # 12 months, 2024
        specs.append({"cat": "machine-learning", "skills": ["Python", "PyTorch"] + (["Docker"] if m > 6 else []),
                      "country": "DE", "city": "Berlin", "posted": date(2024, m, 10), "salary": (60000, 80000, "EUR"), "exp": 3})
        specs.append({"cat": "data-science", "skills": ["Python", "SQL"] + (["Large Language Models"] if m > 6 else []),
                      "country": "GB", "city": "London", "posted": date(2024, m, 15), "salary": (50000, 60000, "GBP"), "exp": 1})
        specs.append({"cat": "cloud-computing", "skills": ["Kubernetes", "Terraform", "Communication"],
                      "country": "US", "posted": date(2024, m, 20), "exp": 6, "seniority": "senior"})
    return make_jobs(specs)


def test_empty_database_returns_empty_not_fake():
    assert S.overview(S.Filters())["jobs"] == 0
    assert S.top_skills(S.Filters())["items"] == []
    assert S.trends(S.Filters())["periods"] == []
    assert S.salary(S.Filters())["by_category"] == {}


def test_top_skills_match_sql_ground_truth():
    dataset()
    res = S.top_skills(S.Filters(), 10)
    with connection.cursor() as c:
        c.execute("""SELECT s.name, COUNT(DISTINCT js.job_id) FROM jobs_jobskill js JOIN jobs_skill s ON s.id = js.skill_id
                     WHERE s.kind != 'soft' GROUP BY s.name ORDER BY 2 DESC, s.name""")
        truth = c.fetchall()
    assert [(i["skill"], i["jobs"]) for i in res["items"]] == truth[:10]
    assert res["total_jobs"] == 36
    py = next(i for i in res["items"] if i["skill"] == "Python")
    assert py["jobs"] == 24 and py["share"] == round(100 * 24 / 36, 2)
    assert "Communication" not in [i["skill"] for i in res["items"]]
    assert "Communication" in [i["skill"] for i in S.top_skills(S.Filters(include_soft=True))["items"]]


def test_filters_and_by_category():
    dataset()
    ml = S.top_skills(S.Filters(category="machine-learning"))
    assert ml["total_jobs"] == 12 and ml["items"][0]["skill"] in ("Python", "PyTorch")
    de = S.top_skills(S.Filters(country="DE"))
    assert de["total_jobs"] == 12
    h1 = S.top_skills(S.Filters(date_from=date(2024, 1, 1), date_to=date(2024, 6, 30)))
    assert h1["total_jobs"] == 18
    by = {c["slug"]: c for c in S.top_by_target_categories(S.Filters())}
    assert set(by) == {"ai", "machine-learning", "data-science", "cloud-computing"}
    assert by["ai"]["total_jobs"] == 0 and by["cloud-computing"]["items"][0]["jobs"] == 12


def test_trends_and_emerging():
    dataset()
    t = S.trends(S.Filters(category="machine-learning"), ["Docker"])
    assert len(t["periods"]) == 12 and t["series"]["Docker"]["counts"] == [0] * 6 + [1] * 6
    from backend.apps.core.models import AppSettings
    s = AppSettings.get()
    s.emerging_thresholds = {"min_support": 3, "window_months": 6}
    s.save()
    e = S.emerging(S.Filters())
    names = [i["skill"] for i in e["items"]]
    assert "Docker" in names and "Large Language Models" in names and "Python" not in names
    assert e["recent_n"] == 18 and e["previous_n"] == 18


def test_correlation_and_skill_gap():
    dataset()
    c = S.correlation(S.Filters(), 5)
    i, j = c["skills"].index("Python"), c["skills"].index("PyTorch")
    assert c["counts"][i][j] == 12
    gap = S.skill_gap([{"name": "Python", "proficiency": 4}], S.Filters(category="machine-learning"))
    rows = {r["skill"]: r for r in gap["items"]}
    assert rows["Python"]["has"] and rows["PyTorch"]["gap"] == "HIGH" and rows["Docker"]["gap"] == "HIGH"
    assert gap["top10_covered"] == 1


def test_salary_without_rates_groups_by_currency():
    dataset()
    sal = S.salary(S.Filters())
    assert sal["currencies"] == {"EUR": 12, "GBP": 12}
    assert sal["points_in_currency"] == 12  # only the dominant currency, no silent conversion
    from backend.apps.jobs.models import CurrencyRate
    CurrencyRate.objects.create(currency="EUR", rate_to_base=1.1, as_of=date(2025, 1, 1))
    CurrencyRate.objects.create(currency="GBP", rate_to_base=1.3, as_of=date(2025, 1, 1))
    sal2 = S.salary(S.Filters())
    assert sal2["currency"] == "USD" and sal2["points_in_currency"] == 24
    assert sal2["by_category"]["Machine Learning"]["median"] == round(70000 * 1.1, 2)


def test_locations_and_experience():
    dataset()
    loc = S.locations(S.Filters())
    assert {c["code"]: c["jobs"] for c in loc["countries"]} == {"DE": 12, "GB": 12, "US": 12}
    assert loc["countries"][0]["alpha3"] in ("DEU", "GBR", "USA")
    exp = S.experience(S.Filters())
    assert exp["with_experience"] == 36 and exp["buckets"]["6-8"] == 12


def test_snapshots():
    dataset()
    n = S.compute_snapshots()
    assert n > 0
    s = SkillTrendSnapshot.objects.get(skill__name="Docker", category=None, period_start=date(2024, 7, 1))
    assert s.job_count == 1 and s.total_jobs == 3


def test_api_endpoints(admin_client):
    dataset()
    for url in ["/api/v1/analytics/overview", "/api/v1/analytics/top-skills?category=ai",
                "/api/v1/analytics/top-skills-by-category", "/api/v1/analytics/trends?granularity=quarter",
                "/api/v1/analytics/category-trend", "/api/v1/analytics/emerging", "/api/v1/analytics/correlation",
                "/api/v1/analytics/salary", "/api/v1/analytics/experience", "/api/v1/analytics/locations",
                "/api/v1/analytics/skill-frequency", "/api/v1/meta/filters", "/api/v1/skills?q=py"]:
        r = admin_client.get(url)
        assert r.status_code == 200, (url, r.content[:300])
    assert admin_client.get("/api/v1/analytics/overview?date_from=bad").status_code == 400


@pytest.mark.parametrize("rtype", ["top_skills", "trends", "emerging", "salary", "location", "jobs", "skill_gap"])
@pytest.mark.parametrize("kind", ["pdf", "csv"])
def test_reports(admin_client, rtype, kind):
    dataset()
    r = admin_client.post("/api/v1/reports", json.dumps({"report_type": rtype, "kind": kind}),
                          content_type="application/json")
    assert r.status_code == 200, r.content
    rep = Report.objects.get(pk=r.json()["id"])
    assert rep.status == "done", rep.error
    resp = admin_client.get(f"/api/v1/reports/{rep.id}/download")
    body = b"".join(resp.streaming_content)
    assert body.startswith(b"%PDF") if kind == "pdf" else len(body) > 10


def test_csv_formula_injection_escaped():
    from backend.apps.analytics.reports import csv_safe
    assert csv_safe("=HYPERLINK(1)") == "'=HYPERLINK(1)" and csv_safe("ok") == "ok"


def test_undated_jobs_excluded_from_trends():
    dataset()
    make_jobs([{"title": "Undated", "cat": "machine-learning", "skills": ["Docker"], "country": "DE"}])
    t = S.trends(S.Filters(category="machine-learning"), ["Docker"])
    assert t["undated_jobs"] == 1 and len(t["periods"]) == 12  # no fake period from the import date
    assert S.top_skills(S.Filters(category="machine-learning"))["total_jobs"] == 13  # still counted in totals
