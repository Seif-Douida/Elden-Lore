"""
backend/core/decisions.py

Router Call 2 on Google's Decisions API (`gemini-decision-1`, beta). The model scores a
closed set of options and returns its pick with calibrated probabilities; it writes no
text. That is exactly Call 2: say which NUMBERED candidate a mention means. The answer is
an index, never a name, so the LOCKED index-based design holds by construction.

Measured 2026-12-01 on 12 real shortlists from our resolver: 12/12 correct, median 332 ms,
versus 717 ms for the same prompts on gemini-3.5-flash-lite.

Called over REST with httpx: the google-genai SDK only exposes it from 3.x, which
langchain-google-genai 4.2 does not allow yet. One request carries one "choice" question per
ambiguous mention. The router falls back to the LLM Call 2 on any failure (core/router.py).
"""

from __future__ import annotations

import httpx

DECISIONS_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
NONE_OPTION = "none of these"


class DecisionError(Exception):
    """Non-200 from the Decisions API. `code` lets core/fallback.py classify it like any
    provider error (429 per day/minute, 5xx)."""

    def __init__(self, code: int, body: str):
        self.code = code
        super().__init__(f"Decisions API {code}: {' '.join(body.split())[:300]}")


class DecisionCall2:
    def __init__(
        self,
        api_key: str,
        instructions: str,
        model: str = "gemini-decision-1",
        client: httpx.Client | None = None,
        timeout_s: float = 10.0,
    ) -> None:
        self._key = api_key
        self._instructions = instructions
        self._model = model
        # One client for the process: keep-alive saves the TLS handshake (the first call
        # of a fresh connection took 1.9 s vs ~0.3 s warm).
        self._client = client or httpx.Client(timeout=timeout_s)

    def _body(self, question: str, keyed: dict[str, tuple[str, list[str]]]) -> dict:
        questions = {}
        for key, (mention, cands) in keyed.items():
            criteria = {str(i): name for i, name in enumerate(cands, 1)}
            criteria["0"] = NONE_OPTION
            questions[key] = {
                "type": "choice",
                "instructions": f'{self._instructions}\n\nMention: "{mention}"',
                "criteria": criteria,
            }
        return {
            "model": self._model,
            "input": [{"type": "text", "text": f"Question: {question}"}],
            "questions": questions,
        }

    def choose(
        self, question: str, ambiguous: dict[str, list[str]], debug: dict | None = None
    ) -> dict[str, int]:
        """mention → 1-based candidate index (0 = none fit). Mentions without a usable
        answer are left out; the router treats them like a missing LLM index."""
        keyed = {f"m{i}": (m, c) for i, (m, c) in enumerate(ambiguous.items(), 1)}
        resp = self._client.post(
            DECISIONS_URL,
            json=self._body(question, keyed),
            headers={"x-goog-api-key": self._key},
        )
        if resp.status_code != 200:
            raise DecisionError(resp.status_code, resp.text)
        answers = resp.json().get("answers") or {}
        out: dict[str, int] = {}
        confidence: dict[str, float | None] = {}
        for key, (mention, _cands) in keyed.items():
            a = answers.get(key) or {}
            try:
                out[mention] = int(a["choice"])
            except (KeyError, TypeError, ValueError):
                continue
            confidence[mention] = a.get("confidence")
        if debug is not None:
            debug["confidence"] = confidence
        return out
