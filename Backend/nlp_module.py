"""NLP detection module: classifies short text segments into
Neutral / Scarcity / Urgency / Confirmshaming and returns class + confidence.

Backends (selected by config.NLP_BACKEND):
  transformer  DistilRoBERTa checkpoint in models/distilroberta (needs torch +
               transformers; produced by train_distilroberta.py).  UNTESTED in
               the development sandbox (torch not installable there).
  tfidf        TF-IDF + Logistic Regression (train_nlp.py).  Active default.
  auto         transformer if its checkpoint and libraries are present, else tfidf.
"""
from __future__ import annotations

import logging
import time
from typing import Dict, List

import config
from text_utils import clean_text

log = logging.getLogger("darklens.nlp")


class NLPUnavailable(RuntimeError):
    pass


class TfidfBackend:
    name = "tfidf-logreg"

    def __init__(self):
        import joblib
        import sklearn

        path = config.TFIDF_MODEL
        blob, problem = None, None
        if not path.exists():
            problem = f"model file missing: {path}"
        else:
            try:
                blob = joblib.load(path)
                saved = blob.get("sklearn_version")
                if saved != sklearn.__version__:
                    problem = (f"model saved with scikit-learn {saved}, "
                               f"installed {sklearn.__version__}")
                else:
                    blob["pipeline"].predict_proba(["smoke test"])   # must actually run
            except Exception as exc:
                problem = f"cannot use {path.name}: {exc}"
        if problem:
            blob = self._rebuild(problem)
        self.pipe = blob["pipeline"]
        self.classes = list(blob["classes"])

    @staticmethod
    def _rebuild(problem: str):
        if not config.NLP_AUTO_REBUILD:
            raise NLPUnavailable(problem)
        log.warning("%s -> rebuilding the NLP model from the bundled dataset", problem)
        try:
            import train_nlp
            t0 = time.perf_counter()
            blob = train_nlp.fit_and_save(path=config.TFIDF_MODEL)
            blob["pipeline"].predict_proba(["smoke test"])
            log.info("NLP model rebuilt in %.1f s and saved to %s",
                     time.perf_counter() - t0, config.TFIDF_MODEL)
            return blob
        except Exception as exc:
            raise NLPUnavailable(f"{problem}; automatic rebuild failed: {exc}") from exc

    def predict_proba(self, texts: List[str]):
        return self.pipe.predict_proba(texts), self.classes


class TransformerBackend:
    name = "distilroberta"

    def __init__(self):
        d = config.TRANSFORMER_DIR

        if not (d / "config.json").exists():
            raise NLPUnavailable(
                f"no DistilRoBERTa checkpoint at {d}"
            )

        try:
            import torch
            from transformers import (
                AutoModelForSequenceClassification,
                AutoTokenizer
            )
        except Exception as exc:
            raise NLPUnavailable(
                f"torch/transformers not importable: {exc}"
            ) from exc

        try:
            self.torch = torch

            self.tok = AutoTokenizer.from_pretrained(
                d,
                local_files_only=True
            )

            self.model = (
                AutoModelForSequenceClassification
                .from_pretrained(
                    d,
                    local_files_only=True
                )
                .eval()
            )

            id2label = {
                int(k): v
                for k, v in self.model.config.id2label.items()
            }

            self.classes = [
                id2label[i]
                for i in range(len(id2label))
            ]

            if sorted(self.classes) != sorted(config.NLP_CLASSES):
                raise NLPUnavailable(
                    f"checkpoint labels {self.classes} "
                    f"!= expected {config.NLP_CLASSES}"
                )

        except NLPUnavailable:
            raise

        except Exception as exc:
            raise NLPUnavailable(
                f"cannot load DistilRoBERTa checkpoint at {d}: {exc}"
            ) from exc

    def predict_proba(self, texts: List[str]):
        out = []

        with self.torch.no_grad():
            for i in range(0, len(texts), 32):
                enc = self.tok(
                    texts[i:i + 32],
                    truncation=True,
                    padding=True,
                    max_length=config.NLP_MAX_TOKENS,
                    return_tensors="pt"
                )

                out.extend(
                    self.torch.softmax(
                        self.model(**enc).logits, -1
                    ).tolist()
                )

        return out, self.classes


class NLPModule:
    def __init__(self, backend=None):
        self.backend = backend
        self.load_error = None
        if backend is None:
            self._load()

    def _load(self):
        order = {"transformer": [TransformerBackend], "tfidf": [TfidfBackend],
                 "auto": [TransformerBackend, TfidfBackend]}.get(
            config.NLP_BACKEND, [TransformerBackend, TfidfBackend])
        errors = []
        for cls in order:
            try:
                self.backend = cls()
                log.info("NLP backend loaded: %s", self.backend.name)
                return
            except NLPUnavailable as exc:
                errors.append(str(exc))
                log.warning("NLP backend %s unavailable: %s", cls.__name__, exc)
        self.load_error = "; ".join(errors)

    @property
    def available(self) -> bool:
        return self.backend is not None

    @property
    def backend_name(self) -> str:
        return self.backend.name if self.backend else "none"

    def classify(self, segments: List[str]) -> List[Dict]:
        """Return one result per input segment (order preserved)."""
        if not self.available:
            raise NLPUnavailable(self.load_error or "no NLP backend")
        texts = [clean_text(s)[:config.MAX_SEGMENT_CHARS] for s in segments]
        results = [None] * len(texts)
        idx = [i for i, t in enumerate(texts) if t]
        for i, t in enumerate(texts):
            if not t:
                results[i] = {"text": "", "label": "Neutral", "confidence": 1.0, "probs": {}}
        if idx:
            probs, classes = self.backend.predict_proba([texts[i] for i in idx])
            for i, row in zip(idx, probs):
                k = max(range(len(row)), key=row.__getitem__)
                results[i] = {"text": texts[i], "label": classes[k],
                              "confidence": round(float(row[k]), 4),
                              "probs": {c: round(float(p), 4) for c, p in zip(classes, row)}}
        return results


_instance = None


def get_nlp() -> NLPModule:
    global _instance
    if _instance is None:
        t0 = time.perf_counter()
        _instance = NLPModule()
        log.info("NLP init %.0f ms", (time.perf_counter() - t0) * 1000)
    return _instance
