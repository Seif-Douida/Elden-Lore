"""
backend/eval/lists.py

Ranked lists for the retrieval evaluation (eval/preregistration-v2.md): every arm ×
routing, replayed from saved router decisions, ranked to depth 20 and mapped to units.

  cd backend   (needs the local Qdrant with the served collection)
  uv run python -m eval.lists --routing eval/routing/<ts>/decisions.jsonl --label baseline
  uv run python -m eval.lists --routing … --limit 3 --no-rerank --out <scratch>   # smoke

Arms: `vector` (the question as typed, no filters or boosts), `filters` (production filters
and fallbacks, no boosts), `boost` (production as served), `rerank` (`filters` at depth 40
re-scored by a pinned cross-encoder; M5a/M4c only, not run with --arms).

M7a grid (`--arms grid` or a comma list of ARM_GRID keys): `rr_<pool>_<model>_<prior>_<routing>`,
built with the serving code itself (Pipeline.candidates + order_pool) and the ONNX rerankers
of core/reranker.py. Pools: f20 / f40 (filtered only), fu20 / fu40 / fu80 (filtered +
unfiltered, n per source), fug40 / fug80 (+ the link-graph neighbourhood, needs --pages).
Prior p1 lifts the routed entity's own page by half a score SD. Scores go through
eval/rerank_cache.py. Grid lists store unit ids only (no chunk refs) and each row records
`pool_sizes`. `--arms f20,fu20:minilm6` = those pools x models x both priors; `--split dev`.

  uv run python -m eval.lists --routing … --collection elden_ring_m4c_20261205 \
      --payloads <build>/embeddings/payloads.jsonl --pages <build>/pages.jsonl --arms grid
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
RUNS_DIR = EVAL_DIR / "runs"
DEPTH = 20
RERANK_DEPTH = 40
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RERANK_REVISION = "c5ee24cb16019beea0893ab7796b1df96625c6b8"
ROUTINGS = ("actual", "oracle")
LIST_NAMES = ["vector"] + [f"{arm}_{r}" for r in ROUTINGS for arm in ("filters", "boost", "rerank")]


def _pools() -> dict:
    from core.pipeline import SearchConfig

    def cfg(n, unfiltered, graph):
        return SearchConfig(rerank=True, pool_n=n, unfiltered=unfiltered, graph=graph)

    return {
        "f20": cfg(20, False, False),
        "fu20": cfg(20, True, False),
        "f40": cfg(40, False, False),
        "fu40": cfg(40, True, False),
        "fu80": cfg(80, True, False),
        "fug40": cfg(40, True, True),
        "fug80": cfg(80, True, True),
    }


def _grid() -> dict[str, tuple[str, str, bool]]:
    from core.reranker import RERANK_MODELS

    return {
        f"{pool}_{model}_{prior}": (pool, model, prior == "p1")
        for pool in POOLS
        for model in RERANK_MODELS
        for prior in ("p0", "p1")
    }


POOLS = _pools()
ARM_GRID = _grid()  # arm key -> (pool, model key, entity prior)


def expand_arms(spec: str) -> list[str]:
    """'grid', a comma list of ARM_GRID keys, or '<pools>:<models>' (comma lists; both priors).
    Raises ValueError on an unknown pool, model or arm."""
    if spec == "grid":
        return list(ARM_GRID)
    if ":" in spec:
        pools, models = (part.split(",") for part in spec.split(":", 1))
        arms = [f"{p}_{m}_{prior}" for p in pools for m in models for prior in ("p0", "p1")]
    else:
        arms = spec.split(",")
    unknown = [a for a in arms if a not in ARM_GRID]
    if unknown:
        raise ValueError(f"unknown arms: {unknown}")
    return arms


def pick_questions(questions: list[dict], split: str | None = None, limit=None) -> list[dict]:
    """The questions with retrieval gold, optionally one split only, optionally the first n."""
    picked = [
        q
        for q in questions
        if q["kind"] != "no_retrieval" and (split is None or q.get("split") == split)
    ]
    return picked[:limit] if limit else picked


class CrossEncoderReranker:
    """The pinned cross-encoder (sentence-transformers, imported lazily: eval only)."""

    def __init__(self) -> None:
        from sentence_transformers import CrossEncoder

        self._model = CrossEncoder(RERANK_MODEL, revision=RERANK_REVISION, max_length=512)

    def score(self, query: str, texts: list[str]) -> list[float]:
        if not texts:
            return []
        return [float(s) for s in self._model.predict([(query, t) for t in texts])]


def _entries(chunks, units) -> tuple[list, list]:
    ids = [units.unit_of(c.url, c.section_heading) for c in chunks]
    refs = [[c.url, c.section_heading, c.title] for c in chunks]
    return ids, refs


def run_question(
    q: dict,
    decisions: dict,
    pipeline,
    retriever,
    units,
    reranker=None,
    depth=DEPTH,
    arms: list[str] | None = None,
    rerankers: dict | None = None,
    cache=None,
):
    """{"qid", "lists": {name: [unit id | None]}, "chunks": {name: [[url, heading, title]]},
    "fallback": {name: bool}} for one question, plus "pool_sizes" with `arms`. A missing
    decision (routing error) gives empty lists for that routing: the error counts against
    the system."""
    lists: dict[str, list] = {}
    chunks: dict[str, list] = {}
    fallback: dict[str, bool] = {}

    def put(name, found, fell_back=False):
        lists[name], chunks[name] = _entries(found, units)
        fallback[name] = fell_back

    put("vector", retriever.retrieve(q["question"], k=depth))
    for routing in ROUTINGS:
        d = decisions.get(routing)
        if d is None:
            for arm in ("filters", "boost") + (("rerank",) if reranker else ()):
                put(f"{arm}_{routing}", [])
            continue
        res = pipeline.retrieve_for(q["question"], d, k=depth, boost=False)
        put(f"filters_{routing}", res.chunks, res.entity_fallback)
        res = pipeline.retrieve_for(q["question"], d, k=depth)
        put(f"boost_{routing}", res.chunks, res.entity_fallback)
        if reranker is not None:
            res = pipeline.retrieve_for(q["question"], d, k=RERANK_DEPTH, boost=False)
            scores = reranker.score(
                d.retrieval_query or q["question"], [c.text for c in res.chunks]
            )
            order = sorted(range(len(res.chunks)), key=lambda i: -scores[i])  # stable
            put(f"rerank_{routing}", [res.chunks[i] for i in order[:depth]], res.entity_fallback)
    row = {"qid": q["id"], "lists": lists, "chunks": chunks, "fallback": fallback}
    if arms:
        grid, sizes = _grid_lists(q, decisions, pipeline, units, depth, arms, rerankers, cache)
        for name, (ids, fell_back) in grid.items():
            lists[name], fallback[name] = ids, fell_back
        row["pool_sizes"] = sizes
    return row


def _grid_lists(q, decisions, pipeline, units, depth, arms, rerankers, cache):
    """({"rr_<arm>_<routing>": (unit ids, entity_fallback)}, {"<pool>_<routing>": size}).
    One pool per (pool shape, routing); every model scores it once (through the cache)
    and both priors order it."""
    from core.pipeline import order_pool

    out: dict = {}
    sizes: dict[str, int] = {}
    by_pool: dict[str, list[str]] = {}
    for arm in arms:
        by_pool.setdefault(ARM_GRID[arm][0], []).append(arm)
    for routing in ROUTINGS:
        d = decisions.get(routing)
        for pool_key, pool_arms in by_pool.items():
            if d is None:
                for arm in pool_arms:
                    out[f"rr_{arm}_{routing}"] = ([], False)
                continue
            cfg = POOLS[pool_key]
            pool, res = pipeline.candidates(q["question"], d, cfg.pool_n, cfg)
            sizes[f"{pool_key}_{routing}"] = len(pool)
            query = d.retrieval_query or q["question"]
            texts = [c.chunk.text for c in pool]
            scored: dict[str, list[float]] = {}
            for arm in pool_arms:
                _, model, prior = ARM_GRID[arm]
                if model not in scored:
                    rr = rerankers[model]
                    scored[model] = (
                        cache.scores(rr, query, texts) if cache else rr.score(query, texts)
                    )
                ranked = order_pool(pool, scored[model], depth, res.search_entities, prior)
                ids = [units.unit_of(c.url, c.section_heading) for c in ranked]
                out[f"rr_{arm}_{routing}"] = (ids, res.entity_fallback)
    return out, sizes


class _NoRouter:
    def route(self, *_a, **_k):
        raise RuntimeError("lists replay saved decisions; the router must not run")


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    from core.pipeline import Pipeline, SearchConfig
    from core.reranker import RERANK_MODELS, OnnxReranker
    from core.retriever import Retriever
    from eval.link_graph import LinkGraph
    from eval.questionset import SET_V2, load_set
    from eval.record import REPO_ROOT, _write_json, system_manifest
    from eval.rerank_cache import ScoreCache
    from eval.routing import decision_from_dict, oracle, read_records
    from eval.sections import DEFAULT_PAYLOADS, committed_sha256, load_units, repo_relative

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--routing", type=Path, required=True, help="decisions.jsonl")
    ap.add_argument("--repeat", type=int, default=1, help="which saved repeat is 'actual'")
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument("--payloads", type=Path, default=DEFAULT_PAYLOADS)
    ap.add_argument("--label", default="baseline")
    ap.add_argument("--out", type=Path, help="run dir (default eval/runs/<UTC ts>_<label>)")
    ap.add_argument("--no-rerank", action="store_true")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--collection", help="Qdrant collection (default: QDRANT_COLLECTION_NAME)")
    ap.add_argument(
        "--arms", help="M7a grid: 'grid', a comma list of ARM_GRID keys, or '<pools>:<models>'"
    )
    ap.add_argument("--split", choices=("dev", "test"), help="only this split of the set")
    ap.add_argument("--pages", type=Path, help="the build's pages.jsonl (link-graph pools)")
    ap.add_argument("--score-cache", type=Path, help="sqlite score cache (default: data dir)")
    args = ap.parse_args(argv)
    arms = None
    if args.arms:
        try:
            arms = expand_arms(args.arms)
        except ValueError as e:
            ap.error(str(e))
        if any(POOLS[ARM_GRID[a][0]].graph for a in arms) and not args.pages:
            ap.error("graph pools (fug*) need --pages")
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char
    load_dotenv(REPO_ROOT / ".env")

    questions = pick_questions(load_set(args.set)["questions"], args.split, args.limit)
    saved = {r["qid"]: r for r in read_records(args.routing) if r["repeat"] == args.repeat}
    missing = [q["id"] for q in questions if q["id"] not in saved]
    if missing:
        print(
            f"no saved decision (repeat {args.repeat}) for {len(missing)} questions: {missing[:5]}"
        )
        return 1

    units, units_info = load_units(args.payloads)
    retriever = Retriever(collection=args.collection) if args.collection else Retriever()
    graph = LinkGraph.from_pages(args.pages) if args.pages else None
    pipeline = Pipeline(router=_NoRouter(), retriever=retriever, search=SearchConfig(), graph=graph)
    system = system_manifest(pipeline)
    points = system["corpus"].get("points")
    if points != units_info["chunks"]:
        print(
            f"collection has {points} points, payloads {units_info['chunks']} rows:"
            " not the same corpus"
        )
        return 1
    reranker = None if (args.no_rerank or arms) else CrossEncoderReranker()
    rerankers, cache = {}, None
    if arms:
        for model in dict.fromkeys(ARM_GRID[a][1] for a in arms):
            rerankers[model] = OnnxReranker(RERANK_MODELS[model])
        cache = ScoreCache(args.score_cache) if args.score_cache else ScoreCache()

    out_dir = args.out or RUNS_DIR / f"{datetime.now(UTC):%Y%m%d-%H%M}_{args.label}"
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        out_dir / "manifest.json",
        {
            "kind": "retrieval-v2",
            "label": args.label,
            "created": datetime.now(UTC).isoformat(timespec="seconds"),
            "question_set": {
                "path": repo_relative(args.set),
                "sha256": committed_sha256(args.set),
                "n": len(questions),
                "split": args.split,
            },
            "routing": {
                "path": repo_relative(args.routing),
                "sha256": committed_sha256(args.routing),
                "repeat": args.repeat,
            },
            "units": units_info,
            "depth": DEPTH,
            "reranker": None
            if reranker is None
            else {"model": RERANK_MODEL, "revision": RERANK_REVISION},
            "arms": arms,
            "rerankers": {
                k: {"model": r.spec.model_id, "revision": r.spec.revision, "onnx": r.spec.onnx_file}
                for k, r in rerankers.items()
            },
            "graph": None
            if graph is None
            else {"pages": repo_relative(args.pages), "sha256": committed_sha256(args.pages)},
            "system": system,
        },
    )
    with (out_dir / "lists.jsonl").open("w", encoding="utf-8") as f:
        for i, q in enumerate(questions, 1):
            rec = saved[q["id"]]
            actual = decision_from_dict(rec["decision"]) if rec["decision"] else None
            decisions = {"actual": actual, "oracle": oracle(actual, q["gold"])}
            row = run_question(
                q,
                decisions,
                pipeline,
                retriever,
                units,
                reranker=reranker,
                arms=arms,
                rerankers=rerankers,
                cache=cache,
            )
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(questions)}] {q['id']}")
    print(f"lists → {out_dir / 'lists.jsonl'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
