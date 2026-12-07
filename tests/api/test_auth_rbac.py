import json

import pytest
from django.test import Client

from ..conftest import make_user

pytestmark = pytest.mark.django_db


def test_health_public(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json()["db"] is True


def test_login_logout_me(client, admin_user):
    r = client.post("/api/v1/auth/login", json.dumps({"username": "admin1", "password": "Str0ng-pass!"}),
                    content_type="application/json")
    assert r.status_code == 200 and r.json()["role"] == "admin"
    assert client.get("/api/v1/auth/me").json()["username"] == "admin1"
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_bad_login_and_lockout(client, admin_user):
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json.dumps({"username": "admin1", "password": "wrong"}),
                        content_type="application/json")
        assert r.status_code == 401
    r = client.post("/api/v1/auth/login", json.dumps({"username": "admin1", "password": "Str0ng-pass!"}),
                    content_type="application/json")
    assert r.status_code == 429
    from backend.apps.core.models import AuditLog
    assert AuditLog.objects.filter(action="auth.login_failed").count() == 5
    from backend.apps.accounts import api
    api._ip_failures.clear()


def test_csrf_enforced(admin_user):
    c = Client(enforce_csrf_checks=True)
    r = c.post("/api/v1/auth/login", json.dumps({"username": "admin1", "password": "Str0ng-pass!"}),
               content_type="application/json")
    assert r.status_code == 403
    token = c.get("/api/v1/auth/csrf").json()["csrftoken"]
    r = c.post("/api/v1/auth/login", json.dumps({"username": "admin1", "password": "Str0ng-pass!"}),
               content_type="application/json", HTTP_X_CSRFTOKEN=token)
    assert r.status_code == 200
    token = c.cookies["jmi_csrftoken"].value
    assert c.put("/api/v1/settings", json.dumps({"base_currency": "EUR"}), content_type="application/json").status_code == 403
    assert c.put("/api/v1/settings", json.dumps({"base_currency": "EUR"}), content_type="application/json",
                 HTTP_X_CSRFTOKEN=token).status_code == 200


@pytest.mark.parametrize("method,url,body,student_ok", [
    ("get", "/api/v1/analytics/overview", None, True),
    ("get", "/api/v1/jobs", None, True),
    ("get", "/api/v1/settings", None, True),
    ("put", "/api/v1/settings", {"base_currency": "EUR"}, False),
    ("get", "/api/v1/imports", None, False),
    ("get", "/api/v1/audit", None, False),
    ("get", "/api/v1/online/ai-providers", None, False),
    ("post", "/api/v1/nlp/process", {"scope": "pending"}, False),
    ("get", "/api/v1/backups", None, False),
    ("post", "/api/v1/users", {"username": "x", "role": "student", "password": "Abcdef-123!"}, False),
])
def test_rbac_matrix(admin_client, student_client, method, url, body, student_ok):
    kw = {"content_type": "application/json"}
    data = json.dumps(body) if body is not None else None
    ra = getattr(admin_client, method)(url, data, **kw) if data else getattr(admin_client, method)(url)
    rs = getattr(student_client, method)(url, data, **kw) if data else getattr(student_client, method)(url)
    assert ra.status_code in (200, 201), (url, ra.content)
    assert (rs.status_code == 200) == student_ok, (url, rs.status_code)
    if not student_ok:
        assert rs.status_code == 403


def test_unauthenticated_denied(client):
    assert client.get("/api/v1/jobs").status_code == 401


def test_student_skill_gap_scope(db):
    from backend.apps.accounts.models import Organization
    org = Organization.objects.create(name="Uni A")
    s1 = make_user("s1", "student", org)
    s2 = make_user("s2", "student", org)
    uni = make_user("uni", "university", org)
    couns = make_user("couns", "counselor")
    s2.counselors.add(couns)
    c = Client()
    c.force_login(s1)
    assert c.post("/api/v1/analytics/skill-gap", json.dumps({"user_id": s2.id}), content_type="application/json").status_code == 403
    assert c.post("/api/v1/analytics/skill-gap", json.dumps({}), content_type="application/json").status_code == 200
    c.force_login(uni)
    assert c.post("/api/v1/analytics/skill-gap", json.dumps({"user_id": s2.id}), content_type="application/json").status_code == 200
    c.force_login(couns)
    assert c.post("/api/v1/analytics/skill-gap", json.dumps({"user_id": s2.id}), content_type="application/json").status_code == 200
    assert c.post("/api/v1/analytics/skill-gap", json.dumps({"user_id": s1.id}), content_type="application/json").status_code == 403


def test_admin_cannot_demote_self(admin_client, admin_user):
    r = admin_client.put(f"/api/v1/users/{admin_user.id}", json.dumps({"username": "admin1", "role": "student"}),
                         content_type="application/json")
    assert r.status_code == 400


def test_user_crud_and_audit(admin_client):
    r = admin_client.post("/api/v1/users", json.dumps({"username": "newbie", "role": "counselor",
                                                       "password": "Very-secure-99"}), content_type="application/json")
    assert r.status_code == 200
    from backend.apps.core.models import AuditLog
    log = AuditLog.objects.filter(action="user.create").first()
    assert log and "password" not in json.dumps(log.changes)
    weak = admin_client.post("/api/v1/users", json.dumps({"username": "weak", "role": "student", "password": "123"}),
                             content_type="application/json")
    assert weak.status_code == 400


def test_api_docs_staff_only(client, admin_user, student_user):
    r = client.get("/api/v1/docs")
    assert r.status_code == 302 and r["Location"] == "/?next=/api/v1/docs"
    client.force_login(student_user)
    assert client.get("/api/v1/docs").status_code == 403
    client.force_login(admin_user)
    r = client.get("/api/v1/docs")
    assert r.status_code == 200 and b"swagger-ui-bundle.js" in r.content and b"cdn" not in r.content.lower()
    spec = client.get("/api/v1/openapi.json").json()
    assert "/api/v1/analytics/top-skills" in spec["paths"]


def test_django_admin_interface(client, admin_user, student_user):
    assert client.get("/admin/").status_code == 302                    # login required
    client.force_login(student_user)
    assert client.get("/admin/").status_code == 302                    # non-staff are refused
    client.force_login(admin_user)
    r = client.get("/admin/")
    assert r.status_code == 200 and b"Django administration" in r.content
    for url in ("/admin/jobs/job/", "/admin/jobs/skill/", "/admin/accounts/user/", "/admin/core/auditlog/",
                "/admin/online/aiproviderconfig/", "/admin/imports/importbatch/"):
        assert client.get(url).status_code == 200, url
    assert client.get("/admin/core/auditlog/add/").status_code == 403   # audit log is read-only
    assert client.get("/").status_code in (200, 503)                   # SPA catch-all still works
