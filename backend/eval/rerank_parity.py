"""
backend/eval/rerank_parity.py

Parity gate for the serving cross-encoder (M7a): sentence-transformers' CrossEncoder
on torch vs ONNX Runtime (core/reranker.py), for an fp32 file. Rule (design §3): a
maximum score difference <= 1e-3, and the same order. A failing model is dropped from
the `dev` arms, never tuned around. Quantized files have no torch twin: `dev`
measures them directly.

The pairs are synthetic (written for this file; no wiki text). Four are longer than
512 tokens, one with a long query, so truncation is exercised on both sides.

Needs the `pipeline` dependency group (torch, sentence-transformers). Run from backend/:

    uv run python eval/rerank_parity.py --key minilm6              # report to stdout
    uv run python eval/rerank_parity.py --key minilm6 --write-golden

--dev-run <grid run dir> (design §3, M7a Task 5): the same rule on the real `dev` pools. Every
pool the run scored is rebuilt (saved decisions replayed against the run's collection; needs
the local Qdrant), the ONNX scores come from the grid's score cache, torch scores the same
pairs. Pass: max diff <= 1e-3 and the same top 8 in every pool up to exact ties. Writes
parity_dev_<key>.json into the run dir.

    uv run python eval/rerank_parity.py --key minilm6 --dev-run eval/runs/<ts>_m7a_dev
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.reranker import MAX_TOKENS, RERANK_MODELS, OnnxReranker  # noqa: E402

MAX_ABS_DIFF = 1e-3
GOLDEN_PATH = (
    Path(__file__).resolve().parents[2] / "tests" / "serving" / "data" / "rerank_golden.json"
)

_LONG = (
    "The old keeper of the bridge tells every traveller the same story about the lantern "
    "that never goes out, the river that runs uphill at dusk, and the bell that rings "
    "once for each soul that crosses without paying the toll. "
)

QUERIES = [
    "how do I open the sealed gate in the eastern tower",
    "which shield blocks lightning damage best",
    "who forged the twin crescent blades",
    "where can I find the lantern keeper",
    "what does the frost moth talisman do",
    "how much stamina does a heavy greatsword swing cost",
    "is the marsh hag a merchant or an enemy",
    "what drops from the bone colossus",
    "how do I reach the floating library",
    "why did the river knight betray the queen",
]

PASSAGES = [
    [
        "The sealed gate in the eastern tower opens when both brass levers on the upper "
        "balcony are pulled within a few seconds of each other.",
        "The western tower holds a merchant who sells rope arrows and smoked fish.",
        "Towers in the valley were built by the stonemason guild after the long winter.",
    ],
    [
        "The Copper Aegis has the highest lightning absorption of any medium shield, at "
        "sixty-five percent, but it weighs more than most greatshields.",
        "Lightning damage is dealt mostly by storm priests and the sky drake.",
        "Shields can be buffed with resin to add elemental damage to shield bashes.",
    ],
    [
        "The twin crescent blades were forged by the smith Oduna from a fallen star, as a "
        "wedding gift for the two moon princes.",
        "Curved swords scale primarily with dexterity and favour quick slashes.",
        "Oduna's forge lies cold beneath the glacier; its anvil still hums at night.",
    ],
    [
        "You find the lantern keeper at the far end of the toll bridge. " + _LONG * 30,
        "Lanterns can be equipped on the belt to light caves without using a hand.",
        "The keeper's lantern is said to burn with the light of a dead star.",
    ],
    [
        "The Frost Moth Talisman raises resistance to frostbite and slows the frostbite "
        "build-up meter by about a third while equipped.",
        "Moths gather around the cold lamps of the northern shrine.",
        "Talismans are worn in up to four slots, unlocked as the journey goes on.",
    ],
    [
        "A heavy two-handed swing of a greatsword costs about thirty-two stamina, and a "
        "running attack costs a little more. " + _LONG * 25,
        "Stamina regenerates faster when no shield is raised.",
        "Greatswords are found in the castle armoury and on fallen knights.",
    ],
    [
        "The marsh hag is a wandering merchant who sells poison remedies and moss; she only "
        "becomes hostile if attacked twice.",
        "Hags in the old tales stole children and turned them into frogs.",
        "The marsh is poisonous; wear the reed mask to cross it safely.",
    ],
    [
        "The bone colossus drops the Marrow Hammer and three ancient bone shards when "
        "defeated for the first time.",
        "Colossi are slow but their stomp attacks cover a wide area.",
        "Bone shards are used to upgrade spirit summons at the round table smith.",
    ],
    [
        "To reach the floating library, ride the spirit spring behind the waterfall, then "
        "climb the chains that hang from the library's underside.",
        "The library holds scrolls of glintstone sorcery and a sleeping archivist.",
        "Floating ruins drift slowly to the east over the course of a day.",
    ],
    [
        "The river knight turned on the queen after she gave his order's lands to the "
        "foreign mercenaries who had won the siege. " + _LONG * 40,
        "Knights of the river order wear blue tabards stitched with a heron.",
        "The queen's court moved to the summer palace after the betrayal.",
    ],
]

# One pair with a long query and a long passage: longest_first trims both sides.
LONG_QUERY = ("Tell me everything about the toll bridge and its keeper. " + _LONG * 12).strip()


def synthetic_pairs() -> list[tuple[str, str]]:
    pairs = [(q, p) for q, ps in zip(QUERIES, PASSAGES, strict=True) for p in ps]
    pairs[-1] = (LONG_QUERY, PASSAGES[3][0])
    return pairs


def torch_scores(model_id: str, revision: str, pairs: list[tuple[str, str]]) -> list[float]:
    import torch
    from sentence_transformers import CrossEncoder

    model = CrossEncoder(
        model_id,
        revision=revision,
        max_length=MAX_TOKENS,
        activation_fn=torch.nn.Identity(),
        device="cpu",
        # transformers 5 loads a checkpoint in its stored dtype; mxbai's is float16,
        # which would make the reference coarser than the fp32 ONNX file under test.
        model_kwargs={"dtype": torch.float32},
    )
    return [float(s) for s in model.predict(pairs, batch_size=16, convert_to_numpy=True)]


def onnx_scores(reranker: OnnxReranker, pairs: list[tuple[str, str]]) -> list[float]:
    # one query per call, as in serving
    return [reranker.score(q, [p])[0] for q, p in pairs]


def onnx_scores_batched(reranker: OnnxReranker, pairs: list[tuple[str, str]]) -> list[float]:
    """Each query's passages in one call with batch_size > 1: padding must not move a score."""
    out: list[float] = [0.0] * len(pairs)
    by_query: dict[str, list[int]] = {}
    for i, (q, _) in enumerate(pairs):
        by_query.setdefault(q, []).append(i)
    for q, idx in by_query.items():
        for i, s in zip(idx, reranker.score(q, [pairs[i][1] for i in idx]), strict=True):
            out[i] = s
    return out


def order(scores: list[float]) -> list[int]:
    return sorted(range(len(scores)), key=lambda i: -scores[i])


def compare(ref: list[float], got: list[float]) -> dict:
    diffs = [abs(a - b) for a, b in zip(ref, got, strict=True)]
    worst = max(diffs)
    same_order = order(ref) == order(got)
    return {
        "max_abs_diff": worst,
        "same_order": same_order,
        "pass": worst <= MAX_ABS_DIFF and same_order,
    }


def top_k_agrees(ref: list[float], got: list[float], k: int = 8) -> bool:
    """The top k by `got` match the top k by `ref` position by position, where two passages
    with exactly the same reference score may swap."""
    ref_top, got_top = order(ref)[:k], order(got)[:k]
    return all(ref[a] == ref[b] for a, b in zip(ref_top, got_top, strict=True))


def dev_pools(run_dir: Path) -> list[tuple[str, str, list[str]]]:
    """(label, query, texts) for every pool a grid run scored, rebuilt from its manifest."""
    from dotenv import load_dotenv

    from core.pipeline import Pipeline, SearchConfig
    from core.retriever import Retriever
    from eval.lists import ARM_GRID, POOLS, ROUTINGS, _NoRouter, pick_questions
    from eval.questionset import load_set
    from eval.record import REPO_ROOT
    from eval.routing import decision_from_dict, oracle, read_records

    load_dotenv(REPO_ROOT / ".env")
    m = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    qs = m["question_set"]
    questions = pick_questions(load_set(REPO_ROOT / qs["path"])["questions"], qs.get("split"))
    saved = {
        r["qid"]: r
        for r in read_records(REPO_ROOT / m["routing"]["path"])
        if r["repeat"] == m["routing"]["repeat"]
    }
    retriever = Retriever(collection=m["system"]["corpus"]["collection"])
    pipeline = Pipeline(router=_NoRouter(), retriever=retriever, search=SearchConfig())
    shapes = list(dict.fromkeys(ARM_GRID[a][0] for a in m["arms"]))
    out = []
    for q in questions:
        rec = saved[q["id"]]
        actual = decision_from_dict(rec["decision"]) if rec["decision"] else None
        decisions = {"actual": actual, "oracle": oracle(actual, q["gold"])}
        for routing in ROUTINGS:
            d = decisions[routing]
            if d is None:
                continue
            for shape in shapes:
                cfg = POOLS[shape]
                pool, _ = pipeline.candidates(q["question"], d, cfg.pool_n, cfg)
                query = d.retrieval_query or q["question"]
                out.append((f"{q['id']}/{routing}/{shape}", query, [c.chunk.text for c in pool]))
    return out


def dev_check(key: str, run_dir: Path) -> dict:
    from eval.rerank_cache import ScoreCache

    spec = RERANK_MODELS[key]
    pools = dev_pools(run_dir)
    cache, reranker = ScoreCache(), OnnxReranker(spec)
    pairs = list(dict.fromkeys((q, t) for _, q, texts in pools for t in texts))
    print(f"{len(pools)} pools, {len(pairs)} distinct pairs", file=sys.stderr)
    ref = dict(zip(pairs, torch_scores(spec.model_id, spec.revision, pairs), strict=True))
    worst, flips = 0.0, []
    for label, q, texts in pools:
        got = cache.scores(reranker, q, texts)
        want = [ref[(q, t)] for t in texts]
        worst = max([worst, *(abs(a - b) for a, b in zip(want, got, strict=True))])
        if not top_k_agrees(want, got, k=8):
            flips.append(label)
    return {
        "key": key,
        "model": spec.model_id,
        "onnx_file": spec.onnx_file,
        "run": run_dir.name,
        "pools": len(pools),
        "pairs": len(pairs),
        "max_abs_diff": worst,
        "top8_flips": flips,
        "pass": worst <= MAX_ABS_DIFF and not flips,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--key", required=True, choices=sorted(RERANK_MODELS))
    ap.add_argument("--write-golden", action="store_true")
    ap.add_argument("--dev-run", type=Path, help="grid run dir: check on its real dev pools")
    args = ap.parse_args()
    spec = RERANK_MODELS[args.key]
    if spec.quantized:
        ap.error(f"{args.key} is a quantized file: no torch twin, dev measures it directly")
    if args.dev_run:
        result = dev_check(args.key, args.dev_run)
        out = args.dev_run / f"parity_dev_{args.key}.json"
        out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=1))
        return 0 if result["pass"] else 1
    pairs = synthetic_pairs()
    ref = torch_scores(spec.model_id, spec.revision, pairs)
    single = compare(ref, onnx_scores(OnnxReranker(spec), pairs))
    batched = compare(ref, onnx_scores_batched(OnnxReranker(spec, batch_size=16), pairs))
    result = {
        "key": spec.key,
        "model": spec.model_id,
        "pairs": len(pairs),
        **single,
        "batched": batched,
        "pass": single["pass"] and batched["pass"],
    }
    print(json.dumps(result, indent=1))
    if args.write_golden:
        if not result["pass"]:
            print("parity failed: golden not written", file=sys.stderr)
            return 1
        golden = {
            "key": spec.key,
            "model": spec.model_id,
            "revision": spec.revision,
            "onnx_file": spec.onnx_file,
            "max_abs_diff": MAX_ABS_DIFF,
            "pairs": [[q, p] for q, p in pairs],
            "torch_scores": ref,
        }
        GOLDEN_PATH.write_text(json.dumps(golden, indent=1, ensure_ascii=False) + "\n", "utf-8")
        print(f"wrote {len(pairs)} golden scores -> {GOLDEN_PATH}")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
