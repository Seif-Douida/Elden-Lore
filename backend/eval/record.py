"""
backend/eval/record.py

Record ONE evaluation run in the standard, committed format:

    eval/runs/<YYYYMMDD-HHMM>_<label>/
        manifest.json    what was tested: commit, corpus, embedder, LLM tiers, settings,
                         question-set fingerprint, machine, start/end time
        records.jsonl    one line per question: router decision, retrieved chunks (url +
                         section keys survive re-chunking), answer, model, error, timings
        summary.json     eval/metrics.py over the records
    eval/ledger.jsonl    + one row per run (the source for comparison charts)

Every question goes through the production Pipeline + Generator exactly like the API's
conversation chat (same k, same history format, same timing points), one at a time, with
NO retries added here: what the system fails, the run records as failed. Questions start
`--pace` seconds apart so a run stays under free-tier per-minute quotas.

Run from backend/:
    uv run python -m eval.record --label baseline
    uv run python -m eval.record --label smoke --limit 2 --pace 0 --no-ledger
The manifest names the search (SearchConfig from the RERANK_* env, the reranker's state) and
the gazetteer; --gazetteer resolves entities against another one (M7a gate 5: the shipping
build's), and each record keeps the pipeline's notes ("rerank fallback: <reason>").
Keep runs at a similar time of day: provider load changes latency and availability.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from eval.metrics import summarize

EVAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = EVAL_DIR.parent.parent
DEFAULT_SET = EVAL_DIR / "sets" / "v1.json"
DEFAULT_RUNS = EVAL_DIR / "runs"
DEFAULT_LEDGER = EVAL_DIR / "ledger.jsonl"
HARNESS_VERSION = 1

_DECISION_FIELDS = (
    "needs_retrieval",
    "intent",
    "entity_focus",
    "raw_mentions",
    "tone",
    "retrieval_query",
    "enumerate_group",
    "facets",
    "category_hint",
    "chunk_type_bias",
    "needs_image",
    "used_call2",
)


def _ms(seconds: float) -> int:
    return int(round(seconds * 1000))


def _error(stage: str, exc: BaseException, after_first_token: bool = False) -> dict:
    return {
        "stage": stage,
        "type": type(exc).__name__,
        "message": " ".join(str(exc).split())[:300],
        "after_first_token": after_first_token,
    }


def _chunk_record(rank: int, c) -> dict:
    text = getattr(c, "raw_text", None) or getattr(c, "text", "") or ""
    return {
        "rank": rank,
        "url": c.url,
        "section": c.section_heading,
        "title": c.title,
        "chunk_type": c.chunk_type,
        "score": round(c.score, 4),
        "boost": round(c.boost, 4),
        "final_score": round(c.final_score, 4),
        "text_sha1": hashlib.sha1(text.encode("utf-8")).hexdigest()[:12],
    }


def run_one(
    q: dict, pipeline, generator, k: int = 8, clock: Callable[[], float] = time.perf_counter
) -> dict:
    """One question, measured at the same points as api/routers/conversations.py."""
    history = q.get("history")
    rec: dict = {
        "id": q["id"],
        "question": q["question"],
        "ok": False,
        "error": None,
        "model": None,
        "decision": None,
        "retrieved": [],
        "roster_count": 0,
        "entity_fallback": None,
        "notes": [],
        "answer": "",
        "timings": {},
    }
    t0 = clock()
    try:
        result = pipeline.run(q["question"], history=history, k=k)
    except Exception as e:  # noqa: BLE001 — a failure is a result, not a crash
        rec["error"] = _error("pipeline", e)
        rec["timings"] = {"total_ms": _ms(clock() - t0)}
        return rec
    t_pipe = clock()

    d = result.decision
    rec["decision"] = {f: getattr(d, f, None) for f in _DECISION_FIELDS}
    rec["retrieved"] = [_chunk_record(i, c) for i, c in enumerate(result.chunks, 1)]
    rec["roster_count"] = len(getattr(result, "roster", []) or [])
    rec["entity_fallback"] = getattr(result, "entity_fallback", None)
    rec["notes"] = list(getattr(result, "notes", None) or [])  # incl. "rerank fallback: ..."
    timings = {
        "router_ms": result.timings.get("router_ms"),
        "retrieval_ms": result.timings.get("retrieval_ms"),
        "rerank_ms": result.timings.get("rerank_ms"),
        "pipeline_ms": _ms(t_pipe - t0),
    }

    trace: dict = {}
    parts: list[str] = []
    t_first = None
    try:
        for token in generator.stream(result, history=history, trace=trace):
            if t_first is None:
                t_first = clock()
            parts.append(token)
    except Exception as e:  # noqa: BLE001
        rec["error"] = _error("generation", e, after_first_token=t_first is not None)
    t_end = clock()

    rec["answer"] = "".join(parts)
    rec["model"] = trace.get("model")
    dbg = getattr(d, "resolution_debug", None) or {}
    rec["llm"] = {  # which tier answered each step, and the tiers that failed first
        "call1": (dbg.get("_call1") or {}).get("tier"),
        "call1_failures": (dbg.get("_call1") or {}).get("failures") or [],
        "call2": (dbg.get("_call2") or {}).get("tier"),
        "gen": trace.get("model"),
        "gen_failures": trace.get("failures") or [],
    }
    timings.update(
        {
            "gen_ttft_ms": _ms(t_first - t_pipe) if t_first is not None else None,
            "first_word_ms": _ms(t_first - t0) if t_first is not None else None,
            "gen_ms": _ms(t_end - t_pipe),
            "total_ms": _ms(t_end - t0),
        }
    )
    rec["timings"] = timings
    rec["ok"] = rec["error"] is None and bool(rec["answer"].strip())
    if rec["error"] is None and not rec["ok"]:
        rec["error"] = {
            "stage": "generation",
            "type": "EmptyAnswer",
            "message": "",
            "after_first_token": False,
        }
    return rec


def _ledger_row(run_id: str, manifest: dict, summary: dict) -> dict:
    lat = summary["latency_ms"]
    ret = summary["retrieval_page"]
    return {
        "run_id": run_id,
        "label": manifest["label"],
        "started_at": manifest["started_at"],
        "git_sha": (manifest.get("git") or {}).get("sha"),
        "system_dirty": (manifest.get("git") or {}).get("system_dirty"),
        "set": manifest["question_set"]["name"],
        "set_sha256": manifest["question_set"]["sha256"],
        "n": summary["n"],
        "answer_rate": summary["answer_rate"],
        "first_word_p50": lat["first_word"]["p50"],
        "first_word_p95": lat["first_word"]["p95"],
        "total_p50": lat["total"]["p50"],
        "total_p95": lat["total"]["p95"],
        "router_p50": lat["router"]["p50"],
        "gen_ttft_p50": lat["gen_ttft"]["p50"],
        "intent_acc": summary["router"]["intent_acc"]["value"],
        "entity_acc": summary["router"]["entity_acc"]["value"],
        "hit@1": ret["hit@1"],
        "hit@5": ret["hit@5"],
        "mrr@8": ret["mrr@8"],
        "models": summary["models"],
    }


def record_run(
    *,
    questions_path: Path,
    label: str,
    pipeline,
    generator,
    out_root: Path = DEFAULT_RUNS,
    ledger_path: Path | None = DEFAULT_LEDGER,
    pace_s: float = 30,
    k: int = 8,
    only: set[str] | None = None,
    limit: int | None = None,
    clock: Callable[[], float] = time.perf_counter,
    sleep: Callable[[float], None] = time.sleep,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
    manifest_extra: dict | None = None,
    log: Callable[[str], None] = print,
) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", label):
        raise ValueError(f"label must be a lowercase slug, got {label!r}")
    raw = questions_path.read_bytes()
    qset = json.loads(raw)
    questions = [q for q in qset["questions"] if not only or q["id"] in only]
    if limit:
        questions = questions[:limit]

    started = now()
    run_id = f"{started:%Y%m%d-%H%M}_{label}"
    run_dir = out_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "run_id": run_id,
        "label": label,
        "harness_version": HARNESS_VERSION,
        "started_at": started.isoformat(timespec="seconds"),
        "question_set": {
            "path": questions_path.name,
            "name": qset.get("name"),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "n": len(questions),
            "subset": sorted(only) if only else None,
        },
        "settings": {"k": k, "pace_s": pace_s},
        **(manifest_extra or {}),
    }

    records = []
    with (run_dir / "records.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for i, q in enumerate(questions):
            q_start = clock()
            rec = run_one(q, pipeline, generator, k=k, clock=clock)
            records.append(rec)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            t = rec["timings"]
            log(
                f"[{i + 1}/{len(questions)}] {q['id']}: "
                + (
                    f"ok first_word={t.get('first_word_ms')} ms total={t.get('total_ms')} ms "
                    f"model={rec['model']}"
                    if rec["ok"]
                    else f"FAIL {rec['error']['stage']} {rec['error']['type']}: "
                    f"{rec['error']['message'][:120]}"
                )
            )
            if i < len(questions) - 1:
                wait = pace_s - (clock() - q_start)
                if wait > 0:
                    sleep(wait)

    finished = now()
    manifest["finished_at"] = finished.isoformat(timespec="seconds")
    manifest["duration_s"] = int((finished - started).total_seconds())
    summary = summarize(records, questions, k=k)
    _write_json(run_dir / "manifest.json", manifest)
    _write_json(run_dir / "summary.json", summary)
    if ledger_path is not None:
        with ledger_path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(_ledger_row(run_id, manifest, summary), ensure_ascii=False) + "\n")
    return run_dir


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _git(*args: str) -> str:
    out = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    return out.stdout.strip()


def system_manifest(pipeline) -> dict:
    """Everything that defines the system under test (no secrets)."""
    from core import llm
    from core.embedder import EMBED_MODEL_ID, EMBED_REVISION

    dirty = _git(
        "status", "--porcelain", "--", "backend/core", "backend/api", "pyproject.toml", "uv.lock"
    ).splitlines()
    corpus: dict = {}
    retriever = getattr(pipeline, "_retriever", None)
    try:
        corpus["collection"] = retriever._collection
        corpus["points"] = retriever._client.count(retriever._collection, exact=True).count
    except Exception as e:  # noqa: BLE001
        corpus["error"] = type(e).__name__
    try:
        published = json.loads((REPO_ROOT / "deploy" / "corpus.json").read_text(encoding="utf-8"))
        corpus["published_snapshot_sha256"] = published.get("snapshot", {}).get("sha256")
    except Exception:  # noqa: BLE001
        pass
    describe = getattr(llm, "describe_tiers", None) or getattr(llm, "configured_tiers", None)
    return {
        "git": {
            "sha": _git("rev-parse", "HEAD"),
            "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
            "system_dirty": bool(dirty),
            "dirty_paths": [line[3:] for line in dirty],
        },
        "corpus": corpus,
        "embedder": {"model": EMBED_MODEL_ID, "revision": EMBED_REVISION},
        "llm": {"tiers": describe() if describe else None},
        "machine": {"platform": platform.platform(), "python": platform.python_version()},
    }


def search_manifest(pipeline, gazetteer: Path) -> dict:
    """How the run searched: the pipeline's SearchConfig, the reranker's state at the start
    and the gazetteer the router resolved entities against (path + sha256 as git stores it)."""
    from dataclasses import asdict

    from eval.sections import committed_sha256, repo_relative

    return {
        "search": asdict(pipeline._search),
        "reranker": pipeline.reranker_state(),
        "gazetteer": {"path": repo_relative(gazetteer), "sha256": committed_sha256(gazetteer)},
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Record one evaluation run (standard format).")
    p.add_argument("--label", required=True, help="slug, e.g. baseline, m3c")
    p.add_argument("--set", type=Path, default=DEFAULT_SET)
    p.add_argument("--pace", type=float, default=30, help="seconds between question starts")
    p.add_argument("-k", type=int, default=8)
    p.add_argument("--only", default="", help="comma-separated question ids")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--out", type=Path, default=DEFAULT_RUNS)
    p.add_argument("--no-ledger", action="store_true", help="smoke runs: don't add a ledger row")
    p.add_argument(
        "--gazetteer", type=Path, help="resolve entities against this gazetteer (M7a gate 5)"
    )
    args = p.parse_args(argv)

    from core.entity_resolver import GAZETTEER_FILE
    from core.generate import Generator
    from core.pipeline import Pipeline
    from eval.routing import build_router

    gazetteer = args.gazetteer or GAZETTEER_FILE
    pipeline, generator = Pipeline(router=build_router(gazetteer)), Generator()
    run_dir = record_run(
        questions_path=args.set,
        label=args.label,
        pipeline=pipeline,
        generator=generator,
        out_root=args.out,
        ledger_path=None if args.no_ledger else DEFAULT_LEDGER,
        pace_s=args.pace,
        k=args.k,
        only={x.strip() for x in args.only.split(",") if x.strip()} or None,
        limit=args.limit,
        manifest_extra={**system_manifest(pipeline), **search_manifest(pipeline, gazetteer)},
    )
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    print(f"\nrun: {run_dir}")
    print(json.dumps({k: summary[k] for k in ("n", "answered", "answer_rate", "errors")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
