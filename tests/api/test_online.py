import json

import pytest

from backend.apps.core.models import AppSettings
from backend.apps.jobs.models import Job
from backend.apps.online.models import AIProviderConfig, SearchProfile, SearchProviderConfig
from jmi_shared import netguard
from scraping.base import REGISTRY, ProviderAdapter, register

pytestmark = pytest.mark.django_db


@register
class FakeAdapter(ProviderAdapter):
    key = "fake_test"
    label = "Fake (tests)"
    default_endpoint = "https://fake.invalid"
    required_credentials = ("token",)

    def test_connection(self):
        return None

    def search(self, req):
        for i in range(3):
            yield {"external_id": f"f{i}", "title": f"Data Scientist {i}", "company": "FakeCo",
                   "description": "Python, SQL and Tableau dashboards.", "location_raw": "Berlin, Germany",
                   "posted_at": "2025-05-0%d" % (i + 1)}


def _reset_cache():
    netguard._cache.update(mtime=None, checked=0.0, policy=None)


def test_defaults_offline():
    s = AppSettings.get()
    assert not s.online_mode and not s.external_ai_enabled and not s.search_api_enabled and not s.scraping_enabled
    assert s.local_nlp_enabled and s.file_import_enabled


def test_enable_requires_valid_config(admin_client):
    r = admin_client.post("/api/v1/online/mode", json.dumps({"enable": True, "search_api": True}),
                          content_type="application/json").json()
    assert r["online_mode"] is False and not r["ok"]
    sp = SearchProviderConfig.objects.create(name="Fake", adapter="fake_test", enabled=True)
    r = admin_client.post("/api/v1/online/mode", json.dumps({"enable": True, "search_api": True}),
                          content_type="application/json").json()
    assert r["online_mode"] is False and "token" in json.dumps(r["items"])
    sp.set_credentials({"token": "secret-token-123"})
    sp.save()
    SearchProfile.objects.create(name="P", provider=sp, keywords=["data"], result_limit=10, enabled=True)
    r = admin_client.post("/api/v1/online/mode", json.dumps({"enable": True, "search_api": True}),
                          content_type="application/json").json()
    assert r["ok"] and r["online_mode"] is True
    _reset_cache()
    assert netguard.feature_allowed("search_api") and not netguard.feature_allowed("scraping")
    # credentials never leave the API unmasked
    listed = admin_client.get("/api/v1/online/search-providers").json()
    assert "secret-token-123" not in json.dumps(listed)
    admin_client.post("/api/v1/online/mode", json.dumps({"enable": False}), content_type="application/json")
    _reset_cache()
    assert not netguard.feature_allowed("search_api")


def test_collection_requires_online_and_ingests(admin_client):
    sp = SearchProviderConfig.objects.create(name="Fake", adapter="fake_test", enabled=True)
    sp.set_credentials({"token": "t"})
    sp.save()
    p = SearchProfile.objects.create(name="P", provider=sp, keywords=["data"], result_limit=10, enabled=True)
    _reset_cache()
    assert admin_client.post(f"/api/v1/online/profiles/{p.id}/run").status_code == 409
    admin_client.post("/api/v1/online/mode", json.dumps({"enable": True, "search_api": True}), content_type="application/json")
    _reset_cache()
    r = admin_client.post(f"/api/v1/online/profiles/{p.id}/run")
    assert r.status_code == 200, r.content
    assert Job.objects.filter(source__name="Fake").count() == 3
    assert Job.objects.filter(nlp_status="done").count() == 3
    r2 = admin_client.post(f"/api/v1/online/profiles/{p.id}/run")  # second run → duplicates only
    assert Job.objects.count() == 3
    runs = admin_client.get("/api/v1/online/runs").json()["items"]
    assert runs[0]["duplicates"] == 3
    admin_client.post("/api/v1/online/mode", json.dumps({"enable": False}), content_type="application/json")
    _reset_cache()


def test_ai_provider_key_encrypted(admin_client):
    r = admin_client.post("/api/v1/online/ai-providers", json.dumps({
        "name": "Claude", "provider": "anthropic", "model": "claude-opus-5-5", "api_key": "sk-ant-very-secret-key"}),
        content_type="application/json").json()
    assert r["api_key"].startswith("••••") and "very-secret" not in json.dumps(r)
    p = AIProviderConfig.objects.get(name="Claude")
    assert "very-secret" not in p.api_key_encrypted and p.get_api_key() == "sk-ant-very-secret-key"


def test_real_adapters_blocked_offline():
    from scraping.base import SearchRequest, get_adapter
    _reset_cache()
    for key in ("remotive", "arbeitnow"):
        ad = get_adapter(key)("", {}, {}, max_rpm=60)
        with pytest.raises(netguard.NetworkDisabledError):
            list(ad.search(SearchRequest(keywords=["python"], limit=1)))


def test_cron_validation(admin_client):
    sp = SearchProviderConfig.objects.create(name="Fake", adapter="fake_test")
    r = admin_client.post("/api/v1/online/profiles", json.dumps({"name": "x", "provider_id": sp.id,
                                                                 "keywords": ["a"], "schedule_cron": "bad cron"}),
                          content_type="application/json")
    assert r.status_code == 400
