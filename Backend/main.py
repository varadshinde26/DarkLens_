"""DarkLens FastAPI backend.   Run:  uvicorn main:app --host 127.0.0.1 --port 8000"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import Body, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import api_core
import config
from nlp_module import get_nlp

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("darklens.main")
MAX_BODY_BYTES = 2_000_000


@asynccontextmanager
async def lifespan(app: FastAPI):
    nlp = get_nlp()                       # load once at start-up (report 5.2)
    log.info("NLP backend: %s", nlp.backend_name)
    try:
        import ml_predictor
        ml_predictor._load()
    except Exception:
        log.warning("RF preload skipped")
    yield


app = FastAPI(title="DarkLens API", version="2.0.0", lifespan=lifespan,
              description="Explainable hybrid dark-pattern detection backend")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=config.ALLOWED_ORIGIN_REGEX,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > MAX_BODY_BYTES:
        return JSONResponse({"success": False, "error": "payload too large"}, status_code=413)
    return await call_next(request)


@app.get("/")
def root():
    return {"name": "DarkLens API", "status": "running", "version": app.version}


@app.get("/health")
def health():
    nlp = get_nlp()
    return {"status": "healthy" if nlp.available else "degraded",
            "service": "DarkLens Backend", "nlp_backend": nlp.backend_name,
            "nlp_error": nlp.load_error}


@app.post("/analyze")
def analyze(body: dict = Body(...)):
    try:
        return api_core.analyze_request(body)
    except api_core.RequestError as exc:
        return JSONResponse({"success": False, "error": str(exc)}, status_code=422)
    except Exception:
        log.exception("analysis failed")
        return JSONResponse({"success": False, "error": "internal error"}, status_code=500)
