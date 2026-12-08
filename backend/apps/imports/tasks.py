from django.utils import timezone

from ..core.tasks import enqueue, task
from ..jobs.services import NLPUnavailable, process_jobs
from .models import ImportBatch
from .services import run_import


@task("imports.run")
def import_task(payload, ctx):
    batch = ImportBatch.objects.get(pk=payload["batch_id"])
    try:
        res = run_import(batch, progress=ctx.progress)
    except Exception as exc:
        batch.status, batch.error_message, batch.finished_at = "failed", str(exc)[:2000], timezone.now()
        batch.save()
        raise
    ids = res["job_ids"]
    message = ""
    if ids:
        try:
            nlp = process_jobs(ids, progress=lambda p, m: ctx.progress(60 + int(p * 0.35), m))
            message = f"NLP processed {nlp['ok']} jobs ({nlp['failed']} failed)"
        except NLPUnavailable as exc:
            enqueue("nlp.process_jobs", {"job_ids": ids}, delay_s=30)
            message = f"Imported; NLP queued (engine unavailable: {exc})"
        enqueue("analytics.snapshot", {}, priority=8)
    batch.status, batch.finished_at = "done", timezone.now()
    batch.error_message = message
    batch.save()
    return {"imported": batch.rows_imported, "message": message}
