"""
backend/eval/embed_parity.py

Parity gate for the serving embedder: torch (sentence-transformers, which built
the corpus) vs ONNX Runtime (core/embedder.py, which embeds queries in prod).
Pass rules are PRE-REGISTERED (dev-docs/M3a-implementation.md §4.2); a failure
means stop and report, never tune around it.

  P1 query vectors   every eval question + bge query prefix, torch vs ONNX
                     → min cosine ≥ 0.999
  P2 passage vectors 200 random corpus points (fixed seed): ONNX embedding of the
                     stored passage text vs the vector stored in Qdrant
                     → min cosine ≥ 0.999
  P3 retrieval       per eval question, raw vector search (no filters, no boost):
                     the top-8 lists must match, rank by rank, up to true ties
                     (the torch scores of the two points at a rank differ < 1e-4)

Needs the `pipeline` dependency group (torch, sentence-transformers) and local
Qdrant with the `elden_ring` collection. Run from backend/:

    uv run python eval/embed_parity.py                 # report → eval/results/
    uv run python eval/embed_parity.py --write-golden  # tests/serving/data/…json
"""

from __future__ import annotations

import argparse
import base64
import json
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.embedder import EMBED_MODEL_ID, EMBED_REVISION, OnnxEmbedder  # noqa: E402
from core.retriever import (  # noqa: E402
    COLLECTION,
    QDRANT_API_KEY,
    QDRANT_HOST,
    QDRANT_HTTPS,
    QDRANT_PORT,
    QUERY_INSTRUCTION,
)

EVAL_DIR = Path(__file__).resolve().parent
RESULTS_DIR = EVAL_DIR / "results"
GOLDEN_PATH = (
    Path(__file__).resolve().parents[2] / "tests" / "serving" / "data" / "bge_query_golden.json"
)

MIN_COSINE = 0.999
TIE_TOLERANCE = 1e-4
TOP_K = 8
PASSAGE_SAMPLE = 200
SEED = 42

# Golden queries for the CI guard: short, typical, punctuation, numbers,
# non-ASCII, and one far past the 512-token limit (exercises truncation).
GOLDEN_QUERIES = [
    "ranni",
    "Who is Ranni the Witch?",
    "What does Radahn drop?",
    "Where's the Moonveil katana?!",
    "how do I beat Malenia, Blade of Miquella",
    "best strength weapons with 20+ scaling in the DLC",
    "Mohg, Lord of Blood — où est-il ?",
    "Ranni の 指輪 はどこ？",
    "Tarnished; Elden Lord / Erdtree: (lore) [summary]",
    "list all sorceries that cost less than 15 FP",
    "I am in the mountain top of the giants, How can I reach Mohgwyn Palace?",
    "weak to fire",
    "Godrick the Grafted grafting lore and his relation to Godfrey",
    "smithing stone bell bearing locations",
    "Messmer the Impaler Shadow of the Erdtree",
    "what is the Frenzied Flame ending",
    "12345",
    "Torrent",
    "how many somber ancient dragon smithing stones are in the DLC",
    "Tell me everything about the Haligtree. " * 120,  # ≫ 512 tokens
]


# ── inputs ──────────────────────────────────────────────────────────────────


def load_questions() -> list[str]:
    qs: list[str] = []
    for name in ("questions.json", "user_questions.json"):
        qs += [row["question"] for row in json.loads((EVAL_DIR / name).read_text("utf-8"))]
    for line in (EVAL_DIR / "eval_questions.txt").read_text("utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            qs.append(line)
    return list(dict.fromkeys(qs))  # dedupe, keep order


def prefixed(question: str) -> str:
    return f"{QUERY_INSTRUCTION} {question}"  # same string Retriever.embed_query builds


def load_torch_model():
    import sentence_transformers
    import torch
    from sentence_transformers import SentenceTransformer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SentenceTransformer(EMBED_MODEL_ID, device=device)  # as the retired embed.py did
    info = {
        "torch": torch.__version__,
        "sentence_transformers": sentence_transformers.__version__,
        "device": device,
    }
    return model, info


def torch_encode(model, text: str) -> np.ndarray:
    return np.asarray(model.encode(text, normalize_embeddings=True), dtype=np.float32)


def qdrant():
    from qdrant_client import QdrantClient

    return QdrantClient(
        host=QDRANT_HOST,
        port=QDRANT_PORT,
        api_key=QDRANT_API_KEY,
        https=QDRANT_HTTPS,
        check_compatibility=False,
    )


# ── checks ──────────────────────────────────────────────────────────────────


def cos_stats(values: list[float]) -> dict:
    arr = np.asarray(values)
    return {
        "n": len(values),
        "min": float(arr.min()),
        "p01": float(np.percentile(arr, 1)),
        "mean": float(arr.mean()),
    }


def check_p1(questions, st, onnx) -> tuple[dict, dict]:
    vecs = {}
    cosines = []
    for q in questions:
        t, o = torch_encode(st, prefixed(q)), onnx.encode(prefixed(q))
        vecs[q] = (t, o)
        cosines.append(float(np.dot(t, o)))
    stats = cos_stats(cosines)
    worst = sorted(zip(cosines, questions))[:3]
    stats["worst"] = [{"cosine": c, "question": q} for c, q in worst]
    stats["pass"] = stats["min"] >= MIN_COSINE
    return stats, vecs


def check_p2(client, onnx) -> dict:
    ids = []
    offset = None
    while True:
        points, offset = client.scroll(
            COLLECTION, limit=5000, offset=offset, with_payload=False, with_vectors=False
        )
        ids += [p.id for p in points]
        if offset is None:
            break
    sample = random.Random(SEED).sample(sorted(ids, key=str), PASSAGE_SAMPLE)
    points = client.retrieve(COLLECTION, ids=sample, with_payload=["text"], with_vectors=True)
    cosines = []
    for p in points:
        stored = np.asarray(p.vector, dtype=np.float32)
        stored /= np.linalg.norm(stored)
        cosines.append(float(np.dot(onnx.encode(p.payload["text"]), stored)))
    stats = cos_stats(cosines)
    stats["corpus_points"] = len(ids)
    stats["pass"] = len(points) == PASSAGE_SAMPLE and stats["min"] >= MIN_COSINE
    return stats


def check_p3(client, vecs: dict) -> dict:
    exact = tied = 0
    failures = []
    for q, (t, o) in vecs.items():
        t_hits = client.query_points(
            COLLECTION, query=t.tolist(), limit=TOP_K + 1, with_payload=False
        ).points
        o_ids = [
            h.id
            for h in client.query_points(
                COLLECTION, query=o.tolist(), limit=TOP_K, with_payload=False
            ).points
        ]
        t_ids = [h.id for h in t_hits[:TOP_K]]
        if o_ids == t_ids:
            exact += 1
            continue
        t_score = {h.id: h.score for h in t_hits}
        ok = all(
            oid in t_score and abs(t_score[oid] - t_score[tid]) < TIE_TOLERANCE
            for oid, tid in zip(o_ids, t_ids)
        )
        if ok:
            tied += 1
        else:
            failures.append({"question": q, "torch": t_ids, "onnx": o_ids})
    return {
        "n": len(vecs),
        "identical": exact,
        "tie_only_differences": tied,
        "failures": failures,
        "pass": not failures,
    }


# ── outputs ─────────────────────────────────────────────────────────────────


def write_report(report: dict) -> Path:
    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    json_path = RESULTS_DIR / f"embed_parity_{stamp}.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), "utf-8")
    p1, p2, p3 = report["P1"], report["P2"], report["P3"]
    verdict = "PASS" if report["pass"] else "FAIL"
    md = [
        f"# Embedder parity — {verdict}",
        "",
        f"Model `{EMBED_MODEL_ID}` · ONNX revision `{EMBED_REVISION}` · "
        f"torch {report['torch']['torch']} / sentence-transformers "
        f"{report['torch']['sentence_transformers']} on {report['torch']['device']}",
        "",
        "| Check | Rule | Result | Pass |",
        "| --- | --- | --- | --- |",
        f"| P1 query vectors (n={p1['n']}) | min cos ≥ {MIN_COSINE} | "
        f"min {p1['min']:.6f} · p01 {p1['p01']:.6f} · mean {p1['mean']:.6f} | {p1['pass']} |",
        f"| P2 passages vs Qdrant (n={p2['n']}) | min cos ≥ {MIN_COSINE} | "
        f"min {p2['min']:.6f} · p01 {p2['p01']:.6f} · mean {p2['mean']:.6f} | {p2['pass']} |",
        f"| P3 top-{TOP_K} (n={p3['n']}) | identical up to ties < {TIE_TOLERANCE} | "
        f"{p3['identical']} identical · {p3['tie_only_differences']} tie-only · "
        f"{len(p3['failures'])} failures | {p3['pass']} |",
    ]
    json_path.with_suffix(".md").write_text("\n".join(md) + "\n", "utf-8")
    return json_path


def write_golden(st, torch_info) -> None:
    rows = []
    for q in GOLDEN_QUERIES:
        vec = torch_encode(st, prefixed(q)).astype("<f4")
        rows.append({"query": q, "vector_f32le_b64": base64.b64encode(vec.tobytes()).decode()})
    GOLDEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    golden = {
        "model": EMBED_MODEL_ID,
        "onnx_revision": EMBED_REVISION,
        "query_prefix": QUERY_INSTRUCTION,
        "min_cosine": MIN_COSINE,
        "generated_with": torch_info,
        "queries": rows,
    }
    GOLDEN_PATH.write_text(json.dumps(golden, indent=1, ensure_ascii=False) + "\n", "utf-8")
    print(f"wrote {len(rows)} golden vectors → {GOLDEN_PATH}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--write-golden", action="store_true")
    args = ap.parse_args()

    st, torch_info = load_torch_model()
    if args.write_golden:
        write_golden(st, torch_info)
        return 0

    onnx = OnnxEmbedder()
    client = qdrant()
    questions = load_questions()
    p1, vecs = check_p1(questions, st, onnx)
    p2 = check_p2(client, onnx)
    p3 = check_p3(client, vecs)
    report = {"torch": torch_info, "P1": p1, "P2": p2, "P3": p3}
    report["pass"] = p1["pass"] and p2["pass"] and p3["pass"]
    path = write_report(report)
    print(path.with_suffix(".md").read_text("utf-8"))
    print(f"report → {path}")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
