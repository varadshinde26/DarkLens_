"""DEV/TEST HARNESS ONLY (not part of the product).
FastAPI/uvicorn cannot be installed in the offline test sandbox, so this
stdlib server exposes the SAME api_core.analyze_request logic over HTTP
(GET /health, POST /analyze on :8000) plus serves tests/pages on :8765 so the
real Chrome extension can be exercised end-to-end.  The FastAPI wrapper in
Backend/main.py is NOT exercised by this harness."""
import json, os, sys, threading, functools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer, SimpleHTTPRequestHandler
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "Backend")); os.chdir(os.path.join(ROOT, "Backend"))
import api_core
from nlp_module import get_nlp


class API(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(b)
    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in (("Access-Control-Allow-Origin", "*"), ("Access-Control-Allow-Headers", "Content-Type"),
                     ("Access-Control-Allow-Methods", "GET,POST")): self.send_header(k, v)
        self.end_headers()
    def do_GET(self):
        n = get_nlp()
        self._send(200, {"status": "healthy" if n.available else "degraded", "nlp_backend": n.backend_name})
    def do_POST(self):
        if self.path != "/analyze": return self._send(404, {"success": False, "error": "not found"})
        ln = int(self.headers.get("Content-Length", 0))
        if ln > 2_000_000: return self._send(413, {"success": False, "error": "payload too large"})
        try:
            body = json.loads(self.rfile.read(ln) or b"null")
            self._send(200, api_core.analyze_request(body))
        except (api_core.RequestError, json.JSONDecodeError) as e:
            self._send(422, {"success": False, "error": str(e)})
        except Exception as e:
            self._send(500, {"success": False, "error": "internal error"})


def start(api_port=8000, page_port=8765):
    get_nlp()
    a = ThreadingHTTPServer(("127.0.0.1", api_port), API)
    h = functools.partial(SimpleHTTPRequestHandler, directory=os.path.join(ROOT, "tests", "pages"))
    pages_dir = os.path.join(ROOT, "tests", "pages"); ext_dir = os.path.join(ROOT, "Extension")
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
        def translate_path(self, path):          # /ext/* -> Extension/ (same origin as pages)
            if path.startswith("/ext/"):
                self.directory = ext_dir; path = path[4:]
            else:
                self.directory = pages_dir
            return super().translate_path(path)
    p = ThreadingHTTPServer(("127.0.0.1", page_port), Quiet)
    for s in (a, p): threading.Thread(target=s.serve_forever, daemon=True).start()
    return a, p

if __name__ == "__main__":
    start(); print("dev harness on :8000 / :8765"); threading.Event().wait()
