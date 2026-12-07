"""Controlled-page evaluation: runs the REAL browser engines (Chromium via
Playwright) on the seeded/clean pages, sends the payload through the real
backend logic (api_core), and scores per-module and hybrid detection.

Unit of evaluation = (page, pattern) over the 7 patterns.
  single-module config: patterns reported by that module's findings
  hybrid config:        patterns of CONFIRMED findings from all modules
Run:  python tests/run_controlled_eval.py        (from project root)
"""
import json, os, sys, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Backend"))
os.chdir(ROOT / "Backend")
from playwright.sync_api import sync_playwright
import api_core

PAGES = ROOT / "tests" / "pages"
ENG = ROOT / "Extension" / "engines"
SCRIPTS = ["util.js", "css_engine.js", "dom_engine.js", "behavior_engine.js", "collector.js"]
PATTERNS = ["scarcity", "urgency", "confirmshaming", "preselection",
            "interface_interference", "nagging", "forced_action"]
CHROMIUM = None


def run():
    gt = json.load(open(PAGES / "ground_truth.json"))["pages"]
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, spec in gt.items():
            ctx = browser.new_context(viewport={"width": 1280, "height": 800})
            page = ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.goto((PAGES / name).as_uri())
            for s in SCRIPTS:
                page.add_script_tag(path=str(ENG / s))
            page.evaluate("DarkLens.collector.init()")
            page.wait_for_timeout(spec["wait_ms"])
            payload = page.evaluate("DarkLens.collector.collect()")
            t0 = time.perf_counter()
            result = api_core.analyze_request({"page": payload})
            api_ms = (time.perf_counter() - t0) * 1000
            dets = result["backend_analysis"]["detections"]
            rows.append({"page": name, "expected": spec["patterns"],
                         "risk": result["risk"], "findings": [
                             {k: d[k] for k in ("module", "pattern", "status", "confidence", "evidence", "supported_by")}
                             for d in dets],
                         "client_ms": payload["client_timings_ms"],
                         "api_ms": round(api_ms, 1), "js_errors": errors})
            ctx.close()
        browser.close()
    return rows


def score(rows):
    cfgs = {"NLP only": ("NLP", False), "DOM only": ("DOM", False), "CSS only": ("CSS", False),
            "Behaviour only": ("Behavior", False), "Hybrid (DarkLens)": (None, True)}
    out = {}
    for label, (mod, confirmed_only) in cfgs.items():
        tp = fp = fn = tn = 0
        for r in rows:
            for pat in PATTERNS:
                truth = pat in r["expected"]
                if mod:
                    pred = any(f["module"] == mod and f["pattern"] == pat for f in r["findings"])
                else:
                    pred = any(f["pattern"] == pat and f["status"] == "confirmed" for f in r["findings"])
                tp += truth and pred; fp += (not truth) and pred
                fn += truth and (not pred); tn += (not truth) and (not pred)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        out[label] = {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": round(prec, 3),
                      "recall": round(rec, 3), "f1": round(f1, 3),
                      "fpr": round(fp / (fp + tn), 4) if fp + tn else 0.0}
    clean = [r for r in rows if not r["expected"]]
    out["_clean_pages"] = {"n": len(clean),
        "pages_with_any_confirmed_finding": [r["page"] for r in clean
            if any(f["status"] == "confirmed" for f in r["findings"])],
        "pages_not_Safe": [r["page"] for r in clean if r["risk"]["level"] != "Safe"]}
    return out


if __name__ == "__main__":
    rows = run()
    metrics = score(rows)
    rep = ROOT / "Backend" / "reports"
    rep.mkdir(exist_ok=True)
    json.dump({"pages": rows, "metrics": metrics}, open(rep / "controlled_eval.json", "w"), indent=2)
    for r in rows:
        print(f"{r['page']:28s} exp={r['expected']!s:70s} risk={r['risk']['level']}({r['risk']['score']})")
        for f in r["findings"]:
            print(f"    {f['module']:8s} {f['pattern']:24s} {f['status']:9s} {f['confidence']:5.1f}  {f['evidence'][0][:70]!r}")
        if r["js_errors"]: print("    JS ERRORS:", r["js_errors"][:2])
    print(json.dumps(metrics, indent=1))
