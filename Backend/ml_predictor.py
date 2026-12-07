"""Supplementary Random Forest (page-level engineered features).

Status: EXPERIMENTAL / informational.  It was trained on short text snippets
(all DOM features = 0), so page-level inputs are out-of-distribution; its
output is therefore reported to the UI but NOT used in the risk score.
Loaded lazily; any failure disables it instead of breaking the API.
"""
from __future__ import annotations

import logging
from typing import Optional

import config

log = logging.getLogger("darklens.rf")

FEATURE_COLUMNS = [
    "urgency_keyword_count", "scarcity_keyword_count", "confirmshaming_keyword_count",
    "promotional_keyword_count", "addon_keyword_count", "countdown_present",
    "button_count", "link_count", "form_count", "input_count", "checkbox_count",
    "checkbox_addon_signal", "form_required_signal", "word_count", "character_count",
]
_model = None
_failed = False


def _load():
    global _model, _failed
    if _model is not None or _failed or not config.ENABLE_RF:
        return _model
    try:
        import joblib
        _model = joblib.load(config.RF_MODEL)
        log.info("Random Forest loaded")
    except Exception as exc:
        _failed = True
        log.warning("Random Forest disabled: %s", exc)
    return _model


def predict_dark_pattern(features: dict) -> Optional[dict]:
    model = _load()
    if model is None:
        return None
    import pandas as pd
    X = pd.DataFrame([{c: features.get(c, 0) for c in FEATURE_COLUMNS}],
                     columns=FEATURE_COLUMNS)
    p = model.predict_proba(X)[0]
    pred = int(model.predict(X)[0])
    return {"prediction": pred,
            "label": "Dark Pattern" if pred else "Not Dark Pattern",
            "confidence": round(float(p[pred]), 4),
            "dark_pattern_probability": round(float(p[1]), 4),
            "not_dark_pattern_probability": round(float(p[0]), 4),
            "used_in_risk_score": False,
            "note": "Experimental page-level model; informational only."}
