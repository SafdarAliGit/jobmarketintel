from django.utils import timezone

from ..core.tasks import Retry, enqueue, task
from .models import Job, ProcessingRun
from .services import NLPUnavailable, classifier_path, process_jobs


@task("nlp.process_jobs")
def nlp_task(payload, ctx):
    ids = payload.get("job_ids")
    if not ids:
        qs = Job.objects.all() if payload.get("all") else Job.objects.filter(nlp_status__in=["pending", "stale", "failed"])
        ids = list(qs.values_list("id", flat=True))
    if not ids:
        return {"ok": 0, "failed": 0}
    try:
        res = process_jobs(ids, progress=ctx.progress)
    except NLPUnavailable as exc:
        raise Retry(60, str(exc)) from exc
    enqueue("analytics.snapshot", {}, priority=8)
    return res


@task("nlp.train_classifier")
def train_task(payload, ctx):
    from ai_engine.classify.model import train
    from ai_engine.preprocessing import clean
    qs = Job.objects.filter(category_method__in=["manual", "source"], category__isnull=False).select_related("category")
    samples = [{"title": j.title, "text": clean(j.description),
                "skills": list(j.job_skills.values_list("skill__name", flat=True)), "label": j.category.slug}
               for j in qs.iterator()]
    run = ProcessingRun.objects.create(kind="train_classifier", items_total=len(samples), model_name="tfidf+logreg")
    try:
        metrics = train(samples, classifier_path())
        run.status, run.metrics = "done", metrics
    except ValueError as exc:
        run.status, run.metrics = "failed", {"error": str(exc)}
    run.finished_at = timezone.now()
    run.save()
    return run.metrics


@task("nlp.evaluate")
def evaluate_task(payload, ctx):
    from .evaluation import evaluate_annotations
    return evaluate_annotations(user_id=payload.get("user_id"))
