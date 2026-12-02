"""
backend/core/model_catalog.py

The models Google currently offers, for the `models` issue the uptime watcher opens when a
configured model is gone (core/fallback.py, /health/models): the maintainer sees the
replacements without looking them up.

    fetch_models(api_key)   models.list, filtered to what a tier can use:
                            gemini-*/gemma-* with generateContent (text) or createDecision
    ModelCatalog(fetch)     the same, asked at most once an hour (a failure: once per 5 min),
                            so a public endpoint can never make us call Google more often

models.list costs no generation quota. On 2026-12-02 it listed 67 models, most of them
unusable here (speech, image, embedding, live/bidi, agents); the filter keeps ~25.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

import httpx

MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"

# Not text chat even though some answer generateContent (speech, images, specialised agents).
_NOT_TEXT = (
    "tts",
    "image",
    "nano-banana",
    "embedding",
    "transcribe",
    "robotics",
    "computer-use",
    "live",
    "audio",
)


def usable_models(listed: list[dict]) -> list[dict]:
    """[{"id", "display_name", "kind": "text" | "decision"}], sorted by id."""
    out = []
    for m in listed:
        mid = str(m.get("name", "")).removeprefix("models/")
        methods = m.get("supportedGenerationMethods") or []
        if not mid.startswith(("gemini-", "gemma-")):
            continue
        if "createDecision" in methods:
            kind = "decision"
        elif "generateContent" in methods and not any(s in mid for s in _NOT_TEXT):
            kind = "text"
        else:
            continue
        out.append({"id": mid, "display_name": m.get("displayName") or mid, "kind": kind})
    return sorted(out, key=lambda m: m["id"])


def fetch_models(
    api_key: str | None, client: httpx.Client | None = None, timeout_s: float = 10.0
) -> list[dict]:
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set")
    if client is None:
        with httpx.Client(timeout=timeout_s) as own:
            return fetch_models(api_key, client=own)
    listed: list[dict] = []
    params: dict = {"pageSize": 1000}
    for _ in range(10):  # 67 models fit one page; the bound only guards a looping token
        resp = client.get(MODELS_URL, params=params, headers={"x-goog-api-key": api_key})
        resp.raise_for_status()
        body = resp.json()
        listed += body.get("models") or []
        token = body.get("nextPageToken")
        if not token:
            break
        params = {"pageSize": 1000, "pageToken": token}
    return usable_models(listed)


class ModelCatalog:
    def __init__(
        self,
        fetch: Callable[[], list[dict]],
        ttl_s: float = 3600.0,
        error_ttl_s: float = 300.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._fetch, self._ttl, self._error_ttl, self._clock = fetch, ttl_s, error_ttl_s, clock
        self._cached: tuple[float, dict] | None = None  # (expires at, answer)
        self._lock = threading.Lock()

    def get(self) -> dict:
        """{"models": [...]} or {"error": "..."} (no provider detail: it is served publicly)."""
        with self._lock:
            if self._cached and self._clock() < self._cached[0]:
                return self._cached[1]
            ttl = self._error_ttl
            try:
                answer, ttl = {"models": self._fetch()}, self._ttl
            except httpx.HTTPStatusError as e:
                answer = {"error": f"Google's model list answered HTTP {e.response.status_code}"}
            except Exception as e:  # noqa: BLE001 — reported, never raised from /health/models
                answer = {"error": f"Google's model list failed ({type(e).__name__})"}
            self._cached = (self._clock() + ttl, answer)
            return answer
