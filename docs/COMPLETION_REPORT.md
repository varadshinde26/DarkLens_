# DarkLens — Completion Report (measured results only)

Environment of all runs: Linux sandbox, Python 3.12, scikit-learn, Node 24, Chromium 158 (Playwright), **no network, no GPU, no torch/transformers/FastAPI**.
Nothing below is copied from the project report PDF; every number comes from `Backend/reports/` and `Backend/reports/logs/`.

## 1. Key decisions (made because DistilRoBERTa did not exist)
| Decision | Reason |
|---|---|
| NLP runs on **TF-IDF + Logistic Regression** (4 classes) behind a pluggable interface; a DistilRoBERTa backend + Colab training script are included but **not executed** | torch/GPU/network unavailable; a measurable model was needed for a working system |
| Legacy keyword analyzer (`legacy/analyzer.py`) retired | It treated words like "only/left/must/premium" as detections (false-positive source) and inferred DOM/CSS patterns from text |
| Random Forest kept but **informational only, not in the risk score** | Trained on short snippets with DOM features = 0; page-level input is out of distribution |
| DOM/CSS/Behaviour engines now run in the browser (report Ch. 4); backend does NLP + fusion + explanations | Matches the report's architecture |
| Fusion weights, levels, 0.60 confirmation rule, WCAG prominence ratio (threshold 4.0) taken from the report | Latest decision document |
| Manifest permissions reduced to `activeTab, scripting, storage` + localhost backend | Removed `tabs` and `<all_urls>` host access |

## 2. Requirement → implementation checklist
| Requirement | Status | Evidence |
|---|---|---|
| MV3 extension, popup, service worker | Implemented; **real install BLOCKED in sandbox** | manifest valid JSON; popup/content tested via shim |
| 4-class NLP | Implemented (TF-IDF+LR active) | §4 |
| DistilRoBERTa | **Code written, NOT run / no checkpoint** | `train_distilroberta.py`, `TransformerBackend` |
| DOM engine | Implemented | JS unit + controlled pages |
| CSS engine | Implemented | JS unit + controlled pages |
| Behaviour engine (MutationObserver) | Implemented | d01, d06, UI-06 |
| Fusion + levels | Implemented | 9 fusion unit tests |
| Explanations + highlighting + popup | Implemented | UI-01…UI-04 |
| Local history / dashboard | Pre-existing code, **not re-tested** | NOT TESTED |
| Privacy: only text segments leave browser | Implemented: payload = short text segments (≤200 chars, ≤300) + locally computed findings; full page text is no longer sent, so the informational Random Forest is effectively off | code review |
| <2 s per page | Backend 20 ms (300 segments), browser extraction ~50–64 ms on 7.5k elements; **no real-site measurement** | §6 |
| >90% NLP accuracy | 97.7% on own test split (n=173) — see caveats | §4 |
| Effect on user decisions | Not in scope / no user study | — |

## 3. Test cases (all statuses are real)
| ID | Feature | Scenario | Expected | Actual | Status |
|---|---|---|---|---|---|
| BU-01..41 | Backend | `python -m unittest discover` (text utils, NLP, fusion, API, security) | all pass | 41 run: 36 pass, 5 skipped (FastAPI missing) | PASS (36) / BLOCKED (5) |
| BU-NLP | NLP | known Scarcity/Urgency/Confirmshaming/Neutral strings; empty; 5000-char input; order preserved | correct labels, probs sum to 1 | as expected | PASS |
| BU-NEG | NLP | missing model file / corrupted pickle | graceful degrade, no crash | `available=False`, API returns local findings + warning | PASS |
| BU-FUS | Fusion | formula, level boundaries 20/21/50/51/80/81, possible≠scored, support, cap 0.99 | per report | as expected | PASS |
| BU-API | API core | non-object body, bad types, unknown module/pattern, NaN/oversize confidence, >300 segments, v1 legacy payload | 422/clamped/dropped | as expected | PASS |
| BU-SEC | Security | CORS regex accepts extension/localhost, rejects evil origins; no secrets in source | pass | pass | PASS |
| JS-01..18 | Engines (Node) | WCAG contrast, colour parsing, timers, prominence threshold 3.99/4.0, label classification, gating regex, reset detection | pass | 18/18 | PASS |
| CE-01..15 | Engines in Chromium | 8 seeded + 7 clean pages through real engines + backend logic | seeded patterns found, clean = Safe | §5 | PASS |
| UI-01 | Full workflow | combined dark page → Analyze | Medium/High, ≥5 detections, highlights | MEDIUM 79.2, 8 detections, 4 element + 3 text highlights | PASS |
| UI-02 | Explainability | module, evidence, recommendation shown | present | present | PASS |
| UI-03 | Page integrity | no uncaught JS error | none | none | PASS |
| UI-04 | Clear highlights | click Clear | 0 left | 0 | PASS |
| UI-05 | False positive | clean product page | SAFE, 0 | SAFE 0.0, 0 | PASS |
| UI-06 | Behaviour | popup re-appears 3× | Nagging finding | Nagging 85% by Behavior | PASS |
| UI-07 | Consistency | 5 repeats | identical | 28.0 ×5 | PASS |
| UI-08 | Negative | backend stopped | visible error | "Backend Offline …" (after bug fix) | PASS |
| UI-09 | Security XSS | page text with `<img onerror>`/`<script>` | no execution | not fired, 0 injected elements | PASS |
| PF-01 | Performance | 50 runs each: 10/100/300 segments | — | mean 2.1 / 7.1 / 20.0 ms (p95 2.7 / 9.2 / 24.6) | PASS |
| PF-02 | Stability | 500 requests | no memory growth | RSS 154 MB → 154 MB | PASS |
| PF-03 | Browser cost | collect() on 7,508-element DOM, 5 runs | — | 49–64 ms, 300 segments | PASS |
| FA-01 | FastAPI | server start, /health, /analyze, CORS, 413 | pass | `tests/test_api_http.py` written, **not executed** | BLOCKED |
| EX-01 | Real extension | load unpacked, toolbar popup, `activeTab` grant, service worker | works | even a trivial extension failed to load in this sandbox's Chromium | BLOCKED |
| EX-02 | Live websites (Amazon.in etc.) | scan real sites | — | not run | NOT TESTED |
| NL-01 | DistilRoBERTa | train / inference | >90% | no torch/GPU | BLOCKED |
| LG-01 | Hindi/mixed language, Shadow DOM, canvas | — | — | not run | NOT TESTED |

## 4. NLP evaluation (offline, `reports/nlp_metrics.json`, seed 42)
Model: TF-IDF (word 1–2 + char 2–5) + LogisticRegression(balanced, C=10 chosen on validation).
Data: 1,846 cleaned rows from `dataset.tsv` (Neutral 1134, Scarcity 298, Urgency 201, Confirmshaming 90*) → train 1,501 (includes 123 authored rows), val 172, test 173. Train/test text overlap: 0.
\*Confirmshaming rows were selected from the dataset's "Misdirection" category by a phrase regex (the raw data has no such label).

| Test set (n=173) | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| Neutral | 0.983 | 0.991 | 0.987 | 114 |
| Scarcity | 0.933 | 0.933 | 0.933 | 30 |
| Urgency | 1.000 | 0.950 | 0.974 | 20 |
| Confirmshaming | 1.000 | 1.000 | 1.000 | 9 |
| **Accuracy 0.977 · macro-F1 0.974** | | | | |

5-fold CV on dataset rows: accuracy 0.983 ± 0.003, macro-F1 0.978 ± 0.002. Separate authored challenge set (n=36, never used for training/selection): accuracy 0.917, macro-F1 0.921.
**Caveats:** the public data is highly templated (many near-identical snippets), Confirmshaming has only 9 test samples, so these scores almost certainly overstate real-page accuracy. The 36-item challenge set was written by the developer assistant and is only a sanity check.

## 5. Controlled-page evaluation (`reports/controlled_eval.json`)
15 pages (8 seeded incl. one with 5 patterns, 7 clean) written by the developer assistant; unit = (page, pattern) over 7 patterns.
| Config | TP | FP | FN | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|---|---|
| NLP only | 6 | 2 | 6 | 0.75 | 0.50 | 0.60 | 2.2% |
| DOM only | 5 | 0 | 7 | 1.00 | 0.42 | 0.59 | 0% |
| CSS only | 2 | 0 | 10 | 1.00 | 0.17 | 0.29 | 0% |
| Behaviour only | 3 | 0 | 9 | 1.00 | 0.25 | 0.40 | 0% |
| **Hybrid** | 12 | 0 | 0 | 1.00 | 1.00 | 1.00 | 0% |

All 7 clean pages: no confirmed finding, level Safe. **Interpretation limits:** tiny suite, authored by the same party that wrote the rules; one false-positive (Forced-Action regex on "Sign in to see your order history") was found by this suite and fixed, so the suite influenced the rules. A perfect score here must not be quoted as real-world performance. The trend (hybrid > any single module) is the only conclusion supported.

## 6. Performance (this machine only; `reports/perf.json`)
Backend (in-process, excludes HTTP): mean 2.1 / 7.1 / 20.0 ms for 10 / 100 / 300 segments; single NLP prediction ≈ 1 ms. Browser extraction on a 7,508-element page: 49–64 ms. No live-site timing, no extension memory/CPU measurement.

## 7. Bugs found and resolved
1. **Error box never displayed** (pre-existing): CSS class `hidden` overrode inline style, so "Backend Offline" was invisible — fixed in `showError/hideError`.
2. Popup bypassed the content script's extraction, so structure/style/behaviour evidence never existed — replaced by `DarkLens.collector`.
3. Backend received only counts; DOM/CSS/behaviour claims in the docs were unsupported — engines built, payload changed to segments + local findings.
4. Fusion used 0.4·rules + 0.6·RF with 40/70 cut-offs — replaced by report formula and four levels.
5. Keyword analyzer false positives — retired (kept in `legacy/`).
6. Forced-Action regex matched "Sign in to see…" — narrowed (found by CE-c07).
7. `requirements.txt` lacked scikit-learn, pandas, joblib; model loaded at import via a relative path; `commands` hard-coded `D:\DarkLens` — fixed.
8. CORS `*` with credentials; `tabs` + `<all_urls>` permissions — restricted.
9. RF page-level skew influenced the score — demoted to informational.

## 8. Known limitations
- DistilRoBERTa not built or measured; report text claiming it must be changed (§9).
- Real extension install, `activeTab` behaviour with the narrowed manifest, and the FastAPI server were **not run** — test them with `commands` on your machine first.
- Hybrid fusion as specified can rate a single confirmed finding "Safe" (e.g. lone preselection ⇒ 18/100; forced action alone ⇒ 18) because DOM weight is 0.25. This follows the report formula; consider lowering level cut-offs or adding a per-finding floor — needs your decision.
- Cross-module support also fires on the same pattern anywhere on the page, looser than "same element".
- Behaviour engine only sees changes after the page loaded and the script ran; short windows miss slow timers. Pages opened before installing the extension get engines injected on first Analyze (no history).
- Segments >200 chars are skipped; English only; Shadow DOM/iframes/canvas not inspected.
- Preselection/countdown/popup heuristics are keyword and geometry based; unusual real sites will produce misses and false alarms.
- Local history/dashboard code untouched and untested.

## 9. Project-report statements that are NOT supported by this project and must be corrected
- Model: "fine-tuned DistilRoBERTa… 4,800 segments… 91.9% accuracy, macro-F1 0.92, 480 test segments" — no such model/data/log exists. Current measured model and data: §4.
- Table 12.2 / Figure 12.1, "40 controlled pages, 156 instances", "hybrid F1 0.89", "25 live sites, mean 0.96 s, p95 1.71 s", "38 MB memory, 2–3% CPU", "93% of 150 explanations correct", Figure 12.3 popup values — not reproduced; replace with §5–§6 or measure them yourself.
- "Sent to the FastAPI /analyze over HTTPS" — current setup is HTTP on localhost.
- Ch. 8.3 "mark as wrong / pause DarkLens / turn off" and the "extension help page" — not implemented.
- Ch. 7.3 caching/batching of unchanged pages — not implemented (one request per Analyze).
