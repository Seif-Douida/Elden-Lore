"""
backend/api/routers/health.py

/health          liveness/readiness (polled every 15 s by the container healthcheck, so it
                 never calls out): configured LLM tiers, the ones currently skipped after a
                 failure (and for how long), the ones that are gone (404/410: retired or
                 renamed), whether the heavy singletons are ready, and the reranker's
                 state (off | ready | failed | gone | cooling | backup).
/health/models   for the uptime watcher's `models` issue: the gone models, the configured
                 tiers and, only while something is gone, the models Google offers that are
                 not configured (core/model_catalog.py, asked at most once an hour).
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from core import llm
from core.fallback import HEALTH
from core.llm import configured_tiers
from core.model_catalog import ModelCatalog, fetch_models

router = APIRouter()

CATALOG = ModelCatalog(lambda: fetch_models(llm.GOOGLE_API_KEY))


@router.get("/health")
def health(request: Request) -> dict:
    pipeline = getattr(request.app.state, "pipeline", None)
    ready = pipeline is not None and getattr(request.app.state, "generator", None) is not None
    # "off" | "ready" | "failed" | "gone" | "cooling" | "backup" (M7b: the backup model ranks);
    # any other than ready or backup means today's order, never an error
    state = getattr(pipeline, "reranker_state", None)
    return {
        "status": "ok",
        "llm_tiers": configured_tiers(),
        "llm_cooling": HEALTH.snapshot(),
        "llm_gone": HEALTH.gone(),
        "ready": ready,
        "reranker": state() if callable(state) else "off",
    }


@router.get("/health/models")
def models() -> dict:
    gone, tiers = HEALTH.gone(), configured_tiers()
    out: dict = {"gone": gone, "tiers": tiers}
    if not gone:
        return out
    configured = {t.split(":", 1)[1] for t in tiers}
    listing = CATALOG.get()
    if "error" in listing:
        out["candidates_error"] = listing["error"]
    else:
        out["candidates"] = [m for m in listing["models"] if m["id"] not in configured]
    return out
