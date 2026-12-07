"""Central configuration (values from the final project report, Ch. 5.3-5.4)."""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"

# NLP -------------------------------------------------------------------
NLP_BACKEND = os.getenv("DARKLENS_NLP_BACKEND", "auto")  # auto|transformer|tfidf
TFIDF_MODEL = MODELS_DIR / "nlp_tfidf.joblib"
TRANSFORMER_DIR = Path(os.getenv("DARKLENS_TRANSFORMER_DIR", MODELS_DIR / "distilroberta"))
NLP_MAX_TOKENS = 128
NLP_CLASSES = ["Neutral", "Scarcity", "Urgency", "Confirmshaming"]
NLP_AUTO_REBUILD = os.getenv("DARKLENS_NLP_AUTO_REBUILD", "1") == "1"   # retrain if saved model is unusable
CONFIRM_THRESHOLD = 0.60          # a lone finding is "confirmed" at >= 0.60

# Optional supplementary Random Forest (informational only, not scored) --
RF_MODEL = BASE_DIR / "darklens_model.pkl"
ENABLE_RF = os.getenv("DARKLENS_ENABLE_RF", "1") == "1"

# Fusion ----------------------------------------------------------------
MODULE_WEIGHTS = {"NLP": 0.40, "DOM": 0.25, "CSS": 0.20, "Behavior": 0.15}
PATTERN_SEVERITY = {          # between 0.5 and 1.0 (report 5.4)
    "scarcity": 0.70,
    "urgency": 0.80,
    "confirmshaming": 0.80,
    "preselection": 0.90,
    "interface_interference": 0.80,
    "nagging": 0.70,
    "forced_action": 1.00,
}
RISK_LEVELS = [(20, "Safe"), (50, "Low"), (80, "Medium"), (100, "High")]

# Request limits (security / DoS guard) ----------------------------------
MAX_SEGMENTS = 300
MAX_SEGMENT_CHARS = 500
MAX_LOCAL_FINDINGS = 200
MAX_EVIDENCE_ITEMS = 5

# CORS: only the extension and local tooling; override with env if needed.
ALLOWED_ORIGIN_REGEX = os.getenv(
    "DARKLENS_CORS_REGEX", r"^(chrome-extension://[a-p]{32}|http://(127\.0\.0\.1|localhost)(:\d+)?)$"
)
