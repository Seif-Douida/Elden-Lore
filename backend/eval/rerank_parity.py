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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--key", required=True, choices=sorted(RERANK_MODELS))
    ap.add_argument("--write-golden", action="store_true")
    args = ap.parse_args()
    spec = RERANK_MODELS[args.key]
    if spec.quantized:
        ap.error(f"{args.key} is a quantized file: no torch twin, dev measures it directly")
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
