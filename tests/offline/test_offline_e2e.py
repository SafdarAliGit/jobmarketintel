"""Full import → NLP → analytics → report flow with the socket guard in STRICT mode:
any attempt to open a non-loopback connection fails the test."""
import json
import os

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from jmi_shared import netguard

from ..conftest import FIXTURES

pytestmark = pytest.mark.django_db


@pytest.fixture
def strict_guard():
    netguard.install_socket_guard(strict=True)
    yield
    netguard.uninstall_socket_guard()
    netguard.install_socket_guard()


def test_complete_offline_workflow(admin_client, strict_guard):
    import socket
    with pytest.raises(OSError):
        socket.create_connection(("1.1.1.1", 443), timeout=1)
    with open(os.path.join(FIXTURES, "jobs_semicolon.csv"), "rb") as fh:
        prev = admin_client.post("/api/v1/imports/upload", {"file": SimpleUploadedFile("j.csv", fh.read())}).json()
    cmap = prev["suggested_mapping"]
    r = admin_client.post(f"/api/v1/imports/{prev['batch_id']}/commit", json.dumps({"column_map": cmap}),
                          content_type="application/json")
    assert r.status_code == 200
    assert admin_client.get(f"/api/v1/imports/{prev['batch_id']}").json()["status"] == "done"
    ov = admin_client.get("/api/v1/analytics/overview").json()
    assert ov["jobs"] == 5 and ov["nlp_pending"] == 0
    top = admin_client.get("/api/v1/analytics/top-skills").json()
    assert top["items"][0]["skill"] == "Python"
    for kind in ("pdf", "csv"):
        rep = admin_client.post("/api/v1/reports", json.dumps({"report_type": "top_skills", "kind": kind}),
                                content_type="application/json").json()
        from backend.apps.analytics.models import Report
        assert Report.objects.get(pk=rep["id"]).status == "done"
    # LLM extraction configured but external AI disabled ⇒ silently not used (no network attempt)
    from backend.apps.jobs.services import llm_config
    from backend.apps.online.models import AIProviderConfig
    AIProviderConfig.objects.create(name="ext", provider="anthropic", enabled=True, use_for_extraction=True)
    assert llm_config() is None
