"""Shared loop for the background worker and the online collector processes."""
from __future__ import annotations

import logging
import os
import signal
import time

from django.db import close_old_connections
from django.utils import timezone

from jmi_shared.paths import get_paths

from .models import WorkerHeartbeat
from .tasks import claim_next, load_task_modules, run_task

log = logging.getLogger("jmi.worker")


class Loop:
    def __init__(self, name: str, include=(), exclude=(), tick=None, poll_s: float = 2.0):
        self.name, self.include, self.exclude, self.tick, self.poll = name, include, exclude, tick, poll_s
        self.stop = False
        self._last_tick = 0.0
        self.hb_file = get_paths().run / f"{name}.heartbeat"
        self.stop_file = get_paths().run / f"{name}.stop"

    def _signal(self, *_):
        log.info("%s: stop requested; finishing current task", self.name)
        self.stop = True

    def beat(self, task=None):
        now = timezone.now()
        WorkerHeartbeat.objects.update_or_create(name=self.name, defaults={
            "pid": os.getpid(), "beat_at": now, "current_task": task})
        self.hb_file.parent.mkdir(parents=True, exist_ok=True)
        self.hb_file.write_text(f"{os.getpid()} {time.time():.0f} {task.pk if task else ''}")

    def run(self):
        signal.signal(signal.SIGTERM, self._signal)
        signal.signal(signal.SIGINT, self._signal)
        if hasattr(signal, "SIGBREAK"):
            signal.signal(signal.SIGBREAK, self._signal)
        load_task_modules()
        self.stop_file.unlink(missing_ok=True)
        log.info("%s started (pid %s)", self.name, os.getpid())
        while not self.stop:
            if self.stop_file.exists():
                log.info("%s: stop file found", self.name)
                self.stop = True
                break
            try:
                self.beat()
                if self.tick and time.monotonic() - self._last_tick >= 30:
                    self._last_tick = time.monotonic()
                    self.tick()
                t = claim_next(self.include, self.exclude)
                if t is None:
                    close_old_connections()
                    for _ in range(int(self.poll * 10)):
                        if self.stop or self.stop_file.exists():
                            break
                        time.sleep(0.1)
                    continue
                log.info("%s: running %s #%s", self.name, t.kind, t.pk)
                self.beat(t)
                run_task(t)
            except Exception:  # noqa: BLE001
                log.exception("%s loop error", self.name)
                close_old_connections()
                time.sleep(5)
        WorkerHeartbeat.objects.filter(name=self.name).delete()
        self.hb_file.unlink(missing_ok=True)
        self.stop_file.unlink(missing_ok=True)
        log.info("%s stopped", self.name)
