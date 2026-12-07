"""Backend unit + integration tests (stdlib unittest; also run by pytest).
Run:  python -m unittest discover -s tests -v     (from Backend/)"""
import json, os, shutil, sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config, fusion, api_core, nlp_module, text_utils


def F(module, pattern, conf, eid=None, ev=("x",)):
    return {"module": module, "pattern": pattern, "confidence": conf,
            "evidence": list(ev), "element_id": eid}


class TextUtils(unittest.TestCase):
    def test_none_and_nonstr(self):
        self.assertEqual(text_utils.clean_text(None), "")
        self.assertEqual(text_utils.clean_text(123), "123")
    def test_whitespace_control_chars_and_quotes(self):
        self.assertEqual(text_utils.clean_text("  a\n\t b\x00c  "), "a b c")
        self.assertEqual(text_utils.clean_text("don\u2019t"), "don't")


class NLP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nlp = nlp_module.NLPModule()
    def test_model_loaded(self):
        self.assertTrue(self.nlp.available)
    def test_expected_classes(self):
        cases = {"Only 2 items left!": "Scarcity",
                 "Deal ends in 00:09:57": "Urgency",
                 "No thanks, I don't want to save money": "Confirmshaming",
                 "Add to cart": "Neutral"}
        res = self.nlp.classify(list(cases))
        for r, exp in zip(res, cases.values()):
            self.assertEqual(r["label"], exp, r)
            self.assertTrue(0.0 <= r["confidence"] <= 1.0)
            self.assertAlmostEqual(sum(r["probs"].values()), 1.0, places=2)
    def test_empty_and_whitespace(self):
        res = self.nlp.classify(["", "   ", None])
        self.assertTrue(all(r["label"] == "Neutral" for r in res))
    def test_very_long_input_truncated(self):
        res = self.nlp.classify(["only 2 left " * 500])
        self.assertEqual(len(res), 1)
    def test_order_preserved(self):
        res = self.nlp.classify(["Add to cart", "Only 1 left", "Add to cart"])
        self.assertEqual([r["label"] for r in res], ["Neutral", "Scarcity", "Neutral"])
    def _with_model(self, path, rebuild):
        saved = (
            config.TFIDF_MODEL,
            config.NLP_AUTO_REBUILD,
            config.NLP_BACKEND
        )

        config.TFIDF_MODEL = path
        config.NLP_AUTO_REBUILD = rebuild
        config.NLP_BACKEND = "tfidf"

        return saved

    def _restore(self, saved):
        (
            config.TFIDF_MODEL,
            config.NLP_AUTO_REBUILD,
            config.NLP_BACKEND
        ) = saved
    def test_missing_model_degrades_without_rebuild(self):
        saved = self._with_model(config.TFIDF_MODEL.with_name("does_not_exist.joblib"), False)
        try:
            m = nlp_module.NLPModule()
            self.assertFalse(m.available)
            with self.assertRaises(nlp_module.NLPUnavailable):
                m.classify(["x"])
        finally:
            self._restore(saved)
    def test_corrupted_model_degrades_without_rebuild(self):
        tmp = tempfile.mkdtemp(); bad = os.path.join(tmp, "bad.joblib")
        with open(bad, "wb") as fh:
            fh.write(b"not a pickle")
        saved = self._with_model(type(config.TFIDF_MODEL)(bad), False)
        try:
            self.assertFalse(nlp_module.NLPModule().available)
        finally:
            self._restore(saved); shutil.rmtree(tmp)
    def test_corrupted_model_self_heals(self):
        tmp = tempfile.mkdtemp(); bad = os.path.join(tmp, "bad.joblib")
        with open(bad, "wb") as fh:
            fh.write(b"not a pickle")
        saved = self._with_model(type(config.TFIDF_MODEL)(bad), True)
        try:
            m = nlp_module.NLPModule()
            self.assertTrue(m.available)
            self.assertEqual(m.classify(["Only 2 items left!"])[0]["label"], "Scarcity")
        finally:
            self._restore(saved); shutil.rmtree(tmp)
    def test_sklearn_version_mismatch_self_heals(self):
        """Regression: a model pickled by another scikit-learn version crashed every request."""
        import joblib
        tmp = tempfile.mkdtemp(); path = type(config.TFIDF_MODEL)(os.path.join(tmp, "m.joblib"))
        blob = joblib.load(config.TFIDF_MODEL); blob["sklearn_version"] = "0.0.1"
        joblib.dump(blob, path)
        saved = self._with_model(path, True)
        try:
            m = nlp_module.NLPModule()
            self.assertTrue(m.available)
            self.assertEqual(joblib.load(path)["sklearn_version"], __import__("sklearn").__version__)
            self.assertEqual(m.classify(["Deal ends in 00:09:57"])[0]["label"], "Urgency")
        finally:
            self._restore(saved); shutil.rmtree(tmp)
    def test_unusable_pipeline_self_heals(self):
        """Same version string but pipeline cannot predict (e.g. AttributeError) -> rebuilt."""
        import joblib, sklearn
        tmp = tempfile.mkdtemp(); path = type(config.TFIDF_MODEL)(os.path.join(tmp, "m.joblib"))
        joblib.dump({"pipeline": object(), "classes": ["a"], "sklearn_version": sklearn.__version__}, path)
        saved = self._with_model(path, True)
        try:
            m = nlp_module.NLPModule()
            self.assertTrue(m.available)
            self.assertEqual(m.classify(["Only 1 left in stock"])[0]["label"], "Scarcity")
        finally:
            self._restore(saved); shutil.rmtree(tmp)
    def test_version_mismatch_without_rebuild_is_refused(self):
        import joblib
        tmp = tempfile.mkdtemp(); path = type(config.TFIDF_MODEL)(os.path.join(tmp, "m.joblib"))
        blob = joblib.load(config.TFIDF_MODEL); blob["sklearn_version"] = "0.0.1"; joblib.dump(blob, path)
        saved = self._with_model(path, False)
        try:
            self.assertFalse(nlp_module.NLPModule().available)
        finally:
            self._restore(saved); shutil.rmtree(tmp)
    def test_transformer_backend_absent_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(config, "NLP_BACKEND", "auto"), \
                 patch.object(
                     config,
                     "TRANSFORMER_DIR",
                     type(config.TRANSFORMER_DIR)(tmp)
                 ):

                m = nlp_module.NLPModule()

                self.assertTrue(m.available)
                self.assertEqual(m.backend_name, "tfidf-logreg")

                result = m.classify(["Only 2 items left!"])
                self.assertEqual(result[0]["label"], "Scarcity")

class TransformerTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with patch.object(config, "NLP_BACKEND", "transformer"):
            cls.nlp = nlp_module.NLPModule()

    def test_transformer_model_loaded(self):
        self.assertTrue(
            self.nlp.available,
            self.nlp.load_error
        )
        self.assertEqual(
            self.nlp.backend_name,
            "distilroberta"
        )

    def test_transformer_expected_classes(self):
        cases = {
            "Welcome to our online store.": "Neutral",
            "Only 2 items left in stock!": "Scarcity",
            "Hurry! Offer expires in 5 minutes!": "Urgency",
            "No thanks, I prefer wasting money.": "Confirmshaming"
        }

        results = self.nlp.classify(list(cases))

        for result, expected in zip(results, cases.values()):
            self.assertEqual(result["label"], expected)
            self.assertTrue(
                0.0 <= result["confidence"] <= 1.0
            )
            self.assertAlmostEqual(
                sum(result["probs"].values()),
                1.0,
                places=2
            )

    def test_auto_prefers_transformer(self):
        with patch.object(config, "NLP_BACKEND", "auto"):
            m = nlp_module.NLPModule()

            self.assertTrue(m.available)
            self.assertEqual(
                m.backend_name,
                "distilroberta"
            )

    def test_corrupted_transformer_falls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = type(config.TRANSFORMER_DIR)(tmp)

            (path / "config.json").write_text(
                "invalid json",
                encoding="utf-8"
            )

            with patch.object(config, "NLP_BACKEND", "auto"), \
                 patch.object(config, "TRANSFORMER_DIR", path):

                m = nlp_module.NLPModule()

                self.assertTrue(m.available)
                self.assertEqual(
                    m.backend_name,
                    "tfidf-logreg"
                )

    def test_transformer_only_missing_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = type(config.TRANSFORMER_DIR)(tmp)

            with patch.object(config, "NLP_BACKEND", "transformer"), \
                 patch.object(config, "TRANSFORMER_DIR", path):

                m = nlp_module.NLPModule()

                self.assertFalse(m.available)
                self.assertEqual(m.backend_name, "none")
                self.assertIsNotNone(m.load_error)

                with self.assertRaises(nlp_module.NLPUnavailable):
                    m.classify(["Only 2 items left!"])

    def test_both_backends_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = type(config.TRANSFORMER_DIR)(tmp)

            with patch.object(config, "NLP_BACKEND", "auto"), \
                 patch.object(config, "TRANSFORMER_DIR", path), \
                 patch.object(
                     config,
                     "TFIDF_MODEL",
                     path / "missing.joblib"
                 ), \
                 patch.object(config, "NLP_AUTO_REBUILD", False):

                m = nlp_module.NLPModule()

                self.assertFalse(m.available)
                self.assertEqual(m.backend_name, "none")
                self.assertIsNotNone(m.load_error)
class Fusion(unittest.TestCase):
    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(config.MODULE_WEIGHTS.values()), 1.0)
    def test_no_findings_is_safe(self):
        r = fusion.fuse([])
        self.assertEqual((r["score"], r["level"]), (0.0, "Safe"))
    def test_level_boundaries(self):
        for s, lv in [(0, "Safe"), (20, "Safe"), (20.4, "Safe"), (21, "Low"), (50, "Low"),
                      (51, "Medium"), (80, "Medium"), (81, "High"), (100, "High")]:
            self.assertEqual(fusion.risk_level(s), lv, s)
    def test_single_nlp_formula(self):
        r = fusion.fuse([F("NLP", "scarcity", 0.9)])
        self.assertAlmostEqual(r["score"], 100 * 0.40 * 0.9 * 0.70, places=1)
    def test_possible_does_not_raise_score(self):
        r = fusion.fuse([F("NLP", "urgency", 0.55)])
        self.assertEqual(r["score"], 0.0)
        self.assertEqual(r["possible_count"], 1)
    def test_support_same_element_confirms(self):
        fs = [F("NLP", "urgency", 0.55, "a"), F("Behavior", "urgency", 0.9, "a")]
        r = fusion.fuse(fs)
        self.assertEqual(r["confirmed_count"], 2)
        self.assertGreater(fs[0]["confidence"], 0.55)
        self.assertEqual(fs[0]["supported_by"], ["Behavior"])
    def test_all_modules_max(self):
        fs = [F("NLP", "forced_action", 1.0), F("DOM", "forced_action", 1.0),
              F("CSS", "forced_action", 1.0), F("Behavior", "forced_action", 1.0)]
        r = fusion.fuse(fs)
        self.assertEqual(r["level"], "High")
        self.assertLessEqual(r["score"], 100)
    def test_confidence_capped(self):
        fs = [F("NLP", "urgency", 1.0, "a"), F("DOM", "urgency", 1.0, "a")]
        fusion.fuse(fs)
        self.assertLessEqual(max(f["confidence"] for f in fs), 0.99)


PAGE = {"url": "http://t", "title": "T", "segments": [
    {"text": "Deal ends in 00:09:57", "element_id": "e1"},
    {"text": "Only 2 items left in stock!", "element_id": "e2"},
    {"text": "No thanks, I don't like saving money", "element_id": "e3"},
    {"text": "Add to cart", "element_id": "e4"}]}


class API(unittest.TestCase):
    def run_req(self, body):
        return api_core.analyze_request(body)
    def test_full_flow(self):
        r = self.run_req({"page": PAGE, "local_findings": [
            {"module": "Behavior", "pattern": "urgency", "confidence": 0.9, "element_id": "e1", "evidence": ["reset"]},
            {"module": "DOM", "pattern": "preselection", "confidence": 0.9, "element_id": "e9", "evidence": ["checked"]},
            {"module": "CSS", "pattern": "interface_interference", "confidence": 0.85, "element_id": "e3", "evidence": ["9x"]}]})
        self.assertTrue(r["success"])
        self.assertIn(r["risk"]["level"], ("Medium", "High"))
        mods = {d["module"] for d in r["backend_analysis"]["detections"]}
        self.assertEqual(mods, {"NLP", "DOM", "CSS", "Behavior"})
        for d in r["backend_analysis"]["detections"]:
            for k in ("pattern", "confidence", "evidence", "explanation", "recommendation", "module", "status"):
                self.assertIn(k, d)
    def test_clean_page_is_safe(self):
        r = self.run_req({"page": {"segments": [{"text": "Add to cart"}, {"text": "Men's running shoes"}, {"text": "Contact us"}]}})
        self.assertEqual(r["risk"]["level"], "Safe")
        self.assertEqual(r["backend_analysis"]["total_patterns"], 0)
    def test_empty_page(self):
        r = self.run_req({"page": {}})
        self.assertEqual(r["risk"]["score"], 0.0)
    def test_legacy_v1_payload(self):
        r = self.run_req({"page": {"text": "Only 2 left\nAdd to cart", "text_blocks": ["Only 2 left in stock!"]}, "detections": []})
        self.assertTrue(r["success"])
    def test_rejects_non_object(self):
        for bad in (None, [], "x", 5):
            with self.assertRaises(api_core.RequestError):
                self.run_req(bad)
    def test_rejects_bad_segments_type(self):
        with self.assertRaises(api_core.RequestError):
            self.run_req({"page": {"segments": "nope"}})
    def test_bad_local_findings_type(self):
        with self.assertRaises(api_core.RequestError):
            self.run_req({"page": {}, "local_findings": "nope"})
    def test_unknown_module_or_pattern_dropped(self):
        r = self.run_req({"page": {}, "local_findings": [
            {"module": "EVIL", "pattern": "urgency", "confidence": 1},
            {"module": "DOM", "pattern": "<script>", "confidence": 1}, "junk", None]})
        self.assertEqual(r["backend_analysis"]["detections"], [])
    def test_confidence_clamped_and_nan(self):
        r = self.run_req({"page": {}, "local_findings": [
            {"module": "DOM", "pattern": "preselection", "confidence": 9, "evidence": ["a"]},
            {"module": "DOM", "pattern": "forced_action", "confidence": float("nan")}]})
        for d in r["backend_analysis"]["detections"]:
            self.assertLessEqual(d["confidence"], 100)
    def test_limits_enforced(self):
        segs = [{"text": f"Only {i} left in stock"} for i in range(1000)]
        s = api_core.sanitize({"page": {"segments": segs}})
        self.assertLessEqual(len(s["segments"]), config.MAX_SEGMENTS)
        s = api_core.sanitize({"page": {"segments": [{"text": "x" * 5000}]}})
        self.assertLessEqual(len(s["segments"][0]["text"]), config.MAX_SEGMENT_CHARS)
    def test_html_in_evidence_is_data_not_rendered(self):
        r = self.run_req({"page": {}, "local_findings": [
            {"module": "DOM", "pattern": "preselection", "confidence": 0.9,
             "evidence": ["<img src=x onerror=alert(1)>"]}]})
        self.assertIn("<img", r["backend_analysis"]["detections"][0]["evidence"][0])  # raw string; UI escapes
    def test_nlp_down_still_returns_local(self):
        old_instance = nlp_module._instance

        with tempfile.TemporaryDirectory() as tmp:
            missing = type(config.TFIDF_MODEL)(tmp) / "missing.joblib"

            with patch.object(config, "NLP_BACKEND", "tfidf"), \
                 patch.object(config, "TFIDF_MODEL", missing), \
                 patch.object(config, "NLP_AUTO_REBUILD", False):

                try:
                    nlp_module._instance = nlp_module.NLPModule()

                    self.assertFalse(nlp_module._instance.available)

                    r = self.run_req({
                        "page": PAGE,
                        "local_findings": [
                            {
                                "module": "DOM",
                                "pattern": "preselection",
                                "confidence": 0.9,
                                "evidence": ["c"]
                            }
                        ]
                    })

                    self.assertTrue(r["warnings"])

                    self.assertEqual(
                        {
                            d["module"]
                            for d in r["backend_analysis"]["detections"]
                        },
                        {"DOM"}
                    )

                finally:
                    nlp_module._instance = old_instance
    def test_json_serialisable(self):
        json.dumps(self.run_req({"page": PAGE}))
    def test_repeat_stability(self):
        scores = {self.run_req({"page": PAGE})["risk"]["score"] for _ in range(20)}
        self.assertEqual(len(scores), 1)
    def test_url_and_title_are_truncated(self):
        r = self.run_req({"page": {"url": "u" * 9999, "title": "t" * 9999}})
        self.assertLessEqual(len(r["page"]["url"]), 2000)


class Security(unittest.TestCase):
    def test_cors_regex(self):
        import re
        rx = re.compile(config.ALLOWED_ORIGIN_REGEX)
        for ok in ("chrome-extension://" + "a" * 32, "http://127.0.0.1:8000", "http://localhost:3000"):
            self.assertTrue(rx.match(ok), ok)
        for bad in ("https://evil.com", "http://127.0.0.1.evil.com", "chrome-extension://short",
                    "chrome-extension://" + "z" * 32, "http://evil.com/http://127.0.0.1"):
            self.assertFalse(rx.match(bad), bad)
    def test_no_secrets_in_source(self):
        import pathlib, re
        root = pathlib.Path(config.BASE_DIR).parent
        skip = {".git", ".venv", "venv", "env", "site-packages", "node_modules", "__pycache__", "reports"}
        pat = re.compile(r"(api[_-]?key|secret|password|token)\s*[=:]\s*['\"][^'\"]{6,}", re.I)
        hits = [str(p) for p in root.rglob("*")
                if p.suffix in (".py", ".js", ".json", ".html") and not (skip & set(p.parts))
                and pat.search(p.read_text(errors="ignore"))]
        self.assertEqual(hits, [])


class RF(unittest.TestCase):
    def test_rf_optional_and_valid(self):
        import ml_predictor
        out = ml_predictor.predict_dark_pattern({"word_count": 10, "character_count": 50})
        if out is not None:
            self.assertIn(out["label"], ("Dark Pattern", "Not Dark Pattern"))
            self.assertFalse(out["used_in_risk_score"])


if __name__ == "__main__":
    unittest.main()
