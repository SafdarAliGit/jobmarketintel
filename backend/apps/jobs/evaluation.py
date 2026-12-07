"""Skill-extraction evaluation against human-validated annotations."""
from collections import defaultdict

from django.utils import timezone

from .models import JobSkill, ProcessingRun, SkillAnnotation

AUTO_METHODS = ("phrase", "pattern", "source", "llm", "model")


def score(pred: dict[int, set[str]], gold: dict[int, set[str]]) -> dict:
    tp = fp = fn = 0
    per = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    for jid, g in gold.items():
        p = pred.get(jid, set())
        for s in p & g:
            per[s]["tp"] += 1
        for s in p - g:
            per[s]["fp"] += 1
        for s in g - p:
            per[s]["fn"] += 1
        tp += len(p & g)
        fp += len(p - g)
        fn += len(g - p)
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    per_skill = []
    for s, c in per.items():
        sp = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else None
        sr = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else None
        per_skill.append({"skill": s, **c, "precision": sp, "recall": sr})
    per_skill.sort(key=lambda x: -(x["tp"] + x["fp"] + x["fn"]))
    return {"jobs": len(gold), "tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1,
            "per_skill": per_skill}


def evaluate_annotations(user_id=None) -> dict:
    gold = {a.job_id: set(a.gold_skills) for a in SkillAnnotation.objects.all()}
    pred = defaultdict(set)
    for jid, name in JobSkill.objects.filter(job_id__in=gold.keys(), method__in=AUTO_METHODS).values_list(
            "job_id", "skill__name"):
        pred[jid].add(name)
    metrics = score(pred, gold)
    ProcessingRun.objects.create(kind="evaluation", status="done", items_total=len(gold), items_ok=len(gold),
                                 metrics={k: v for k, v in metrics.items() if k != "per_skill"} |
                                 {"per_skill": metrics["per_skill"][:200]},
                                 triggered_by_id=user_id, finished_at=timezone.now())
    return metrics
