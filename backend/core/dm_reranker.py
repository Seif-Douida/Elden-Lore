"""
backend/core/dm_reranker.py

The decision model as the serving reranker (M7a serving addendum, 2026-12-14).

One Decisions API request per question (`gemini-decision-1`, REST via httpx): the passages
labelled [P1]..[Pn] in pool order, one yes/no ("noul") question per passage, ranked by
P(yes); a passage without an answer ranks last. The request format, wording and ranking
are the ones measured on `dev` (eval/decision_rerank.py imports them from here, so the
request measured is the request served).

Serving rules (the pipeline's rerank mode calls `score` in its worker thread under the
2 s limit; any exception there gives today's order):
  - free tier only: an in-process budget of estimated tokens per rolling minute
    (`RERANK_TPM`, default 40,000 of the project's 50K, the rest for Call 2). A request that
    would overrun it is not sent and does not wait: RerankSkipped("quota").
  - a failure cools the reranker in fallback.HEALTH by the LLM tiers' rule (classify): a 429
    for the provider's retryDelay (midnight Pacific per day), 5xx/timeout/connection 60 s,
    404/410 an hour and listed as gone (/health llm_gone) until it answers; 400/401/403
    never. While it cools nothing is sent: RerankSkipped("cooling").
  - no splitting and no retries: one try, then today's order.
  - every answer missing: RerankSkipped("bad_scores").
  - the backup (M7b): a second DmReranker on `BACKUP_MODEL`. Google's free limits are per
    model, so it has its own budget and its own failure memory. The pipeline asks it only when
    `backup_may_help` says so. It was level with `MODEL` on the same request and passages
    (eval/preregistration-v7.md), and far above the boost order.
"""

from __future__ import annotations

import collections
import threading
import time

import httpx

from core.decisions import DecisionError
from core.fallback import HEALTH, ProviderRateLimitError, TierHealth, classify

DECISIONS_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"
MODEL = "gemini-decision-1"
BACKUP_MODEL = "gemini-decision-2"
YES_INSTRUCTIONS = "Does passage [P{i}] help answer the question?"
SCORE_INSTRUCTIONS = "How well does passage [P{i}] answer the question?"
SCORE_LEVELS = ["does not help", "related or partly answers", "directly answers"]
# Token estimate: ~4 characters a token, plus each question's own instructions (and levels),
# measured generously on the 2026-12-14 probe.
QUESTION_TOKENS = {"yes": 50, "score": 80}
FRAME_TOKENS = 20
MISSING = -1.0
DEFAULT_TPM = 40_000


def build_request(query: str, texts: list[str], kinds, first: int = 1, model: str = MODEL) -> dict:
    """One request: the question and the passages labelled from `first`, one question per
    passage and kind, keyed `<kind><label>`. Only the model id differs between `MODEL`, its
    backup and the models the evaluation compares."""
    labels = range(first, first + len(texts))
    passages = "\n\n".join(f"[P{i}] {t}" for i, t in zip(labels, texts, strict=True))
    questions = {}
    for i in labels:
        if "yes" in kinds:
            questions[f"yes{i}"] = {"type": "noul", "instructions": YES_INSTRUCTIONS.format(i=i)}
        if "score" in kinds:
            questions[f"score{i}"] = {
                "type": "score",
                "instructions": SCORE_INSTRUCTIONS.format(i=i),
                "criteria": SCORE_LEVELS,
            }
    return {
        "model": model,
        "input": [{"type": "text", "text": f"Question: {query}\n\nPassages:\n\n{passages}"}],
        "questions": questions,
    }


def parse_answers(resp: dict, first: int, n: int, kinds) -> dict[str, list[float | None]]:
    """kind -> one value per passage (yes: P(yes), score: the weighted level); None if absent."""
    answers = resp.get("answers") or {}
    field = {"yes": "noul", "score": "score"}
    out: dict[str, list[float | None]] = {}
    for kind in kinds:
        values = []
        for i in range(first, first + n):
            v = (answers.get(f"{kind}{i}") or {}).get(field[kind])
            values.append(float(v) if isinstance(v, int | float) else None)
        out[kind] = values
    return out


def rank_scores(values: list[float | None]) -> list[float]:
    """Sort keys for order_pool: a passage without an answer ranks last."""
    return [MISSING if v is None else v for v in values]


def passage_tokens(text: str, kinds) -> int:
    return len(text) // 4 + 4 + sum(QUESTION_TOKENS[k] for k in kinds)


def estimate_tokens(texts: list[str], kinds) -> int:
    return FRAME_TOKENS + sum(passage_tokens(t, kinds) for t in texts)


class RerankSkipped(Exception):
    """The reranker chose not to score: `reason` is quota | cooling | bad_scores."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


def backup_may_help(exc: BaseException) -> bool:
    """Whether another model could still rank this question: the first one is over its budget,
    paused, gone, or failed with a retryable error. The LOCKED fallback rule keeps 400/401/403
    and bad responses out: they are ours to fix, and another model would hide them."""
    if isinstance(exc, RerankSkipped):
        return exc.reason in ("quota", "cooling")
    return classify(exc) is not None


class TokenBudget:
    """Estimated tokens sent in the last `window_s`, kept under `limit`. Never waits: a
    request that would overrun is refused and not recorded."""

    def __init__(self, limit: int, window_s: float = 60, clock=time.monotonic) -> None:
        self._limit, self._window, self._clock = limit, window_s, clock
        self._sent: collections.deque[tuple[float, int]] = collections.deque()
        self._used = 0
        self._lock = threading.Lock()

    def try_take(self, tokens: int) -> bool:
        with self._lock:
            now = self._clock()
            while self._sent and self._sent[0][0] <= now - self._window:
                self._used -= self._sent.popleft()[1]
            if self._used + tokens > self._limit:
                return False
            self._sent.append((now, tokens))
            self._used += tokens
            return True


class DmReranker:
    """score(query, texts) -> one sort key per text (P(yes), MISSING if unanswered)."""

    kinds = ("yes",)

    def __init__(
        self,
        api_key: str,
        client: httpx.Client | None = None,
        tpm: int = DEFAULT_TPM,
        health: TierHealth | None = None,
        clock=time.monotonic,
        timeout_s: float = 5.0,
        model: str = MODEL,
    ) -> None:
        self._key = api_key
        # One client for the process: keep-alive saves the TLS handshake (1.9 s cold for
        # Call 2). Its timeout only frees the worker of a call the pipeline stopped waiting for.
        # The backup shares it, so its rare first call finds the connection open.
        self.client = client or httpx.Client(timeout=timeout_s)
        self._budget = TokenBudget(tpm, clock=clock)
        self._health = health if health is not None else HEALTH
        self._model = model
        self.name = f"rerank:{model}"

    def cooling(self) -> bool:
        return self._health.blocked(self.name) is not None

    def gone(self) -> bool:
        """The model answered 404/410 (retired or renamed) and hasn't answered since."""
        return self.name in self._health.gone()

    def _record(self, exc: BaseException) -> None:
        # The LLM tiers' rule (fallback.classify): 5xx/timeout/connection cool 60 s, 404/410
        # = gone (an hour, listed in /health llm_gone), 400/401/403 never cool.
        verdict = classify(exc)
        if verdict is not None:
            self._health.record_failure(self.name, *verdict)

    def score(self, query: str, texts: list[str]) -> list[float]:
        if self.cooling():
            raise RerankSkipped("cooling")
        if not self._budget.try_take(estimate_tokens(texts, self.kinds)):
            raise RerankSkipped("quota")
        try:
            resp = self.client.post(
                DECISIONS_URL,
                json=build_request(query, texts, self.kinds, model=self._model),
                headers={"x-goog-api-key": self._key},
            )
        except Exception as exc:
            self._record(exc)
            raise
        if resp.status_code != 200:
            if resp.status_code == 429:
                # classify reads the per-day quota id or the retryDelay from the full body.
                self._record(ProviderRateLimitError(resp.text))
            else:
                self._record(DecisionError(resp.status_code, resp.text))
            raise DecisionError(resp.status_code, resp.text)
        self._health.record_success(self.name)
        values = parse_answers(resp.json(), 1, len(texts), self.kinds)["yes"]
        if all(v is None for v in values):
            raise RerankSkipped("bad_scores")
        return rank_scores(values)
