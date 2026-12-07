"""Measure skill-extraction precision/recall/F1 on a human-validated JSONL dataset.

Each line: {"id": "...", "title": "...", "description": "...", "gold_skills": ["Python", "SQL", ...]}
Gold skills must use canonical taxonomy names. Usage:

    python -m tests.nlp_eval.evaluate path/to/validated.jsonl [--min-precision 0.8] [--json out.json]

To build such a file from your own imported data, annotate jobs in the web app
(Admin → NLP evaluation) — the in-app evaluation uses the same scoring code.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from ai_engine.pipeline import Engine
from database.seeds import load_taxonomy


def score(pred: dict, gold: dict) -> dict:
    tp = fp = fn = 0
    per = defaultdict(lambda: [0, 0, 0])
    for k, g in gold.items():
        p = pred.get(k, set())
        tp += len(p & g)
        fp += len(p - g)
        fn += len(g - p)
        for s in p & g:
            per[s][0] += 1
        for s in p - g:
            per[s][1] += 1
        for s in g - p:
            per[s][2] += 1
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"documents": len(gold), "tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 4),
            "recall": round(rec, 4), "f1": round(f1, 4),
            "false_positives": sorted(((s, v[1]) for s, v in per.items() if v[1]), key=lambda x: -x[1])[:25],
            "false_negatives": sorted(((s, v[2]) for s, v in per.items() if v[2]), key=lambda x: -x[1])[:25]}


def evaluate(path: Path, taxonomy=None) -> dict:
    taxonomy = taxonomy or load_taxonomy()
    known = {t["name"] for t in taxonomy}
    eng = Engine()
    ctx = {"taxonomy": taxonomy, "categories": [], "qualifications": None, "infer_location": False}
    pred, gold = {}, {}
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        rec = json.loads(line)
        key = rec.get("id", i)
        unknown = set(rec["gold_skills"]) - known
        if unknown:
            raise SystemExit(f"line {i + 1}: gold skills not in taxonomy: {sorted(unknown)}")
        gold[key] = set(rec["gold_skills"])
        res = eng.process({"id": key, "title": rec.get("title", ""), "description": rec.get("description", ""),
                           "has_location": True}, ctx)
        pred[key] = {s["skill"] for s in res["skills"]}
    return score(pred, gold)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path)
    ap.add_argument("--min-precision", type=float, default=None)
    ap.add_argument("--json", type=Path, default=None)
    a = ap.parse_args(argv)
    res = evaluate(a.dataset)
    print(json.dumps({k: v for k, v in res.items()}, indent=2))
    if a.json:
        a.json.write_text(json.dumps(res, indent=2))
    if a.min_precision is not None and res["precision"] < a.min_precision:
        print(f"FAIL: precision {res['precision']} < {a.min_precision}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
