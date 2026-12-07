"""TF-IDF + Logistic Regression classifier trained on user-confirmed labels."""
from __future__ import annotations

from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_score
from sklearn.pipeline import Pipeline

from ..preprocessing import tokens

MIN_SAMPLES = 30
MIN_PER_CLASS = 5


def _doc(title: str, text: str, skills: list[str] | None) -> str:
    return f"{title} {title} {title} " + " ".join(skills or []) + " " + (text or "")[:4000]


def train(samples: list[dict], out_path: Path) -> dict:
    """samples: [{title, text, skills, label}] → metrics. Raises ValueError if insufficient data."""
    from collections import Counter
    counts = Counter(s["label"] for s in samples)
    usable = {k for k, v in counts.items() if v >= MIN_PER_CLASS}
    data = [s for s in samples if s["label"] in usable]
    if len(data) < MIN_SAMPLES or len(usable) < 2:
        raise ValueError(f"need ≥{MIN_SAMPLES} labelled jobs across ≥2 categories with ≥{MIN_PER_CLASS} each "
                         f"(have {len(data)} usable across {len(usable)})")
    X = [_doc(s["title"], s.get("text", ""), s.get("skills")) for s in data]
    y = [s["label"] for s in data]
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(tokenizer=tokens, token_pattern=None, ngram_range=(1, 2), min_df=2,
                                  max_features=50000, sublinear_tf=True)),
        ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
    ])
    folds = min(5, min(counts[k] for k in usable))
    cv = cross_val_score(pipe, X, y, cv=folds, scoring="f1_macro") if folds >= 2 else []
    pipe.fit(X, y)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, out_path)
    return {"samples": len(data), "classes": sorted(usable), "cv_f1_macro": float(cv.mean()) if len(cv) else None,
            "folds": folds}


class ModelClassifier:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.pipe = joblib.load(self.path)
        self.mtime = self.path.stat().st_mtime

    def predict(self, title: str, text: str, skills: list[str] | None = None, min_proba: float = 0.45):
        proba = self.pipe.predict_proba([_doc(title, text, skills)])[0]
        classes = self.pipe.classes_
        i = int(proba.argmax())
        if proba[i] < min_proba:
            return None, float(proba[i])
        return str(classes[i]), round(float(proba[i]), 3)
