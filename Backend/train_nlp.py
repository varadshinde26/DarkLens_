"""Train + evaluate the active NLP backend (TF-IDF + Logistic Regression).

Usage:  python train_nlp.py
Outputs: models/nlp_tfidf.joblib, reports/nlp_metrics.json

Model selection uses the VALIDATION split only; the TEST split is scored once.
All numbers written to reports/nlp_metrics.json are measured, never hand-typed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer  # noqa: F401  (kept for clarity)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline

from nlp_authored import CHALLENGE_SET
from nlp_data import CLASSES, SEED, build_splits, load_dataset_rows
from text_utils import prep

BASE = Path(__file__).resolve().parent
MODEL_PATH = BASE / "models" / "nlp_tfidf.joblib"
METRICS_PATH = BASE / "reports" / "nlp_metrics.json"


def make_pipeline(C: float) -> Pipeline:
    feats = FeatureUnion([
        ("word", TfidfVectorizer(preprocessor=prep,
                                 ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
        ("char", TfidfVectorizer(preprocessor=prep,
                                 analyzer="char_wb", ngram_range=(2, 5),
                                 min_df=2, sublinear_tf=True)),
    ])
    clf = LogisticRegression(C=C, class_weight="balanced", max_iter=3000,
                             random_state=SEED)
    return Pipeline([("features", feats), ("clf", clf)])


def score(pipe, texts, labels):
    pred = pipe.predict(texts)
    rep = classification_report(labels, pred, labels=CLASSES, output_dict=True,
                                zero_division=0)
    cm = confusion_matrix(labels, pred, labels=CLASSES)
    return {
        "n": int(len(labels)),
        "accuracy": round(float(accuracy_score(labels, pred)), 4),
        "macro_f1": round(float(f1_score(labels, pred, labels=CLASSES,
                                         average="macro", zero_division=0)), 4),
        "per_class": {c: {k: round(float(rep[c][k]), 4)
                         for k in ("precision", "recall", "f1-score")}
                      | {"support": int(rep[c]["support"])} for c in CLASSES},
        "confusion_matrix": {"labels": CLASSES, "matrix": cm.tolist()},
    }


def fit_and_save(C=None, path=None):
    """Fit the final pipeline on the train split only (no evaluation) and save it.
    Used by main() and by nlp_module to rebuild a model that is incompatible with
    the installed scikit-learn."""
    import sklearn
    if C is None:
        try:
            C = float(json.loads(METRICS_PATH.read_text())["selected_C"])
        except Exception:
            C = 10.0
    train, _, _, _ = build_splits()
    pipe = make_pipeline(C).fit(train["text"], train["label"])
    blob = {"pipeline": pipe, "classes": list(pipe.classes_), "version": "tfidf-lr-1",
            "sklearn_version": sklearn.__version__}
    target = Path(path) if path else MODEL_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(blob, target)
    return blob


def main():
    train, val, test, split_report = build_splits()

    # ---- model selection on validation only
    grid = {}
    for C in (0.5, 1, 3, 10, 30, 100):
        p = make_pipeline(C).fit(train["text"], train["label"])
        grid[C] = f1_score(val["label"], p.predict(val["text"]), labels=CLASSES,
                           average="macro", zero_division=0)
    best_C = max(grid, key=grid.get)
    pipe = make_pipeline(best_C).fit(train["text"], train["label"])

    # ---- one-shot test evaluation
    test_metrics = score(pipe, test["text"], test["label"])
    val_metrics = score(pipe, val["text"], val["label"])

    # ---- 5-fold CV over dataset rows (authored rows join every train fold)
    ds = load_dataset_rows()
    _, _, _, _ = None, None, None, None
    auth = train[train["source"] == "authored"]
    skf = StratifiedKFold(5, shuffle=True, random_state=SEED)
    cv_acc, cv_f1 = [], []
    for tr, te in skf.split(ds["text"], ds["label"]):
        fold_train = pd.concat([ds.iloc[tr], auth])
        fold_train = fold_train[~fold_train["key"].isin(set(ds.iloc[te]["key"]))]
        p = make_pipeline(best_C).fit(fold_train["text"], fold_train["label"])
        pr = p.predict(ds.iloc[te]["text"])
        cv_acc.append(accuracy_score(ds.iloc[te]["label"], pr))
        cv_f1.append(f1_score(ds.iloc[te]["label"], pr, labels=CLASSES,
                              average="macro", zero_division=0))

    # ---- authored challenge set (never used for training/selection)
    ch_text = [t for t, _ in CHALLENGE_SET]
    ch_lab = [l for _, l in CHALLENGE_SET]
    challenge = score(pipe, ch_text, ch_lab)

    # ---- latency of a single prediction (CPU, this machine)
    sample = test["text"].tolist()[:50]
    t0 = time.perf_counter()
    for s in sample:
        pipe.predict_proba([s])
    per_call_ms = (time.perf_counter() - t0) / len(sample) * 1000

    metrics = {
        "model": "TF-IDF(word 1-2gram + char_wb 2-5) + LogisticRegression(class_weight=balanced)",
        "note": ("Active NLP backend used because no DistilRoBERTa checkpoint "
                 "exists yet. These numbers are NOT DistilRoBERTa results."),
        "seed": SEED, "selected_C": best_C,
        "validation_macroF1_by_C": {str(k): round(v, 4) for k, v in grid.items()},
        "splits": split_report,
        "validation": val_metrics,
        "test": test_metrics,
        "cv5_dataset_rows": {"accuracy_mean": round(float(np.mean(cv_acc)), 4),
                             "accuracy_std": round(float(np.std(cv_acc)), 4),
                             "macro_f1_mean": round(float(np.mean(cv_f1)), 4),
                             "macro_f1_std": round(float(np.std(cv_f1)), 4)},
        "authored_challenge_set": challenge,
        "single_prediction_ms_cpu": round(per_call_ms, 2),
    }
    METRICS_PATH.parent.mkdir(exist_ok=True)
    MODEL_PATH.parent.mkdir(exist_ok=True)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    import sklearn
    joblib.dump({"pipeline": pipe, "classes": list(pipe.classes_),
                 "version": "tfidf-lr-1", "sklearn_version": sklearn.__version__}, MODEL_PATH)
    print(json.dumps({k: metrics[k] for k in ("selected_C", "test", "cv5_dataset_rows",
          "authored_challenge_set", "single_prediction_ms_cpu")}, indent=2)[:3500])


if __name__ == "__main__":
    main()
