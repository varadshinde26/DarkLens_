"""Performance: backend latency/memory (api_core in-process) and in-browser
engine time on a large synthetic DOM.  Numbers are from THIS machine only."""
import json, os, pathlib, resource, statistics, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "Backend")); os.chdir(ROOT / "Backend")
import api_core
from nlp_module import get_nlp
from playwright.sync_api import sync_playwright

out = {}
get_nlp(); api_core.analyze_request({"page": {"segments": [{"text": "warm up"}]}})
texts = ["Only 2 items left in stock!", "Deal ends in 00:09:57", "No thanks, I don't want to save money",
         "Add to cart", "Free delivery on orders above 499", "Customer reviews and ratings"]
def req(n): return {"page": {"segments": [{"text": f"{texts[i % 6]} {i}", "element_id": f"e{i}"} for i in range(n)]}}
for n in (10, 100, 300):
    ts = []
    for _ in range(50):
        t = time.perf_counter(); api_core.analyze_request(req(n)); ts.append((time.perf_counter() - t) * 1000)
    ts.sort()
    out[f"backend_{n}_segments_ms"] = {"mean": round(statistics.mean(ts), 1), "p95": round(ts[int(.95 * len(ts)) - 1], 1), "max": round(ts[-1], 1)}
rss0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
for _ in range(500): api_core.analyze_request(req(100))
rss1 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
out["backend_memory_MB"] = {"peak_rss_before": round(rss0), "peak_rss_after_500_requests": round(rss1)}

html = "<html><body>" + "".join(f"<div class='r'><p>Product {i} - price {i*10}</p><span>Only {i%5+1} left</span><button>Add to cart</button><a href='#'>View</a></div>" for i in range(1500)) + "</body></html>"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); pg.set_content(html)
    for f in ["util.js", "css_engine.js", "dom_engine.js", "behavior_engine.js", "collector.js"]:
        pg.add_script_tag(path=str(ROOT / "Extension" / "engines" / f))
    pg.evaluate("DarkLens.collector.init()")
    runs = [pg.evaluate("(()=>{const t=performance.now(); const d=DarkLens.collector.collect(); return [performance.now()-t, d.segments.length, document.querySelectorAll('*').length]})()") for _ in range(5)]
    out["browser_collect_large_dom"] = {"elements": runs[0][2], "segments": runs[0][1], "ms_each_run": [round(r[0]) for r in runs]}
    b.close()
json.dump(out, open(ROOT / "Backend" / "reports" / "perf.json", "w"), indent=2); print(json.dumps(out, indent=1))
