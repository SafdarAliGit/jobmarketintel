from django.utils import timezone

from ..core.cron import matches
from ..core.tasks import enqueue, task
from ..jobs.services import NLPUnavailable, process_jobs
from .models import SearchProfile
from .services import collect


@task("online.collect")
def collect_task(payload, ctx):
    profile = SearchProfile.objects.select_related("provider").get(pk=payload["profile_id"])
    run = collect(profile, progress=ctx.progress)
    ids = getattr(run, "_new_ids", [])
    if ids:
        try:
            process_jobs(ids, progress=lambda p, m: ctx.progress(70 + int(p * 0.3), m))
        except NLPUnavailable:
            enqueue("nlp.process_jobs", {"job_ids": ids}, delay_s=30)
        enqueue("analytics.snapshot", {}, priority=8)
    if run.status == "failed":
        raise RuntimeError(run.error_message)
    return {"run_id": run.id, "fetched": run.fetched, "new": run.new_jobs, "duplicates": run.duplicates}


def schedule_due(now=None) -> int:
    """Enqueue collection for profiles whose cron matches this minute (called by the worker)."""
    from jmi_shared import netguard
    now = (now or timezone.localtime()).replace(second=0, microsecond=0)
    n = 0
    for p in SearchProfile.objects.filter(enabled=True, provider__enabled=True).exclude(schedule_cron="").select_related("provider"):
        if p.last_run_at and timezone.localtime(p.last_run_at).replace(second=0, microsecond=0) >= now:
            continue
        try:
            due = matches(p.schedule_cron, now)
        except ValueError:
            continue
        if due and netguard.any_external_allowed():
            enqueue("online.collect", {"profile_id": p.id}, priority=6)
            SearchProfile.objects.filter(pk=p.pk).update(last_run_at=timezone.now())
            n += 1
    return n
