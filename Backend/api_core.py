"""Framework-independent request handling for POST /analyze.

main.py (FastAPI) only validates transport and calls analyze_request().
Keeping the logic here makes it unit-testable without a web framework.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Dict, List

import config
from explain import explain
from fusion import PATTERN_LABELS, fuse
from nlp_module import NLPUnavailable, get_nlp
from text_utils import clean_text

log = logging.getLogger("darklens.api")

VALID_MODULES = {"DOM", "CSS", "Behavior"}      # NLP findings are produced here
VALID_PATTERNS = set(PATTERN_LABELS)
NLP_PATTERNS = {"Scarcity": "scarcity", "Urgency": "urgency",
                "Confirmshaming": "confirmshaming"}
NLP_MIN_REPORT = 0.50     # below this the NLP label is ignored entirely


class RequestError(ValueError):
    """Client sent an invalid payload (maps to HTTP 422/400)."""


def _num(v, default=0.0):
    try:
        f = float(v)
        return f if f == f else default      # NaN guard
    except (TypeError, ValueError):
        return default


def sanitize(raw: Any) -> Dict:
    if not isinstance(raw, dict) or not isinstance(raw.get("page", {}), dict):
        raise RequestError("body must be an object with a 'page' object")
    page = raw.get("page") or {}

    segs: List[Dict] = []
    raw_segs = page.get("segments")
    if raw_segs is None:   # backward compatibility with the v1 payload
        blocks = page.get("text_blocks") or []
        if not blocks and page.get("text"):
            blocks = str(page["text"]).splitlines()
        raw_segs = [{"text": b} for b in blocks]
    if not isinstance(raw_segs, list):
        raise RequestError("'segments' must be a list")
    seen = set()
    for s in raw_segs[: config.MAX_SEGMENTS * 3]:
        if isinstance(s, str):
            s = {"text": s}
        if not isinstance(s, dict):
            continue
        t = clean_text(s.get("text"))[: config.MAX_SEGMENT_CHARS]
        if len(t) < 2 or t.lower() in seen:
            continue
        seen.add(t.lower())
        eid = s.get("element_id")
        segs.append({"text": t, "element_id": str(eid)[:64] if eid else None})
        if len(segs) >= config.MAX_SEGMENTS:
            break

    local: List[Dict] = []
    raw_local = raw.get("local_findings") or page.get("local_findings") or []
    if not isinstance(raw_local, list):
        raise RequestError("'local_findings' must be a list")
    for f in raw_local[: config.MAX_LOCAL_FINDINGS]:
        if not isinstance(f, dict):
            continue
        module, pattern = f.get("module"), f.get("pattern")
        if module not in VALID_MODULES or pattern not in VALID_PATTERNS:
            log.debug("dropped local finding with bad module/pattern")
            continue
        ev = f.get("evidence") or []
        ev = [ev] if isinstance(ev, str) else ev
        ev = [clean_text(e)[:200] for e in ev if isinstance(e, (str, int, float))]
        eid = f.get("element_id")
        local.append({
            "module": module, "pattern": pattern,
            "confidence": max(0.0, min(1.0, _num(f.get("confidence")))),
            "evidence": [e for e in ev if e][: config.MAX_EVIDENCE_ITEMS],
            "element_id": str(eid)[:64] if eid else None,
            "details": f.get("details") if isinstance(f.get("details"), dict) else {},
        })
    return {"url": str(page.get("url") or "")[:2000],
            "title": clean_text(page.get("title"))[:300],
            "segments": segs, "local": local,
            "counts": {k: int(_num(page.get(k))) for k in
                       ("buttons", "links", "forms", "inputs", "checkboxes")},
            "text": str(page.get("text") or "")[:20000]}


def nlp_findings(segments: List[Dict], timings: Dict) -> (List[Dict], Dict):
    nlp = get_nlp()
    t0 = time.perf_counter()
    results = nlp.classify([s["text"] for s in segments])
    timings["nlp_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    found = []
    for seg, res in zip(segments, results):
        pat = NLP_PATTERNS.get(res["label"])
        if not pat or res["confidence"] < NLP_MIN_REPORT:
            continue
        found.append({"module": "NLP", "pattern": pat,
                      "confidence": res["confidence"], "evidence": [seg["text"]],
                      "element_id": seg["element_id"],
                      "details": {"class_probs": res["probs"],
                                  "backend": nlp.backend_name}})
    return found, {"backend": nlp.backend_name, "segments_classified": len(results)}


def analyze_request(raw: Any) -> Dict:
    t_start = time.perf_counter()
    req = sanitize(raw)
    timings: Dict[str, float] = {}
    warnings: List[str] = []

    nlp_found, nlp_info = [], {"backend": "none", "segments_classified": 0}
    try:
        nlp_found, nlp_info = nlp_findings(req["segments"], timings)
    except NLPUnavailable as exc:
        warnings.append(f"NLP module unavailable ({exc}); DOM/CSS/behaviour results only.")
        log.error("NLP unavailable: %s", exc)
    except Exception:       # never let the model crash the endpoint
        log.exception("NLP failure")
        warnings.append("NLP module failed; DOM/CSS/behaviour results only.")

    # collapse repeated identical NLP evidence
    uniq, seen = [], set()
    for f in sorted(nlp_found, key=lambda x: -x["confidence"]):
        key = (f["pattern"], f["evidence"][0].lower())
        if key not in seen:
            seen.add(key)
            uniq.append(f)

    findings = uniq + req["local"]
    t0 = time.perf_counter()
    fusion = fuse(findings)
    for f in findings:
        explain(f)
    timings["fusion_ms"] = round((time.perf_counter() - t0) * 1000, 2)

    findings.sort(key=lambda f: (f["status"] != "confirmed", -f["confidence"]))
    detections = []
    for i, f in enumerate(findings):
        detections.append({
            "id": f"f{i}", "pattern": f["pattern"],
            "label": PATTERN_LABELS[f["pattern"]], "module": f["module"],
            "confidence": round(f["confidence"] * 100, 1),
            "own_confidence": round(f["own_confidence"] * 100, 1),
            "severity": f["severity"], "status": f["status"],
            "evidence": f["evidence"], "element_id": f["element_id"],
            "supported_by": f["supported_by"],
            "explanation": f["explanation"], "recommendation": f["recommendation"],
            "details": f.get("details", {}),
        })

    rf = None
    if req["text"]:
        try:
            from feature_extractor import extract_features
            from ml_predictor import predict_dark_pattern
            feats = extract_features({"text": req["text"], **req["counts"]})
            rf = predict_dark_pattern(feats)
        except Exception:
            log.exception("RF failure (ignored)")

    timings["backend_total_ms"] = round((time.perf_counter() - t_start) * 1000, 1)
    log.info("analyze: segments_in=%d nlp_backend=%s nlp_findings=%d local_findings=%d "
             "level=%s score=%.1f warnings=%d ms=%.0f",
             len(req["segments"]), nlp_info.get("backend"), len(uniq), len(req["local"]),
             fusion["level"], fusion["score"], len(warnings), timings["backend_total_ms"])
    return {
        "success": True,
        "risk": {"score": fusion["score"], "level": fusion["level"]},
        "fusion": {"formula": "R = 100*(0.40*NLP + 0.25*DOM + 0.20*CSS + 0.15*Behavior)",
                   "modules": fusion["modules"], "final_score": fusion["score"],
                   "confirmed_count": fusion["confirmed_count"],
                   "possible_count": fusion["possible_count"]},
        "backend_analysis": {"total_patterns": fusion["confirmed_count"],
                             "detections": detections},
        "nlp": nlp_info,
        "ml_prediction": rf,
        "warnings": warnings,
        "timings_ms": timings,
        "page": {"url": req["url"], "title": req["title"]},
    }
