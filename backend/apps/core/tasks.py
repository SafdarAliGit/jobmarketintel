"""Database-backed background task queue (no Redis/Celery needed)."""
from __future__ import annotations

import logging
import os
import socket
import traceback
from datetime import timedelta
from typing import Callable

from django.db import close_old_connections, transaction
from django.utils import timezone

from .models import BackgroundTask

log = logging.getLogger("jmi.tasks")
REGISTRY: dict[str, Callable] = {}
LEASE = timedelta(minutes=10)


class Retry(Exception):
    """Raise from a task to reschedule it without counting a failed attempt."""

    def __init__(self, delay_s: int = 30, reason: str = ""):
        super().__init__(reason)
        self.delay_s = delay_s
        self.reason = reason


def task(kind: str):
    def deco(fn):
        REGISTRY[kind] = fn
        return fn
    return deco


class TaskContext:
    def __init__(self, obj: BackgroundTask):
        self.task = obj

    def progress(self, pct: int, message: str = ""):
        pct = max(0, min(100, int(pct)))
        BackgroundTask.objects.filter(pk=self.task.pk).update(
            progress=pct, message=message[:300], lease_until=timezone.now() + LEASE)

    def cancelled(self) -> bool:
        return BackgroundTask.objects.filter(pk=self.task.pk, status="cancelled").exists()


def enqueue(kind: str, payload: dict | None = None, user=None, priority: int = 5, delay_s: int = 0,
            max_attempts: int = 3) -> BackgroundTask:
    if kind not in REGISTRY:
        load_task_modules()
    if kind not in REGISTRY:
        raise ValueError(f"unknown task kind {kind}")
    t = BackgroundTask.objects.create(
        kind=kind, payload=payload or {}, priority=priority, max_attempts=max_attempts,
        run_after=timezone.now() + timedelta(seconds=delay_s) if delay_s else None,
        requested_by=user if (user is not None and getattr(user, "is_authenticated", False)) else None)
    if os.environ.get("JMI_TASKS_EAGER") == "1":
        run_task(t, close_connections=False)
        t.refresh_from_db()
    return t


def load_task_modules():
    import importlib
    for mod in ("backend.apps.imports.tasks", "backend.apps.jobs.tasks", "backend.apps.analytics.tasks",
                "backend.apps.online.tasks"):
        importlib.import_module(mod)


def worker_name() -> str:
    return f"{socket.gethostname()}:{os.getpid()}"


def claim_next(include: tuple[str, ...] = (), exclude: tuple[str, ...] = ()) -> BackgroundTask | None:
    now = timezone.now()
    with transaction.atomic():
        # recover expired leases from crashed workers
        BackgroundTask.objects.filter(status="running", lease_until__lt=now).update(status="queued", locked_by="")
        qs = BackgroundTask.objects.filter(status="queued").filter(
            models_q_run_after(now)).order_by("priority", "id")
        for prefix in include:
            qs = qs.filter(kind__startswith=prefix)
        for prefix in exclude:
            qs = qs.exclude(kind__startswith=prefix)
        if transaction.get_connection().vendor == "postgresql":
            qs = qs.select_for_update(skip_locked=True)
        t = qs.first()
        if t is None:
            return None
        updated = BackgroundTask.objects.filter(pk=t.pk, status="queued").update(
            status="running", locked_by=worker_name(), lease_until=now + LEASE, started_at=now,
            attempts=t.attempts + 1)
        if not updated:
            return None
    t.refresh_from_db()
    return t


def models_q_run_after(now):
    from django.db.models import Q
    return Q(run_after__isnull=True) | Q(run_after__lte=now)


def run_task(t: BackgroundTask, close_connections: bool = True) -> None:
    fn = REGISTRY.get(t.kind)
    if fn is None:
        load_task_modules()
        fn = REGISTRY.get(t.kind)
    if t.status == "queued":
        BackgroundTask.objects.filter(pk=t.pk).update(status="running", started_at=timezone.now(),
                                                      attempts=t.attempts + 1, locked_by=worker_name(),
                                                      lease_until=timezone.now() + LEASE)
    try:
        if fn is None:
            raise RuntimeError(f"no handler for task kind {t.kind}")
        result = fn(t.payload, TaskContext(t)) or {}
        BackgroundTask.objects.filter(pk=t.pk).exclude(status="cancelled").update(
            status="done", progress=100, result=result, finished_at=timezone.now(), lease_until=None)
    except Retry as r:
        cur = BackgroundTask.objects.filter(pk=t.pk).values_list("attempts", flat=True).first() or 1
        BackgroundTask.objects.filter(pk=t.pk).update(
            status="queued", attempts=max(0, cur - 1), message=r.reason[:300],
            run_after=timezone.now() + timedelta(seconds=r.delay_s), locked_by="", lease_until=None)
    except Exception as exc:  # noqa: BLE001
        log.exception("task %s #%s failed", t.kind, t.pk)
        t.refresh_from_db()
        retry = t.attempts < t.max_attempts
        BackgroundTask.objects.filter(pk=t.pk).update(
            status="queued" if retry else "failed",
            run_after=timezone.now() + timedelta(seconds=30 * t.attempts) if retry else None,
            error=f"{exc}\n{traceback.format_exc()[-3000:]}", locked_by="", lease_until=None,
            finished_at=None if retry else timezone.now())
    finally:
        if close_connections:
            close_old_connections()
