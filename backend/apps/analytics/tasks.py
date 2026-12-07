from ..core.tasks import task
from .models import Report
from .reports import generate
from .services import compute_snapshots


@task("analytics.snapshot")
def snapshot_task(payload, ctx):
    return {"snapshots": compute_snapshots(payload.get("granularity", "month"))}


@task("reports.generate")
def report_task(payload, ctx):
    r = Report.objects.get(pk=payload["report_id"])
    try:
        path = generate(r)
    except Exception as exc:
        r.status, r.error = "failed", str(exc)[:2000]
        r.save()
        raise
    return {"path": str(path)}
