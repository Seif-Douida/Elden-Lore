"""core/model_catalog.py: the models Google offers, shown in the `models` issue when a
configured model is gone. No network: httpx.MockTransport plays the API.
"""

from __future__ import annotations

import httpx
import pytest

import core.model_catalog as mc
from tests.helpers import ManualClock


def model(name, methods=("generateContent", "countTokens"), display=None):
    return {
        "name": f"models/{name}",
        "displayName": display or name,
        "supportedGenerationMethods": list(methods),
    }


# Real entries from models.list on 2026-12-02
LISTED = [
    model("gemini-3.8-flash", display="Gemini 3.8 Flash"),
    model("gemma-4-31b-it", display="Gemma 4 31B IT"),
    model("gemini-flash-lite-latest", display="Flash-Lite Latest"),
    model("gemini-decision-1", methods=["createDecision"], display="Gemini Decision 1"),
    model("gemini-3.8-flash-tts"),
    model("gemini-2.5-flash-preview-tts"),
    model("gemini-3.1-flash-image"),
    model("gemini-3.1-flash-lite-image"),
    model("gemini-nano-banana-2.1"),
    model("gemini-3.5-transcribe"),
    model("gemini-robotics-er-2-preview"),
    model("gemini-2.5-computer-use-preview-10-2025"),
    model("gemini-embedding-2", methods=["embedContent", "countTokens"]),
    model("gemini-4-live", methods=["bidiGenerateContent"]),
    model("gemini-2.5-flash-native-audio-latest", methods=["countTokens", "bidiGenerateContent"]),
    model("lyria-3.5"),
    model("antigravity-preview-latest"),
    model("deep-research-preview-04-2026"),
    model("aqa", methods=["generateAnswer"]),
    model("genie-4", methods=[]),
]


def test_keeps_only_text_and_decision_models():
    assert mc.usable_models(LISTED) == [
        {"id": "gemini-3.8-flash", "display_name": "Gemini 3.8 Flash", "kind": "text"},
        {"id": "gemini-decision-1", "display_name": "Gemini Decision 1", "kind": "decision"},
        {"id": "gemini-flash-lite-latest", "display_name": "Flash-Lite Latest", "kind": "text"},
        {"id": "gemma-4-31b-it", "display_name": "Gemma 4 31B IT", "kind": "text"},
    ]


def test_fetch_follows_pages_and_sends_the_key_in_a_header_only():
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.params.get("pageToken") == "p2":
            return httpx.Response(200, json={"models": [LISTED[1]]})
        return httpx.Response(200, json={"models": [LISTED[0]], "nextPageToken": "p2"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    ids = [m["id"] for m in mc.fetch_models("secret-key", client=client)]

    assert ids == ["gemini-3.8-flash", "gemma-4-31b-it"]
    assert len(seen) == 2
    assert all(r.headers["x-goog-api-key"] == "secret-key" for r in seen)
    assert all("secret-key" not in str(r.url) for r in seen)


def test_fetch_without_a_key_fails():
    with pytest.raises(RuntimeError):
        mc.fetch_models(None)


def test_fetch_raises_on_an_http_error():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403)))
    with pytest.raises(httpx.HTTPStatusError):
        mc.fetch_models("k", client=client)


class Fetch:
    def __init__(self, result=None, exc=None):
        self.result, self.exc, self.calls = result or [], exc, 0

    def __call__(self):
        self.calls += 1
        if self.exc:
            raise self.exc
        return self.result


def test_the_catalog_asks_google_at_most_once_an_hour():
    clock, fetch = ManualClock(), Fetch(result=[{"id": "gemini-x"}])
    cat = mc.ModelCatalog(fetch, clock=clock)

    assert cat.get() == {"models": [{"id": "gemini-x"}]}
    clock.t += 3599
    cat.get()
    assert fetch.calls == 1
    clock.t += 2
    cat.get()
    assert fetch.calls == 2


def test_a_failed_listing_is_reported_without_detail_and_retried_after_5_minutes():
    clock = ManualClock()
    req = httpx.Request("GET", mc.MODELS_URL)
    fetch = Fetch(exc=httpx.HTTPStatusError("x", request=req, response=httpx.Response(503)))
    cat = mc.ModelCatalog(fetch, clock=clock)

    assert cat.get() == {"error": "Google's model list answered HTTP 503"}
    clock.t += 299
    cat.get()
    assert fetch.calls == 1
    clock.t += 2
    cat.get()
    assert fetch.calls == 2


def test_an_unexpected_failure_names_only_its_type():
    cat = mc.ModelCatalog(Fetch(exc=httpx.ConnectError("tls: secret detail")))
    assert cat.get() == {"error": "Google's model list failed (ConnectError)"}
