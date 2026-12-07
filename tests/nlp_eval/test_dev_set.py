"""Regression gate on a small hand-labelled DEVELOPER set (synthetic snippets written for testing).

This is NOT the acceptance dataset: the ≥80% precision criterion must be measured on
human-validated records from real imported data (see evaluate.py / in-app NLP evaluation).
"""
from pathlib import Path

from .evaluate import evaluate


def test_dev_set_precision_recall():
    res = evaluate(Path(__file__).with_name("dev_set.jsonl"))
    print(res)
    assert res["precision"] >= 0.90, res["false_positives"]
    assert res["recall"] >= 0.85, res["false_negatives"]
