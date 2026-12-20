"""
deploy/bench/rerank_bench.py

Latency bench for the M7a rerankers, run on the VM inside the API image (the
maintainer runs it; see dev-docs/M7a-plan.md, STOP A). It imports only what the
image has (numpy, onnxruntime, tokenizers, huggingface_hub, and backend/core).

  download   fetch the pinned reranker files into --cache-dir (needs network)
  reference  laptop: score the parity pairs with every key -> reference_scores.json
  run        time every key: one fresh process per (key, threads), so peak memory
             is per file; prints one JSON report to stdout, progress to stderr

Per (key, threads): load the bge embedder (from the image's cache) and the reranker,
one warm-up call, then pool sizes 20..160 x 30 timed calls on synthetic passages whose
word counts follow the M4c chunk-length profile in pairs.json. A size whose median
after 5 calls is above --max-ms (3x the 800 ms budget) stops that run: larger pools
would only be slower. Parity: the VM's scores on the 30 parity pairs against the
laptop's, same order and max |diff| <= 0.01 (design §3).

Layout: this file sits in deploy/bench/ next to backend/core (a repo checkout or a
`git archive` of both), and finds core/ at ../../backend.
"""

from __future__ import annotations

import argparse
import json
import platform
import random
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))

PAIRS = HERE / "pairs.json"
REFERENCE = HERE / "reference_scores.json"
SIZES = [20, 40, 60, 80, 120, 160]
THREADS = [2, 4]
REPEATS = 30
EARLY_CHECK = 5
MAX_MS = 2400.0
PARITY_MAX_DIFF = 0.01

# Synthetic vocabulary: plain words, names and numbers, so the token count per word
# lands near real wiki chunks (about 1.4 WordPiece tokens per word).
_WORDS = (
    "the of and to a in is for on with as by at from that this it be are was "
    "sword shield knight castle tower bridge river marsh lantern bell queen moon star "
    "frost poison stamina damage weight scaling strength dexterity faith arcane "
    "Oduna Velmire Karsk Ithrael Moorvane Sablethorn Quillon Drevakh "
    "12 25 40 65 100 150 2.5 7.8 +3 x2"
).split()


def synthetic_passages(n: int, profile: list[int], seed: int) -> list[str]:
    """n passages; each one's word count is drawn from `profile`. Deterministic."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        length = rng.choice(profile)
        out.append(" ".join(rng.choice(_WORDS) for _ in range(length)))
    return out


def _quantile(sorted_ms: list[float], q: float) -> float:
    pos = q * (len(sorted_ms) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_ms) - 1)
    return sorted_ms[lo] + (sorted_ms[hi] - sorted_ms[lo]) * (pos - lo)


def percentiles(ms: list[float]) -> dict:
    s = sorted(ms)
    return {
        "n": len(s),
        "p50": round(_quantile(s, 0.50), 3),
        "p95": round(_quantile(s, 0.95), 3),
        "max": round(s[-1], 3),
    }


def _order(scores: list[float]) -> list[int]:
    return sorted(range(len(scores)), key=lambda i: -scores[i])


def parity(ref: dict, got: dict) -> dict:
    """Per key: same order and max |diff| <= 0.01 against the reference scores."""
    out = {}
    for key, scores in got.items():
        if key not in ref:
            out[key] = {"pass": False, "reason": "no reference"}
            continue
        worst = max(abs(a - b) for a, b in zip(ref[key], scores, strict=True))
        same = _order(ref[key]) == _order(scores)
        out[key] = {
            "max_abs_diff": worst,
            "same_order": same,
            "pass": same and worst <= PARITY_MAX_DIFF,
        }
    return out


def _load_pairs() -> dict:
    return json.loads(PAIRS.read_text(encoding="utf-8"))


def _peak_rss_mb() -> float | None:
    try:
        import resource
    except ImportError:  # Windows (laptop smoke run)
        return None
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)  # KB on Linux


def _parity_scores(reranker, pairs: list[list[str]]) -> list[float]:
    return [reranker.score(q, [p])[0] for q, p in pairs]


def _keys(arg: str | None) -> list[str]:
    from core.reranker import RERANK_MODELS

    keys = arg.split(",") if arg else list(RERANK_MODELS)
    unknown = [k for k in keys if k not in RERANK_MODELS]
    if unknown:
        raise SystemExit(f"unknown keys: {unknown}")
    return keys


def cmd_download(args) -> int:
    from core.reranker import RERANK_MODELS, ensure_reranker_files

    for key in _keys(args.keys):
        onnx_path, _, _ = ensure_reranker_files(RERANK_MODELS[key], args.cache_dir)
        print(f"{key}: {onnx_path.stat().st_size / 1e6:.0f} MB", file=sys.stderr)
    return 0


def cmd_reference(args) -> int:
    from core.reranker import RERANK_MODELS, OnnxReranker

    pairs = _load_pairs()["parity_pairs"]
    scores = {}
    for key in _keys(args.keys):
        scores[key] = _parity_scores(
            OnnxReranker(RERANK_MODELS[key], cache_dir=args.cache_dir), pairs
        )
        print(f"{key}: done", file=sys.stderr)
    doc = {"machine": platform.machine(), "system": platform.system(), "scores": scores}
    REFERENCE.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {REFERENCE}", file=sys.stderr)
    return 0


def cmd_one(args) -> int:
    """One (key, threads) measurement, in its own process. Prints one JSON line."""
    from core.embedder import OnnxEmbedder
    from core.reranker import RERANK_MODELS, OnnxReranker

    data = _load_pairs()
    queries, profile = data["queries"], data["profile"]
    t0 = time.perf_counter()
    embedder = OnnxEmbedder(threads=args.threads)
    embedder.encode(queries[0])
    t1 = time.perf_counter()
    reranker = OnnxReranker(
        RERANK_MODELS[args.key],
        threads=args.threads,
        cache_dir=args.cache_dir,
        batch_size=args.batch_size,
    )
    load_s = time.perf_counter() - t1
    parity_scores = _parity_scores(reranker, data["parity_pairs"])
    reranker.score(queries[0], synthetic_passages(20, profile, seed=0))  # warm-up
    sizes, stopped_at = {}, None
    for size in args.sizes:
        ms: list[float] = []
        for r in range(args.repeats):
            passages = synthetic_passages(size, profile, seed=size * 1000 + r)
            start = time.perf_counter()
            reranker.score(queries[r % len(queries)], passages)
            ms.append((time.perf_counter() - start) * 1000)
            if len(ms) == EARLY_CHECK and statistics.median(ms) > args.max_ms:
                stopped_at = size
                break
        sizes[str(size)] = percentiles(ms)
        if stopped_at is not None:
            break
    print(
        json.dumps(
            {
                "embedder_load_s": round(t1 - t0, 2),
                "load_s": round(load_s, 2),
                "peak_rss_mb": _peak_rss_mb(),
                "sizes": sizes,
                "stopped_early_at": stopped_at,
                "parity_scores": parity_scores,
            }
        )
    )
    return 0


def cmd_run(args) -> int:
    from core.reranker import RERANK_MODELS

    ref = json.loads(REFERENCE.read_text(encoding="utf-8")) if REFERENCE.exists() else None
    report = {
        "bench": "m7a-rerank",
        "version": 1,
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "host": {
            "machine": platform.machine(),
            "system": platform.system(),
            "cpu_count": __import__("os").cpu_count(),
            "python": platform.python_version(),
        },
        "sizes": args.sizes,
        "threads": args.threads,
        "repeats": args.repeats,
        "max_ms": args.max_ms,
        "batch_size": args.batch_size,
        "reference_machine": ref and ref["machine"],
        "results": {},
    }
    got = {}
    for key in _keys(args.keys):
        spec = RERANK_MODELS[key]
        entry = {"file": spec.onnx_file, "quantized": spec.quantized, "threads": {}}
        for threads in args.threads:
            print(f"{key} threads={threads} ...", file=sys.stderr, flush=True)
            cmd = [sys.executable, str(Path(__file__).resolve()), "_one", "--key", key]
            cmd += ["--threads", str(threads), "--repeats", str(args.repeats)]
            cmd += ["--max-ms", str(args.max_ms), "--sizes", ",".join(map(str, args.sizes))]
            cmd += ["--batch-size", str(args.batch_size)]
            if args.cache_dir:
                cmd += ["--cache-dir", args.cache_dir]
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:  # e.g. killed by the container's memory cap
                entry["threads"][str(threads)] = {
                    "error": f"exit {proc.returncode}",
                    "stderr_tail": proc.stderr[-800:],
                }
                continue
            one = json.loads(proc.stdout.strip().splitlines()[-1])
            got.setdefault(key, one.pop("parity_scores"))
            entry["threads"][str(threads)] = one
        report["results"][key] = entry
    report["parity"] = parity(ref["scores"], got) if ref else {"error": "no reference file"}
    print(json.dumps(report, indent=1))
    return 0


def _int_list(text: str) -> list[int]:
    return [int(x) for x in text.split(",")]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("download", "reference", "run", "_one"):
        p = sub.add_parser(name)
        p.add_argument("--keys" if name != "_one" else "--key")
        p.add_argument("--cache-dir", default=None)
        if name in ("run", "_one"):
            p.add_argument("--sizes", type=_int_list, default=SIZES)
            p.add_argument("--repeats", type=int, default=REPEATS)
            p.add_argument("--max-ms", type=float, default=MAX_MS)
            p.add_argument("--batch-size", type=int, default=None)
        if name == "run":
            p.add_argument("--threads", type=_int_list, default=THREADS)
        if name == "_one":
            p.add_argument("--threads", type=int, required=True)
    args = ap.parse_args()
    if getattr(args, "batch_size", 0) is None:
        from core.reranker import BATCH

        args.batch_size = BATCH
    return {"download": cmd_download, "reference": cmd_reference, "run": cmd_run, "_one": cmd_one}[
        args.cmd
    ](args)


if __name__ == "__main__":
    raise SystemExit(main())
