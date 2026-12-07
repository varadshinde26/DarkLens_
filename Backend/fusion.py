"""Hybrid fusion + risk scoring (final report, Ch. 5.4).

Per module:  c_i = confidence of its strongest CONFIRMED finding x severity(pattern)
Page score:  R = 100 * (0.40*c_NLP + 0.25*c_DOM + 0.20*c_CSS + 0.15*c_Behavior)
Levels:      Safe 0-20, Low 21-50, Medium 51-80, High 81-100

A finding is "confirmed" if its own confidence >= 0.60 or another module
supports it (same element, or same pattern from a different module).
Supported findings get a noisy-OR combined confidence.  Unconfirmed findings
are kept and shown to the user as "possible" but do not raise the score.
"""
from __future__ import annotations

from typing import Dict, List

import config

PATTERN_LABELS = {
    "scarcity": "Scarcity", "urgency": "Urgency", "confirmshaming": "Confirmshaming",
    "preselection": "Preselection", "interface_interference": "Interface Interference",
    "nagging": "Nagging", "forced_action": "Forced Action",
}
MODULES = ("NLP", "DOM", "CSS", "Behavior")


def risk_level(score: float) -> str:
    s = round(score)
    for upper, name in config.RISK_LEVELS:
        if s <= upper:
            return name
    return "High"


def _supporters(f: dict, others: List[dict]) -> List[dict]:
    out = []
    for g in others:
        if g is f or g["module"] == f["module"]:
            continue
        same_el = f.get("element_id") and f.get("element_id") == g.get("element_id")
        same_pat = f["pattern"] == g["pattern"]
        if same_el or same_pat:
            out.append(g)
    return out


def fuse(findings: List[dict]) -> Dict:
    """findings: dicts with module, pattern, confidence (0..1), evidence, element_id."""
    for f in findings:
        f["own_confidence"] = float(f["confidence"])
    for f in findings:
        sup = _supporters(f, findings)
        f["supported_by"] = sorted({g["module"] for g in sup})
        if sup:
            miss = 1.0
            for c in [f["own_confidence"]] + [g["own_confidence"] for g in sup]:
                miss *= (1.0 - max(0.0, min(1.0, c)))
            f["confidence"] = round(min(0.99, 1.0 - miss), 4)
        f["severity"] = config.PATTERN_SEVERITY.get(f["pattern"], 0.5)
        f["status"] = ("confirmed" if (f["confidence"] >= config.CONFIRM_THRESHOLD
                                       or f["supported_by"]) else "possible")

    modules = {}
    for m in MODULES:
        mine = [f for f in findings if f["module"] == m and f["status"] == "confirmed"]
        best = max(mine, key=lambda f: f["confidence"] * f["severity"], default=None)
        c = round(best["confidence"] * best["severity"], 4) if best else 0.0
        modules[m] = {"weight": config.MODULE_WEIGHTS[m], "score": c,
                      "confirmed": len(mine),
                      "possible": sum(1 for f in findings
                                      if f["module"] == m and f["status"] == "possible")}
    score = 100.0 * sum(config.MODULE_WEIGHTS[m] * modules[m]["score"] for m in MODULES)
    score = round(max(0.0, min(100.0, score)), 2)
    return {"score": score, "level": risk_level(score), "modules": modules,
            "confirmed_count": sum(1 for f in findings if f["status"] == "confirmed"),
            "possible_count": sum(1 for f in findings if f["status"] == "possible")}
