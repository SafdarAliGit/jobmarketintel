import os
import platform

import psutil
from django.conf import settings as dj
from django.db import connection
from django.http import FileResponse
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from jmi_shared import netguard
from jmi_shared.paths import get_paths
from jmi_shared.version import __version__

from ..jobs.services import nlp_engine_status
from .api_utils import auth, paginate, require
from .audit import audit
from .models import AppSettings, AuditLog, BackgroundTask, WorkerHeartbeat
from .tasks import enqueue

router = Router(tags=["system"])


def settings_dict(s: AppSettings):
    return {"online_mode": s.online_mode, "external_ai_enabled": s.external_ai_enabled,
            "search_api_enabled": s.search_api_enabled, "scraping_enabled": s.scraping_enabled,
            "local_nlp_enabled": s.local_nlp_enabled, "file_import_enabled": s.file_import_enabled,
            "base_currency": s.base_currency, "emerging_thresholds": s.thresholds,
            "online_validated_at": s.online_validated_at.isoformat() if s.online_validated_at else None,
            "online_validation_report": s.online_validation_report, "network_policy": netguard.current_policy()}


@router.get("/health", auth=None)
def health(request):
    db_ok = True
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
    except Exception:  # noqa: BLE001
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "version": __version__, "db": db_ok, "pid": os.getpid(),
            "time": timezone.now().isoformat()}


@router.get("/system/status", auth=auth)
def status(request):
    s = AppSettings.get()
    workers = [{"name": w.name, "pid": w.pid, "beat_at": w.beat_at.isoformat(),
                "alive": (timezone.now() - w.beat_at).total_seconds() < 30,
                "current_task": w.current_task_id} for w in WorkerHeartbeat.objects.all()]
    db = dj.DATABASES["default"]
    db_info = {"engine": "sqlite" if db["ENGINE"].endswith("sqlite3") else "postgresql"}
    if db_info["engine"] == "sqlite":
        try:
            db_info["size"] = os.path.getsize(db["NAME"])
        except OSError:
            db_info["size"] = None
    return {"version": __version__, "python": platform.python_version(), "platform": platform.platform(),
            "settings": settings_dict(s), "workers": workers, "nlp": nlp_engine_status(), "database": db_info,
            "queue": {st: BackgroundTask.objects.filter(status=st).count() for st in ("queued", "running", "failed")},
            "memory_mb": round(psutil.Process().memory_info().rss / 1e6, 1)}


@router.get("/settings", auth=auth)
def get_settings(request):
    return settings_dict(AppSettings.get())


class SettingsIn(Schema):
    local_nlp_enabled: bool | None = None
    file_import_enabled: bool | None = None
    base_currency: str | None = None
    emerging_thresholds: dict | None = None


@router.put("/settings", auth=auth)
@require("manage_settings")
def put_settings(request, data: SettingsIn):
    s = AppSettings.get()
    before = settings_dict(s)
    if data.local_nlp_enabled is not None:
        s.local_nlp_enabled = data.local_nlp_enabled
    if data.file_import_enabled is not None:
        s.file_import_enabled = data.file_import_enabled
    if data.base_currency:
        if len(data.base_currency) != 3 or not data.base_currency.isalpha():
            raise HttpError(400, "base currency must be a 3-letter ISO code")
        s.base_currency = data.base_currency.upper()
    if data.emerging_thresholds is not None:
        allowed = set(AppSettings.DEFAULT_EMERGING)
        bad = set(data.emerging_thresholds) - allowed
        if bad:
            raise HttpError(400, f"unknown thresholds: {bad}")
        try:
            s.emerging_thresholds = {k: float(v) for k, v in data.emerging_thresholds.items()}
        except (TypeError, ValueError) as exc:
            raise HttpError(400, "thresholds must be numbers") from exc
    s.save()
    audit(request, "settings.update", s, {"before": before, "after": settings_dict(s)})
    return settings_dict(s)


@router.get("/audit", auth=auth)
@require("view_audit")
def audit_log(request, action: str = "", actor: str = "", page: int = 1, page_size: int = 50):
    qs = AuditLog.objects.select_related("actor")
    if action:
        qs = qs.filter(action__icontains=action)
    if actor:
        qs = qs.filter(actor__username__icontains=actor)
    res = paginate(qs, page, page_size)
    res["items"] = [{"id": a.id, "ts": a.ts.isoformat(), "actor": a.actor.username if a.actor else "system",
                     "action": a.action, "object_type": a.object_type, "object_id": a.object_id, "ip": a.ip,
                     "changes": a.changes} for a in res["items"]]
    return res


def task_dict(t: BackgroundTask):
    return {"id": t.id, "kind": t.kind, "status": t.status, "progress": t.progress, "message": t.message,
            "attempts": t.attempts, "error": t.error[:1000] if t.error else "", "result": t.result,
            "created_at": t.created_at.isoformat(), "started_at": t.started_at.isoformat() if t.started_at else None,
            "finished_at": t.finished_at.isoformat() if t.finished_at else None}


@router.get("/tasks", auth=auth)
def tasks(request, status: str = "", page: int = 1, page_size: int = 30):
    qs = BackgroundTask.objects.all()
    if not request.user.is_superuser:
        qs = qs.filter(requested_by=request.user)
    if status:
        qs = qs.filter(status=status)
    res = paginate(qs, page, page_size)
    res["items"] = [task_dict(t) for t in res["items"]]
    return res


@router.get("/tasks/{tid}", auth=auth)
def task_detail(request, tid: int):
    t = BackgroundTask.objects.get(pk=tid)
    if not request.user.is_superuser and t.requested_by_id != request.user.id:
        raise HttpError(403, "permission denied")
    return task_dict(t)


@router.post("/tasks/{tid}/cancel", auth=auth)
def cancel_task(request, tid: int):
    t = BackgroundTask.objects.get(pk=tid)
    if not request.user.is_superuser and t.requested_by_id != request.user.id:
        raise HttpError(403, "permission denied")
    if t.status in ("queued", "running"):
        BackgroundTask.objects.filter(pk=tid).update(status="cancelled", finished_at=timezone.now())
        audit(request, "task.cancel", t)
    return {"ok": True}


@router.post("/tasks/{tid}/retry", auth=auth)
@require("manage_settings")
def retry_task(request, tid: int):
    t = BackgroundTask.objects.get(pk=tid)
    if t.status in ("failed", "cancelled"):
        BackgroundTask.objects.filter(pk=tid).update(status="queued", attempts=0, error="", run_after=None)
    return {"ok": True}


@router.get("/backups", auth=auth)
@require("manage_backups")
def backups(request):
    from database.backup import list_backups
    return list_backups(get_paths().backups)


@router.post("/backups", auth=auth)
@require("manage_backups")
def create_backup(request):
    db = dj.DATABASES["default"]
    if db["ENGINE"].endswith("sqlite3"):
        from database.backup import backup_sqlite
        out = backup_sqlite(db["NAME"], get_paths().backups, "manual")
    else:
        from database.backup import backup_postgres
        from jmi_shared.config import load_config
        out = backup_postgres(load_config()["database"], db["PASSWORD"], get_paths().backups, "manual")
    audit(request, "backup.create", object_type="backup", object_id=out.name)
    return {"path": str(out), "name": out.name}


@router.get("/backups/{name}/download", auth=auth)
@require("manage_backups")
def download_backup(request, name: str):
    p = (get_paths().backups / name).resolve()
    if p.parent != get_paths().backups.resolve() or not p.exists() or not p.name.startswith("jmi-backup-"):
        raise HttpError(404, "not found")
    return FileResponse(open(p, "rb"), as_attachment=True, filename=p.name)


@router.post("/maintenance/snapshot", auth=auth)
@require("run_nlp")
def snapshot(request):
    t = enqueue("analytics.snapshot", {}, user=request.user)
    return {"task_id": t.id}
