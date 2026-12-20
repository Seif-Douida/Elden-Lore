"""
deploy/bench/dm_bench.py

The VM check of the decision-model reranker (M7a serving addendum, 2026-12-14). Run on the
VM inside the API image (the maintainer runs it; the live API is untouched):

  for 60 `dev` questions (v2.json, in set order) with their saved routing (no router calls),
  build the combined-40 pool (filtered@40 + unfiltered@40) on the VM's collection exactly as
  serving does, then send it to the decision model once with the served request
  (core/dm_reranker.py) on the production key, paced under the in-process budget
  (RERANK_TPM, default 40,000 estimated tokens a minute): a request over the budget WAITS
  here instead of falling back, so every question is measured.

One row per question: passages, estimated tokens, pool ms, decision ms, status, missing
answers. No passage or question text. The read-out: decision-call percentiles, the share
of sent requests over 1 / 1.5 / 2 / 3 s, and the proposed rule (more than 1 in 5 over 2 s
-> STOP and decide). A 429 cooling longer than MAX_WAIT_S stops the run.

  python deploy/bench/dm_bench.py --out /bench/out/dm_vm.json     (progress on stderr)

Layout: this file sits in deploy/bench/ next to backend/ (a repo checkout or a
`git archive`), and finds core/ and eval/ at ../../backend. The key is read from the
environment by name (--key-env, default GOOGLE_API_KEY), never printed.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import os
import platform
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from core.decisions import DecisionError  # noqa: E402
from core.dm_reranker import MISSING, RerankSkipped, estimate_tokens  # noqa: E402
from core.pipeline import SearchConfig  # noqa: E402

QUESTIONS = BACKEND / "eval" / "sets" / "v2.json"
ROUTING = BACKEND / "eval" / "routing" / "20261203-1603" / "decisions.jsonl"
N = 60
POOL_N = 40
LIMITS_MS = (1000, 1500, 2000, 3000)
RULE = {"limit_ms": 2000, "max_share": 0.2}
WAIT_S = 2.0  # between budget checks
MAX_WAIT_S = 180.0  # a 429 cooling longer than this stops the run
COMBINED = SearchConfig(rerank=True, pool_n=POOL_N, unfiltered=True)


def pick(questions: list[dict], records: list[dict], n: int) -> list[tuple[dict, dict]]:
    """(question, saved decision dict) for the first n `dev` retrieval questions whose
    repeat-1 routing has a decision that needs retrieval, in set order."""
    saved = {r["qid"]: r.get("decision") for r in records if r.get("repeat") == 1}
    out = []
    for q in questions:
        d = saved.get(q["id"])
        if q.get("split") != "dev" or q.get("kind") == "no_retrieval":
            continue
        if not d or not d.get("needs_retrieval"):
            continue
        out.append((q, d))
    return out[:n]


def percentiles(ms: list[float]) -> dict:
    """Nearest-rank p50 / p90 / p95 and max."""
    if not ms:
        return {"n": 0}
    s = sorted(ms)

    def at(p: float):
        return s[max(math.ceil(p * len(s)) - 1, 0)]

    return {"p50": at(0.5), "p90": at(0.9), "p95": at(0.95), "max": s[-1], "n": len(s)}


def over_shares(ms: list[float], limits=LIMITS_MS) -> dict[str, float]:
    return {str(lim): (sum(m > lim for m in ms) / len(ms) if ms else 0.0) for lim in limits}


def run(items, pipeline, reranker, clock=time.perf_counter, sleep=time.sleep, log=None):
    """One row per question; waits for the budget (and a short cooling) instead of
    falling back. `items` are (question, ResolvedDecision)."""
    rows = []
    for i, (q, d) in enumerate(items, 1):
        t0 = clock()
        pool, _ = pipeline.candidates(q["question"], d, POOL_N, COMBINED)
        pool_ms = int((clock() - t0) * 1000)
        texts = [c.chunk.text for c in pool]
        query = d.retrieval_query or q["question"]
        waited = 0.0
        while True:
            t1 = clock()
            try:
                scores = reranker.score(query, texts)
                status = "ok"
            except RerankSkipped as e:
                if e.reason == "cooling" and waited >= MAX_WAIT_S:
                    rows.append({"qid": q["id"], "status": "stopped_cooling"})
                    return rows
                if e.reason in ("quota", "cooling"):
                    sleep(WAIT_S)
                    waited += WAIT_S
                    continue
                scores, status = [], e.reason
            except DecisionError as e:
                scores, status = [], f"http_{e.code}"
            except Exception as e:  # noqa: BLE001 - a bench row, never a crash
                scores, status = [], type(e).__name__
            dm_ms = int((clock() - t1) * 1000)
            break
        row = {
            "qid": q["id"],
            "status": status,
            "passages": len(texts),
            "tokens": estimate_tokens(texts, ("yes",)),
            "pool_ms": pool_ms,
            "dm_ms": dm_ms,
            "waited_s": round(waited, 1),
            "missing": sum(s == MISSING for s in scores),
        }
        rows.append(row)
        if log:
            log(f"[{i}/{len(items)}] {q['id']}: {status} {len(texts)} passages, dm {dm_ms} ms")
    return rows


def summarise(rows: list[dict]) -> dict:
    sent = [r for r in rows if "dm_ms" in r]
    dm = [r["dm_ms"] for r in sent]
    shares = over_shares(dm)
    return {
        "statuses": dict(collections.Counter(r["status"] for r in rows)),
        "dm_ms": percentiles(dm),
        "pool_ms": percentiles([r["pool_ms"] for r in sent]),
        "tokens": percentiles([r["tokens"] for r in sent]),
        "passages": percentiles([r["passages"] for r in sent]),
        "over_ms": shares,
        "rule": {**RULE, "stop": shares[str(RULE["limit_ms"])] > RULE["max_share"]},
    }


class _NoRouter:
    def route(self, *a, **k):  # pragma: no cover - the saved routing is used
        raise RuntimeError("the bench uses saved routing")


def main(argv: list[str] | None = None) -> int:
    from core.dm_reranker import DEFAULT_TPM, DmReranker
    from core.pipeline import Pipeline
    from core.retriever import Retriever
    from eval.routing import decision_from_dict

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--n", type=int, default=N)
    ap.add_argument("--tpm", type=int, default=int(os.getenv("RERANK_TPM") or DEFAULT_TPM))
    ap.add_argument("--key-env", default="GOOGLE_API_KEY")
    ap.add_argument("--out", type=Path, help="write the JSON report here (default stdout)")
    args = ap.parse_args(argv)
    key = os.environ.get(args.key_env)
    if not key:
        ap.error(f"{args.key_env} is not set")

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]
    records = [json.loads(x) for x in ROUTING.read_text(encoding="utf-8").splitlines() if x]
    items = [(q, decision_from_dict(d)) for q, d in pick(questions, records, args.n)]
    retriever = Retriever()
    pipeline = Pipeline(router=_NoRouter(), retriever=retriever, search=SearchConfig())
    reranker = DmReranker(key, tpm=args.tpm)

    def log(msg):
        print(msg, file=sys.stderr, flush=True)

    retriever.warm_up()
    t0 = time.perf_counter()
    try:
        reranker.score("warm up", ["warm up"])  # opens the connection, as serving does
        warm = {"status": "ok"}
    except Exception as e:  # noqa: BLE001
        warm = {"status": type(e).__name__}
    warm["ms"] = int((time.perf_counter() - t0) * 1000)
    log(f"warm-up: {warm}")

    started = datetime.now(UTC).isoformat(timespec="seconds")
    rows = run(items, pipeline, reranker, log=log)
    report = {
        "kind": "m7a-dm-vm-check",
        "started": started,
        "finished": datetime.now(UTC).isoformat(timespec="seconds"),
        "host": {"machine": platform.machine(), "python": platform.python_version()},
        "collection": retriever._collection,
        "questions": {"path": "backend/eval/sets/v2.json", "split": "dev", "n": len(items)},
        "routing": {"path": "backend/eval/routing/20261203-1603/decisions.jsonl", "repeat": 1},
        "pool": {"filtered": POOL_N, "unfiltered": POOL_N},
        "tpm": args.tpm,
        "key_env": args.key_env,
        "warm_up": warm,
        "summary": summarise(rows),
        "rows": rows,
    }
    text = json.dumps(report, indent=1)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        log(f"report -> {args.out}")
    else:
        print(text)
    log(json.dumps(report["summary"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
