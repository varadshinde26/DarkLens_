"""FastAPI endpoint tests.  Skipped automatically when fastapi/httpx are not
installed (they could not be installed in the offline dev sandbox, so these
were NOT EXECUTED there).  Run with: pip install -r requirements-dev.txt
then  python -m unittest tests.test_api_http -v"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from fastapi.testclient import TestClient
    import main
    HAVE = True
except Exception:       # pragma: no cover
    HAVE = False


@unittest.skipUnless(HAVE, "fastapi/httpx not installed")
class HTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cm = TestClient(main.app); cls.c = cls.cm.__enter__()
    @classmethod
    def tearDownClass(cls): cls.cm.__exit__(None, None, None)
    def test_health(self):
        r = self.c.get("/health"); self.assertEqual(r.status_code, 200)
        self.assertIn("nlp_backend", r.json())
    def test_analyze_ok(self):
        r = self.c.post("/analyze", json={"page": {"segments": [{"text": "Only 2 left in stock!"}]}})
        self.assertEqual(r.status_code, 200); self.assertTrue(r.json()["success"])
    def test_analyze_invalid(self):
        self.assertEqual(self.c.post("/analyze", json={"page": {"segments": "x"}}).status_code, 422)
        self.assertEqual(self.c.post("/analyze", content=b"not json").status_code, 422)
    def test_cors_rejects_foreign_origin(self):
        r = self.c.options("/analyze", headers={"Origin": "https://evil.com", "Access-Control-Request-Method": "POST"})
        self.assertNotIn("access-control-allow-origin", r.headers)
    def test_payload_too_large(self):
        r = self.c.post("/analyze", content=b"{" + b" " * 2_100_000 + b"}", headers={"Content-Type": "application/json"})
        self.assertEqual(r.status_code, 413)

if __name__ == "__main__":
    unittest.main()
