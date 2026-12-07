"""UI integration test: REAL popup.html/popup.js + content.js + engines running
in Chromium over http, with a chrome.* API shim, calling the backend logic
over real HTTP (dev_server harness).  NOT a test of the real extension
install / manifest / permissions (BLOCKED: this sandbox's Chromium refuses to
load any unpacked extension, even a trivial one)."""
import functools, json, pathlib, sys, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import dev_server
from playwright.sync_api import sync_playwright

EXT = ROOT / "Extension"
OUT = ROOT / "Backend" / "reports" / "ui"; OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8765/"; POPUP = BASE + "ext/popup.html"
ENGINES = ["engines/util.js", "engines/css_engine.js", "engines/dom_engine.js",
           "engines/behavior_engine.js", "engines/collector.js", "content.js"]
results = []

CHROME_SHIM = """
(() => {
  const store = {}; const bc = new BroadcastChannel('dl'); let seq = 0; const waiting = {};
  bc.onmessage = e => { if (e.data.reply && waiting[e.data.id]) { waiting[e.data.id](e.data.value); delete waiting[e.data.id]; } };
  const call = (kind, payload) => new Promise((res, rej) => { const id = ++seq; waiting[id] = res;
      bc.postMessage({id, kind, payload}); setTimeout(() => rej(new Error('shim timeout')), 20000); });
  window.chrome = {
    tabs: { query: async () => [{id: 1, url: window.__TARGET__, title: 'Test page'}],
            sendMessage: async (id, msg) => call('send', msg) },
    scripting: { executeScript: async (o) => o.func ? [{result: await call('exec', o.func.toString())}] : [{result: null}] },
    storage: { local: {
      get: async (k) => { if (typeof k === 'string') return {[k]: store[k]}; return {...store}; },
      set: async (o) => { Object.assign(store, o); }, remove: async (k) => { delete store[k]; } } },
    runtime: { sendMessage: async () => ({}), onMessage: { addListener(){} } }
  };
})();
"""
TARGET_SIDE = """
(() => { const bc = new BroadcastChannel('dl');
  bc.onmessage = async e => { const m = e.data; if (m.reply) return; let value;
    try {
      if (m.kind === 'exec') value = JSON.parse(JSON.stringify(await (new Function('return (' + m.payload + ')'))()()));
      else value = await new Promise(res => { const r = window.__dlListener(m.payload, {}, res); if (r !== true) setTimeout(() => res({}), 80); });
    } catch (err) { value = {success: false, error: String(err)}; }
    bc.postMessage({id: m.id, reply: true, value}); };
})();
"""

def rec(tid, feature, scenario, expected, actual, ok):
    results.append({"id": tid, "feature": feature, "scenario": scenario, "expected": expected,
                    "actual": actual, "status": "PASS" if ok else "FAIL"})
    print(f"{'PASS' if ok else 'FAIL'} {tid} {scenario}: {actual}")

def scan(ctx, url, wait_ms, shot):
    target = ctx.new_page(); errs = []
    target.on("pageerror", lambda e: errs.append(str(e)))
    target.add_init_script("window.chrome={runtime:{onMessage:{addListener(fn){window.__dlListener=fn}}}};")
    target.goto(url)
    for f in ENGINES: target.add_script_tag(path=str(EXT / f))
    target.evaluate(TARGET_SIDE)
    target.wait_for_timeout(wait_ms)
    popup = ctx.new_page()
    popup.add_init_script(f"window.__TARGET__={json.dumps(url)};" + CHROME_SHIM)
    popup.goto(POPUP); popup.wait_for_timeout(300)
    t0 = time.perf_counter(); popup.click("#analyzeButton")
    popup.wait_for_timeout(1200)
    for _ in range(60):          # done = error shown, or details no longer the idle placeholder
        if popup.is_visible("#errorBox") or "Click Analyze Page" not in popup.inner_text("#details"): break
        popup.wait_for_timeout(250)
    popup.wait_for_timeout(500); ms = (time.perf_counter() - t0) * 1000
    info = {"level": popup.inner_text("#riskLevel").strip(), "score": popup.inner_text("#riskScore").strip(),
            "total": popup.inner_text("#totalDetections").strip(), "details": popup.inner_text("#details")[:500],
            "error": popup.inner_text("#errorBox").strip() if popup.is_visible("#errorBox") else "",
            "flags": target.locator("[data-darklens-flag]").count(),
            "text_hl": target.locator(".darklens-highlight").count(), "ms": round(ms), "js_errors": errs}
    target.screenshot(path=str(OUT / f"{shot}_page.png")); popup.screenshot(path=str(OUT / f"{shot}_popup.png"))
    return target, popup, info

def main():
    api, pages = dev_server.start()
    with sync_playwright() as p:
        br = p.chromium.launch(); ctx = br.new_context(viewport={"width": 1100, "height": 800})
        t, pp, i = scan(ctx, BASE + "d08_combined.html", 3500, "d08")
        rec("UI-01", "Full workflow", "Combined dark page -> click Analyze", "Medium/High, >=5 detections, elements highlighted",
            f"{i['level']} {i['score']} detections={i['total']} flags={i['flags']} text_hl={i['text_hl']} {i['ms']}ms",
            i["level"] in ("MEDIUM", "HIGH") and int(i["total"] or 0) >= 5 and (i["flags"] + i["text_hl"]) >= 3)
        rec("UI-02", "Explainability", "Popup shows module, evidence, recommendation", "'by <module>' + Recommendation",
            i["details"][:90].replace("\n", " | "), " by " in i["details"] and "ecommendation" in i["details"])
        rec("UI-03", "Page integrity", "No uncaught JS errors on page", "[]", str(i["js_errors"]), not i["js_errors"])
        pp.click("#clearHighlights"); pp.wait_for_timeout(600)
        left = t.locator("[data-darklens-flag]").count() + t.locator(".darklens-highlight").count()
        rec("UI-04", "Clear highlights", "Click Clear", "0 highlights remain", str(left), left == 0)
        t.close(); pp.close()
        t, pp, i = scan(ctx, BASE + "c01_product_clean.html", 800, "c01")
        rec("UI-05", "False positives", "Clean product page", "SAFE, 0 detections", f"{i['level']} {i['score']} detections={i['total']}", i["level"] == "SAFE" and i["total"] in ("0", ""))
        t.close(); pp.close()
        t, pp, i = scan(ctx, BASE + "d06_nagging.html", 5200, "d06")
        rec("UI-06", "Behaviour monitoring", "Popup re-appears 3x in live session", "Nagging finding listed", i["details"][:80].replace("\n", " | "), "agging" in i["details"])
        t.close(); pp.close()
        t, pp, i = scan(ctx, BASE + "d09_xss_payload.html", 300, "xss")
        fired = pp.evaluate("window.__xss === 1") or t.evaluate("window.__xss === 1")
        injected = pp.locator("#details img, #patternSummary img, #details script").count()
        rec("UI-09", "Security: XSS", "Page text containing <img onerror>/<script> is analysed", "rendered as text; no script runs, no injected elements",
            f"script_fired={fired} injected_elements={injected} detections={i['total']}", (not fired) and injected == 0 and i["total"] not in ("0", ""))
        t.close(); pp.close()
        scores = []
        for _ in range(5):
            t, pp, i = scan(ctx, BASE + "d02_scarcity.html", 300, "d02"); scores.append(i["score"]); t.close(); pp.close()
        rec("UI-07", "Consistency", "Repeat scan x5, same page", "identical non-zero score", str(scores), len(set(scores)) == 1 and scores[0] not in ("0", "0.0"))
        api.shutdown(); api.server_close(); time.sleep(0.3)
        t, pp, i = scan(ctx, BASE + "d02_scarcity.html", 300, "backend_down")
        rec("UI-08", "Negative: backend down", "Stop backend then Analyze", "clear error message, no crash", i["error"][:90].replace("\n", " "), bool(i["error"]))
        t.close(); pp.close(); br.close()
    json.dump(results, open(OUT / "ui_results.json", "w"), indent=2)
    print(sum(r["status"] == "PASS" for r in results), "/", len(results), "passed")

if __name__ == "__main__":
    main()
