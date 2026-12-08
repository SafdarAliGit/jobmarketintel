import json
import os

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from backend.apps.jobs.models import Job, JobSkill, Salary

from ..conftest import FIXTURES

pytestmark = pytest.mark.django_db

CMAP = {"title": "Job Title", "company": "Employer", "city": "City", "country": "Country", "posted_at": "Date Posted",
        "description": "Details", "skills_raw": {"column": "Tags", "transforms": ["split:,"]}, "salary_raw": "Pay"}


def upload(client, name="jobs_semicolon.csv"):
    with open(os.path.join(FIXTURES, name), "rb") as fh:
        f = SimpleUploadedFile(name, fh.read())
    r = client.post("/api/v1/imports/upload", {"file": f})
    assert r.status_code == 200, r.content
    return r.json()


def test_full_import_flow(admin_client):
    prev = upload(admin_client)
    assert prev["rows_total"] == 7 and prev["suggested_mapping"]["title"] == "Job Title"
    bid = prev["batch_id"]
    v = admin_client.post(f"/api/v1/imports/{bid}/validate", json.dumps({"column_map": CMAP, "required_fields": ["title"]}),
                          content_type="application/json").json()
    assert v["rows_total"] == 7 and v["valid"] == 5 and v["errors"] == 1 and v["duplicates"] == 1
    r = admin_client.post(f"/api/v1/imports/{bid}/commit", json.dumps({"column_map": CMAP, "save_as": "Test preset"}),
                          content_type="application/json")
    assert r.status_code == 200
    d = admin_client.get(f"/api/v1/imports/{bid}").json()
    assert d["status"] == "done", d
    assert d["rows_imported"] == 5 and d["rows_error"] == 1 and d["rows_duplicate"] == 1
    assert Job.objects.count() == 5
    assert Job.objects.filter(nlp_status="done").count() == 5
    ml = Job.objects.get(title="Machine Learning Engineer")
    sk = set(JobSkill.objects.filter(job=ml).values_list("skill__name", flat=True))
    assert {"Python", "PyTorch", "Docker", "Amazon Web Services", "MLOps", "Kubernetes"} <= sk
    assert ml.location.country_code == "DE" and ml.category.slug == "machine-learning"
    assert float(ml.exp_min_years) == 3
    sal = Salary.objects.get(job=ml)
    assert float(sal.annual_min) == 70000 and sal.currency == "EUR"
    pk = Job.objects.get(title="AI Engineer")
    assert pk.salary.currency == "PKR" and pk.category.slug == "ai"
    assert Job.objects.get(title="Cloud Engineer").location.country_code == "US"
    # error report
    csv = admin_client.get(f"/api/v1/imports/{bid}/errors.csv")
    assert b"mandatory field" in csv.content
    # re-import the same file: everything is a duplicate
    prev2 = upload(admin_client)
    assert prev2["previously_imported"]
    v2 = admin_client.post(f"/api/v1/imports/{prev2['batch_id']}/validate", json.dumps({"column_map": CMAP}),
                           content_type="application/json").json()
    assert v2["valid"] == 0 and v2["duplicates"] == 6
    # mapping preset was saved and can be reused
    presets = admin_client.get("/api/v1/import-mappings").json()
    assert presets[0]["name"] == "Test preset"
    # FTS search
    res = admin_client.get("/api/v1/jobs?q=LangChain").json()
    assert res["total"] == 1 and res["items"][0]["title"] == "AI Engineer"
    # delete batch removes its jobs
    assert admin_client.delete(f"/api/v1/imports/{bid}").json()["jobs_deleted"] == 5
    assert Job.objects.count() == 0


def test_json_import(admin_client):
    prev = upload(admin_client, "jobs_nested.json")
    cmap = {"title": "position", "company": "company.name", "location_raw": "location", "posted_at": "published",
            "description": {"column": "description", "transforms": ["strip_html"]}, "external_id": "id",
            "skills_raw": "skills"}
    admin_client.post(f"/api/v1/imports/{prev['batch_id']}/commit", json.dumps({"column_map": cmap}),
                      content_type="application/json")
    j = Job.objects.get(external_id="a-1")
    assert j.location.country_code == "NL" and j.seniority == "senior"
    assert {"Apache Spark", "Apache Airflow", "Snowflake", "dbt"} <= set(j.job_skills.values_list("skill__name", flat=True))
    assert Job.objects.get(external_id="a-2").location.remote_type == "remote"


def test_upload_rejects_bad_files(admin_client):
    r = admin_client.post("/api/v1/imports/upload", {"file": SimpleUploadedFile("x.exe", b"MZ....")})
    assert r.status_code == 400
    r = admin_client.post("/api/v1/imports/upload", {"file": SimpleUploadedFile("x.xlsx", b"not excel")})
    assert r.status_code == 400


def test_import_disabled_setting(admin_client):
    from backend.apps.core.models import AppSettings
    s = AppSettings.get()
    s.file_import_enabled = False
    s.save()
    r = admin_client.post("/api/v1/imports/upload", {"file": SimpleUploadedFile("a.csv", b"title\nx\n")})
    assert r.status_code == 403


def test_retried_import_processes_jobs_left_by_crashed_attempt(admin_client):
    """A worker crash after inserting rows but before NLP must not strand them as pending on retry."""
    from backend.apps.imports.models import ImportBatch
    from backend.apps.imports.tasks import import_task

    prev = upload(admin_client)
    bid = prev["batch_id"]
    admin_client.post(f"/api/v1/imports/{bid}/commit", json.dumps({"column_map": CMAP}), content_type="application/json")
    # Simulate the state an interrupted first attempt leaves behind: rows inserted, NLP never finished.
    Job.objects.filter(import_batch_id=bid).update(nlp_status="pending")
    ImportBatch.objects.filter(pk=bid).update(status="importing")

    class Ctx:
        def progress(self, *a):
            pass

    res = import_task({"batch_id": bid}, Ctx())
    b = ImportBatch.objects.get(pk=bid)
    assert b.status == "done" and b.rows_imported == 5 and res["imported"] == 5
    assert Job.objects.filter(import_batch_id=bid, nlp_status="done").count() == 5
