"""
backend/eval/decision_rerank.py

The decision model as a reranker, a `dev` probe (dev-docs/M7a-design.md, addendum 2026-12-14).
One Decisions API request per question and pool: the passages labelled [P1]..[Pn] in pool order,
one question per passage and kind (`yes`: a yes/no "noul" question, `score`: a 3-level score),
ranked by the answer, ties in pool order. Actual routing only.

The pools are rebuilt from a grid run's manifest (same collection, routing and split) and must
match its pool sizes. Answers go to <out>/dm_scores.jsonl (no passage text), which also makes a
stopped run resumable. lists.jsonl carries `boost_actual` and the MiniLM-L-6 p0 lists copied
from the grid run plus `rr_<pool>_dm<kind>_p0_actual`, so eval.selection reads it unchanged.

  cd backend   (local Qdrant; the key is read by name from .env, never printed)
  uv run python -m eval.decision_rerank --run eval/runs/<ts>_m7a_dev --pools f20,f40 \
      --kinds yes,score --out eval/runs/<ts>_m7a_dm
  uv run python -m eval.decision_rerank --run … --pools fu80 --kinds score --out <same dir>

Two decision models on the same pools (v7, preregistration-v7.md): --models takes several ids
and every question goes to each of them, the model asked first alternating by question. Each
model has its own arm (`rr_<pool>_dm2<kind>_p0_actual` for gemini-decision-2), its own warm
connection and its own token budget (Google's limits are per model; --shared-budget puts them
on one):
  uv run python -m eval.decision_rerank --run eval/runs/<source run> --pools fu40 --kinds yes \
      --models gemini-decision-1,gemini-decision-2 --passage-only --out eval/runs/<ts>_m7b_dev
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from core.dm_reranker import (  # the served request, wording and ranking (M7a addendum)
    DECISIONS_URL,
    MISSING,
    MODEL,
    SCORE_INSTRUCTIONS,
    SCORE_LEVELS,
    YES_INSTRUCTIONS,
    build_request,
    parse_answers,
    passage_tokens,
    rank_scores,
)

KINDS = ("yes", "score")
MAX_REQUEST_TOKENS = 40_000
TPM_LIMIT = 45_000  # free tier: 50K tokens a minute per project
RATE_LIMIT_WAIT_S = 65
RATE_LIMIT_TRIES = 6
SERVER_WAIT_S = 10
SERVER_TRIES = 4
KEEPALIVE_S = 300  # paced calls are ~20 s apart; httpx drops an idle connection after 5 s
MODEL_TAGS = {MODEL: "dm", "gemini-decision-2": "dm2"}  # model id -> its tag in arm names
CE_MODEL = "minilm6"
_tokens = passage_tokens
__all__ = ["DECISIONS_URL", "MISSING", "build_request", "parse_answers", "rank_scores"]


def arm_name(pool: str, model: str, kind: str) -> str:
    return f"rr_{pool}_{MODEL_TAGS[model]}{kind}_p0_actual"


def score_key(row: dict) -> tuple[str, str, str]:
    """(qid, pool, model) of a dm_scores.jsonl row; rows saved before v7 are decision 1's."""
    return row["qid"], row["pool"], row.get("model", MODEL)


def ask_order(models: list[str], i: int) -> list[str]:
    """The models in the order question `i` goes to them: reversed on every other question,
    so neither is always the one asked first."""
    return models[::-1] if i % 2 else list(models)


def split_parts(texts: list[str], max_tokens: int, kinds) -> list[tuple[int, int]]:
    """[start, end) ranges whose estimated tokens stay under max_tokens; a passage over the cap
    goes alone."""
    parts, start, used = [], 0, 20
    for i, t in enumerate(texts):
        cost = _tokens(t, kinds)
        if i > start and used + cost > max_tokens:
            parts.append((start, i))
            start, used = i, 20
        used += cost
    if texts:
        parts.append((start, len(texts)))
    return parts


class TokenPacer:
    """Keeps the tokens sent in any `window_s` under `limit`. A request bigger than the limit
    still goes through once the window is empty."""

    def __init__(self, limit: int, window_s: float = 60, clock=time.monotonic, sleep=time.sleep):
        self._limit, self._window = limit, window_s
        self._clock, self._sleep = clock, sleep
        self._sent: collections.deque[tuple[float, int]] = collections.deque()

    def _drop_old(self) -> None:
        now = self._clock()
        while self._sent and self._sent[0][0] <= now - self._window:
            self._sent.popleft()

    def wait(self, tokens: int) -> None:
        self._drop_old()
        while self._sent and sum(t for _, t in self._sent) + tokens > self._limit:
            self._sleep(max(self._sent[0][0] + self._window - self._clock(), 0.01))
            self._drop_old()

    def record(self, tokens: int) -> None:
        self._sent.append((self._clock(), tokens))


class DecisionReranker:
    def __init__(
        self,
        api_key: str,
        client: httpx.Client | None = None,
        kinds=KINDS,
        max_tokens: int = MAX_REQUEST_TOKENS,
        tpm: int = TPM_LIMIT,
        clock=time.monotonic,
        sleep=time.sleep,
        model: str = MODEL,
        pacer: TokenPacer | None = None,
    ) -> None:
        self._key = api_key
        self.model = model
        self._client = client or httpx.Client(
            timeout=60.0, limits=httpx.Limits(keepalive_expiry=KEEPALIVE_S)
        )
        self.kinds = tuple(kinds)
        self._max_tokens = max_tokens
        self._sleep = sleep
        self._pacer = pacer or TokenPacer(tpm, clock=clock, sleep=sleep)

    def _post(self, body: dict) -> tuple[dict, int, collections.Counter]:
        """(response json, ms of the successful call, failed tries by status). Retries 429 and
        5xx/transport errors; anything else raises."""
        limited = failed = 0
        retries: collections.Counter = collections.Counter()
        while True:
            t0 = time.perf_counter()
            try:
                resp = self._client.post(
                    DECISIONS_URL, json=body, headers={"x-goog-api-key": self._key}
                )
            except httpx.TransportError as e:
                resp, err = None, f"{type(e).__name__}"
            ms = int((time.perf_counter() - t0) * 1000)
            if resp is not None and resp.status_code == 200:
                return resp.json(), ms, retries
            retries[str(resp.status_code) if resp is not None else err] += 1
            if resp is not None and resp.status_code == 429:
                limited += 1
                if limited >= RATE_LIMIT_TRIES:
                    raise RuntimeError(f"Decisions API 429 after {limited} tries")
                self._sleep(RATE_LIMIT_WAIT_S)
                continue
            if resp is None or resp.status_code >= 500:
                failed += 1
                if failed >= SERVER_TRIES:
                    code = err if resp is None else resp.status_code
                    raise RuntimeError(f"Decisions API {code} after {failed} tries")
                self._sleep(SERVER_WAIT_S)
                continue
            raise RuntimeError(
                f"Decisions API {resp.status_code}: {' '.join(resp.text.split())[:300]}"
            )

    def score_pool(self, query: str, texts: list[str]) -> tuple[dict, dict]:
        """(kind -> one value per passage, {"ms": [per part], "tokens", "parts", "missing",
        "retries"})."""
        scores: dict[str, list] = {k: [] for k in self.kinds}
        meta = {"ms": [], "tokens": 0, "parts": 0, "missing": 0}
        retries: collections.Counter = collections.Counter()
        for start, end in split_parts(texts, self._max_tokens, self.kinds):
            part = texts[start:end]
            estimate = 20 + sum(_tokens(t, self.kinds) for t in part)
            self._pacer.wait(estimate)
            body = build_request(query, part, self.kinds, first=start + 1, model=self.model)
            resp, ms, failed = self._post(body)
            retries += failed
            used = int((resp.get("usage") or {}).get("total_input_tokens") or estimate)
            self._pacer.record(used)
            got = parse_answers(resp, start + 1, len(part), self.kinds)
            for k in self.kinds:
                scores[k].extend(got[k])
            meta["ms"].append(ms)
            meta["tokens"] += used
            meta["parts"] += 1
        meta["missing"] = sum(v is None for vals in scores.values() for v in vals)
        meta["retries"] = dict(retries)
        return scores, meta


def merge_row(dev_row: dict, dm_lists: dict[str, tuple[list, bool]], pools: list[str]) -> dict:
    """The grid run's production and MiniLM-L-6 p0 lists for these pools, plus the new lists."""
    keep = ["boost_actual"] + [f"rr_{p}_{CE_MODEL}_p0_actual" for p in pools]
    lists = {k: dev_row["lists"][k] for k in keep if k in dev_row["lists"]}
    fallback = {k: dev_row.get("fallback", {}).get(k, False) for k in lists}
    for name, (ids, fell_back) in dm_lists.items():
        lists[name], fallback[name] = ids, fell_back
    sizes = dev_row.get("pool_sizes", {})
    return {
        "qid": dev_row["qid"],
        "lists": lists,
        "fallback": fallback,
        "pool_sizes": {
            f"{p}_actual": sizes[f"{p}_actual"] for p in pools if f"{p}_actual" in sizes
        },
    }


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    from core.pipeline import Pipeline, SearchConfig, order_pool
    from core.retriever import Retriever
    from eval.lists import DEPTH, POOLS, RUNS_DIR, _NoRouter, pick_questions
    from eval.questionset import load_set
    from eval.record import REPO_ROOT, _write_json, system_manifest
    from eval.routing import decision_from_dict, read_records
    from eval.sections import load_units

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--run", type=Path, required=True, help="the grid run the pools come from")
    ap.add_argument("--pools", required=True, help="comma list of pool shapes to score now")
    ap.add_argument("--kinds", default="yes,score", help="comma list of yes, score")
    ap.add_argument("--out", type=Path, help="run dir (default eval/runs/<UTC ts>_m7a_dm)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--key-env", default="GOOGLE_API_KEY_EVAL", help="env var holding the key")
    ap.add_argument("--models", default=MODEL, help="comma list of decision model ids")
    ap.add_argument("--passage-only", action="store_true", help="leave out roster questions")
    ap.add_argument(
        "--shared-budget", action="store_true", help="one token budget for all the models"
    )
    args = ap.parse_args(argv)
    models = args.models.split(",")
    if unknown := [x for x in models if x not in MODEL_TAGS]:
        ap.error(f"unknown models: {unknown}")
    pools_now = args.pools.split(",")
    kinds = tuple(args.kinds.split(","))
    if unknown := [p for p in pools_now if p not in POOLS] + [k for k in kinds if k not in KINDS]:
        ap.error(f"unknown pools or kinds: {unknown}")
    sys.stdout.reconfigure(errors="replace")
    load_dotenv(REPO_ROOT / ".env")
    key = os.environ.get(args.key_env)
    if not key:
        ap.error(f"{args.key_env} is not set")

    m = json.loads((args.run / "manifest.json").read_text(encoding="utf-8"))
    qs = m["question_set"]
    questions = pick_questions(load_set(REPO_ROOT / qs["path"])["questions"], qs.get("split"))
    if args.passage_only:
        questions = [q for q in questions if q["kind"] == "passage"]
    questions = questions[: args.limit]
    dev_rows = {r["qid"]: r for r in _read_jsonl(args.run / "lists.jsonl")}
    saved = {
        r["qid"]: r
        for r in read_records(REPO_ROOT / m["routing"]["path"])
        if r["repeat"] == m["routing"]["repeat"]
    }
    units, units_info = load_units(REPO_ROOT / m["units"]["payloads"])
    if units_info["payloads_sha256"] != m["units"]["payloads_sha256"]:
        print("payloads differ from the grid run's")
        return 1
    retriever = Retriever(collection=m["system"]["corpus"]["collection"])
    pipeline = Pipeline(router=_NoRouter(), retriever=retriever, search=SearchConfig())

    out = args.out or RUNS_DIR / f"{datetime.now(UTC):%Y%m%d-%H%M}_m7a_dm"
    out.mkdir(parents=True, exist_ok=True)
    scores_path = out / "dm_scores.jsonl"
    done = {score_key(r): r for r in _read_jsonl(scores_path)}
    pools_all = list(dict.fromkeys([p for _, p, _ in done] + pools_now))
    models_all = list(dict.fromkeys([x for _, _, x in done] + models))
    shared = TokenPacer(TPM_LIMIT) if args.shared_budget else None
    rerankers = {x: DecisionReranker(key, kinds=kinds, model=x, pacer=shared) for x in models}
    if len(models) > 1:  # open each connection first, so no timed call pays for the handshake
        for rr in rerankers.values():
            rr.score_pool("warm up", ["warm up"])

    rows = []
    with scores_path.open("a", encoding="utf-8") as f:
        for i, q in enumerate(questions, 1):
            rec = saved[q["id"]]
            d = decision_from_dict(rec["decision"]) if rec["decision"] else None
            dm_lists: dict[str, tuple[list, bool]] = {}
            for pool_key in pools_all:
                cached = {x: done.get((q["id"], pool_key, x)) for x in models_all}
                if d is None:
                    for x in models_all:
                        for k in cached[x]["kinds"] if cached[x] else kinds:
                            dm_lists[arm_name(pool_key, x, k)] = ([], False)
                    continue
                if pool_key not in pools_now and not any(cached.values()):
                    continue
                cfg = POOLS[pool_key]
                pool, res = pipeline.candidates(q["question"], d, cfg.pool_n, cfg)
                want = dev_rows[q["id"]]["pool_sizes"].get(f"{pool_key}_actual")
                if want is not None and want != len(pool):
                    print(f"{q['id']} {pool_key}: pool {len(pool)} != grid run's {want}")
                    return 1
                for x in ask_order(models, i) if pool_key in pools_now else []:
                    if cached[x] is not None:
                        continue
                    query = d.retrieval_query or q["question"]
                    scores, meta = rerankers[x].score_pool(query, [c.chunk.text for c in pool])
                    cached[x] = {
                        "qid": q["id"],
                        "pool": pool_key,
                        "model": x,
                        "at": datetime.now(UTC).isoformat(timespec="seconds"),
                        "n": len(pool),
                        "kinds": list(kinds),
                        "scores": scores,
                        **meta,
                    }
                    f.write(json.dumps(cached[x]) + "\n")
                    f.flush()
                    done[(q["id"], pool_key, x)] = cached[x]
                    print(
                        f"[{i}/{len(questions)}] {q['id']} {pool_key} {x}: {len(pool)} passages, "
                        f"{meta['tokens']} tokens, {meta['parts']} part(s), "
                        f"{sum(meta['ms'])} ms, {meta['missing']} missing",
                        flush=True,
                    )
                for x, row in cached.items():
                    for k in row["kinds"] if row else ():
                        ranked = order_pool(
                            pool, rank_scores(row["scores"][k]), DEPTH, res.search_entities, False
                        )
                        ids = [units.unit_of(c.url, c.section_heading) for c in ranked]
                        dm_lists[arm_name(pool_key, x, k)] = (ids, res.entity_fallback)
            rows.append(merge_row(dev_rows[q["id"]], dm_lists, pools_all))

    with (out / "lists.jsonl").open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    _write_json(
        out / "manifest.json",
        {
            "kind": "retrieval-v2-dm",
            "label": out.name.split("_", 1)[-1],
            "updated": datetime.now(UTC).isoformat(timespec="seconds"),
            "source_run": str(args.run.resolve().relative_to(REPO_ROOT).as_posix()),
            "question_set": {**qs, "n": len(questions)},
            "routing": {**m["routing"], "used": ["actual"]},
            "units": m["units"],
            "depth": DEPTH,
            "decision_model": {
                "model": ",".join(models_all),
                "url": DECISIONS_URL,
                "key_env": args.key_env,
                "yes_instructions": YES_INSTRUCTIONS,
                "score_instructions": SCORE_INSTRUCTIONS,
                "score_levels": SCORE_LEVELS,
                "max_request_tokens": MAX_REQUEST_TOKENS,
                "tpm_limit": TPM_LIMIT,
                "budget": "shared" if args.shared_budget else "per model",
            },
            "pools": {
                p: sorted({k for (_, pk, _), r in done.items() if pk == p for k in r["kinds"]})
                for p in pools_all
            },
            "system": system_manifest(pipeline),
        },
    )
    print(f"lists -> {out / 'lists.jsonl'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
