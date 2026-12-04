"""
backend/eval/lists.py

Ranked lists for the retrieval evaluation (eval/preregistration-v2.md): every arm ×
routing, replayed from saved router decisions, ranked to depth 20 and mapped to units.

  cd backend   (needs the local Qdrant with the served collection)
  uv run python -m eval.lists --routing eval/routing/<ts>/decisions.jsonl --label baseline
  uv run python -m eval.lists --routing … --limit 3 --no-rerank --out <scratch>   # smoke

Arms: `vector` (the question as typed, no filters or boosts), `filters` (production filters
and fallbacks, no boosts), `boost` (production as served), `rerank` (`filters` at depth 40
re-scored by a pinned cross-encoder). The reranker lives here only; it never reaches serving.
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


def run_question(q: dict, decisions: dict, pipeline, retriever, units, reranker=None, depth=DEPTH):
    """{"qid", "lists": {name: [unit id | None]}, "chunks": {name: [[url, heading, title]]},
    "fallback": {name: bool}} for one question. A missing decision (routing error) gives
    empty lists for that routing: the error counts against the system."""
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
    return {"qid": q["id"], "lists": lists, "chunks": chunks, "fallback": fallback}


class _NoRouter:
    def route(self, *_a, **_k):
        raise RuntimeError("lists replay saved decisions; the router must not run")


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    from core.pipeline import Pipeline
    from core.retriever import Retriever
    from eval.questionset import SET_V2, load_set
    from eval.record import REPO_ROOT, _write_json, system_manifest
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
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char
    load_dotenv(REPO_ROOT / ".env")

    questions = [q for q in load_set(args.set)["questions"] if q["kind"] != "no_retrieval"]
    if args.limit:
        questions = questions[: args.limit]
    saved = {r["qid"]: r for r in read_records(args.routing) if r["repeat"] == args.repeat}
    missing = [q["id"] for q in questions if q["id"] not in saved]
    if missing:
        print(
            f"no saved decision (repeat {args.repeat}) for {len(missing)} questions: {missing[:5]}"
        )
        return 1

    units, units_info = load_units(args.payloads)
    retriever = Retriever()
    pipeline = Pipeline(router=_NoRouter(), retriever=retriever)
    system = system_manifest(pipeline)
    points = system["corpus"].get("points")
    if points != units_info["chunks"]:
        print(
            f"collection has {points} points, payloads {units_info['chunks']} rows:"
            " not the same corpus"
        )
        return 1
    reranker = None if args.no_rerank else CrossEncoderReranker()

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
            "system": system,
        },
    )
    with (out_dir / "lists.jsonl").open("w", encoding="utf-8") as f:
        for i, q in enumerate(questions, 1):
            rec = saved[q["id"]]
            actual = decision_from_dict(rec["decision"]) if rec["decision"] else None
            decisions = {"actual": actual, "oracle": oracle(actual, q["gold"])}
            row = run_question(q, decisions, pipeline, retriever, units, reranker=reranker)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(questions)}] {q['id']}")
    print(f"lists → {out_dir / 'lists.jsonl'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
