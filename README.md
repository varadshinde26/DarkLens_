# DarkLens — Explainable Hybrid Dark-Pattern Detection (Chrome MV3 + FastAPI)

Four evidence channels → weighted fusion → explained, highlighted findings.

| Module | Where it runs | Implementation |
|---|---|---|
| NLP (Neutral/Scarcity/Urgency/Confirmshaming) | Backend | `nlp_module.py` — **active: TF-IDF + Logistic Regression**; DistilRoBERTa backend implemented but needs a checkpoint (see below) |
| DOM (preselection, forced action, countdown element) | Browser | `Extension/engines/dom_engine.js` |
| CSS (interface interference, WCAG contrast × area × opacity, threshold 4.0) | Browser | `Extension/engines/css_engine.js` |
| Behaviour (timer resets, repeated/delayed popups) | Browser | `Extension/engines/behavior_engine.js` (MutationObserver) |
| Fusion `R = 100·(0.40 NLP + 0.25 DOM + 0.20 CSS + 0.15 Behaviour)`; Safe 0–20 / Low 21–50 / Medium 51–80 / High 81–100 | Backend | `fusion.py` |

## Layout
```
Backend/   main.py (FastAPI) · api_core.py (logic) · nlp_module.py · fusion.py · explain.py · config.py
           train_nlp.py · train_distilroberta.py · nlp_data.py · models/ · reports/ · tests/ · legacy/
Extension/ manifest.json · popup.* · content.js · background.js · engines/
tests/     js_unit.test.js · run_controlled_eval.py · ui_integration.py · perf_test.py · dev_server.py · pages/
docs/      COMPLETION_REPORT.md   (audit, test cases, results, limitations, report corrections)
```

## Install & run
```bash
pip install -r Backend/requirements.txt
cd Backend && uvicorn main:app --host 127.0.0.1 --port 8000      # check http://127.0.0.1:8000/health
```
Chrome → `chrome://extensions` → Developer mode → **Load unpacked** → select `Extension/`.
Open a shop page, click the DarkLens icon → **Analyze Page**.
Keep the page open a few seconds before analysing so the behaviour engine can observe timers/popups.

## Upgrade to DistilRoBERTa (needed to match the report)
1. Open a Colab T4 runtime, upload `Backend/`, `pip install torch transformers datasets accelerate`.
2. `python train_distilroberta.py` (uses `dataset/nlp/*.csv`, the same splits as the active model).
3. Copy the produced `models/distilroberta/` back. `nlp_module` auto-selects it (`DARKLENS_NLP_BACKEND=auto`).
4. Quote only `reports/distilroberta_metrics.json` produced by that run.

## Tests
See `commands`. Full results, test-case table and limitations: `docs/COMPLETION_REPORT.md`.
