from datetime import datetime

import pytest

from backend.apps.core.cron import is_valid, matches


def test_cron():
    assert matches("*/15 * * * *", datetime(2025, 1, 1, 10, 30))
    assert not matches("*/15 * * * *", datetime(2025, 1, 1, 10, 31))
    assert matches("0 6 * * 1", datetime(2025, 1, 6, 6, 0))  # Monday
    assert not matches("0 6 * * 1", datetime(2025, 1, 7, 6, 0))
    assert matches("0 0 1 * *", datetime(2025, 3, 1, 0, 0))
    assert not is_valid("61 * * * *") and not is_valid("* * *")


@pytest.mark.django_db
def test_queue_claim_retry_and_lease(monkeypatch):
    monkeypatch.setenv("JMI_TASKS_EAGER", "0")
    from django.utils import timezone

    from backend.apps.core import tasks as T
    from backend.apps.core.models import BackgroundTask
    calls = {"n": 0}

    @T.task("test.flaky")
    def flaky(payload, ctx):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        ctx.progress(50, "half")
        return {"ok": True}

    t = T.enqueue("test.flaky", {}, max_attempts=2)
    c = T.claim_next()
    assert c.pk == t.pk and c.status == "running"
    T.run_task(c, close_connections=False)
    t.refresh_from_db()
    assert t.status == "queued" and t.attempts == 1 and "boom" in t.error
    BackgroundTask.objects.filter(pk=t.pk).update(run_after=None)
    T.run_task(T.claim_next(), close_connections=False)
    t.refresh_from_db()
    assert t.status == "done" and t.result == {"ok": True}
    # expired lease is recovered
    t2 = T.enqueue("test.flaky", {})
    BackgroundTask.objects.filter(pk=t2.pk).update(status="running", lease_until=timezone.now() - timezone.timedelta(minutes=1))
    assert T.claim_next().pk == t2.pk


@pytest.mark.django_db
def test_retry_does_not_consume_attempts(monkeypatch):
    monkeypatch.setenv("JMI_TASKS_EAGER", "0")
    from backend.apps.core import tasks as T

    @T.task("test.retry")
    def r(payload, ctx):
        raise T.Retry(60, "engine down")

    t = T.enqueue("test.retry", {})
    T.run_task(T.claim_next(), close_connections=False)
    t.refresh_from_db()
    assert t.status == "queued" and t.attempts == 0 and t.run_after is not None


def test_backup_restore_roundtrip(tmp_path):
    import sqlite3

    from database.backup import backup_sqlite, list_backups, restore_sqlite, verify
    from database.integrity import check
    db = tmp_path / "jmi.sqlite3"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE jobs_job (id INTEGER PRIMARY KEY, title TEXT)")
    con.executemany("INSERT INTO jobs_job(title) VALUES (?)", [("a",), ("b",)])
    con.commit()
    con.close()
    b = backup_sqlite(db, tmp_path / "backups")
    assert verify(b)["ok"] and verify(b)["manifest"]["counts"]["jobs_job"] == 2
    con = sqlite3.connect(db)
    con.execute("DELETE FROM jobs_job")
    con.commit()
    con.close()
    res = restore_sqlite(b, db, tmp_path / "backups")
    assert res["safety_backup"]
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM jobs_job").fetchone()[0] == 2
    con.close()
    assert check(db, full=True)["ok"]
    assert len(list_backups(tmp_path / "backups")) == 2


def test_corrupt_backup_rejected(tmp_path):
    import zipfile

    from database.backup import verify
    z = tmp_path / "jmi-backup-x.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("jmi.sqlite3", b"garbage")
        zf.writestr("manifest.json", '{"engine": "sqlite", "sha256": "0"}')
    assert not verify(z)["ok"]


def test_secrets_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("JMI_HOME", str(tmp_path))
    from jmi_shared.secrets import decrypt_str, encrypt_str, mask
    tok = encrypt_str("hello-secret")
    assert tok and "hello" not in tok and decrypt_str(tok) == "hello-secret"
    assert mask("abcdefgh") == "••••efgh"
    import os
    import stat
    if os.name != "nt":
        assert stat.S_IMODE((tmp_path / "config" / "secret.key").stat().st_mode) == 0o600
