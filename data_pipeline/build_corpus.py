"""Corpus build CLI: the cached wiki HTML -> builds/<id>/ (see data_pipeline/corpus/).

    uv run python data_pipeline/build_corpus.py all --build m4_1   # inventory, parse, chunk, report
    uv run python data_pipeline/build_corpus.py report --build m4_1  # one stage
    uv run python data_pipeline/build_corpus.py embed --build m4_1   # GPU; not part of `all`
    uv run python data_pipeline/build_corpus.py load --build m4_1    # -> collection elden_ring_m4_1
    uv run python data_pipeline/build_corpus.py alias --to elden_ring_m4_1  # serve it
    uv run python data_pipeline/build_corpus.py snapshot --collection elden_ring_m4_1

Reads only the local cache (data_pipeline/data/cache/); never fetches. `report` exits 1 when an
invariant fails; `embed` exits 1 when its vector checks fail (meta.json `ok` false); `load` and
`alias` exit 1 when they refuse (existing collection, mismatched build, unknown collection).
Qdrant comes from QDRANT_HOST / QDRANT_PORT (default localhost:6333).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (HERE, REPO / "backend"):  # corpus package; core.retriever for INTENT_PROFILES
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from corpus import build, paths, report  # noqa: E402

ROUTING_DECISIONS = REPO / "backend" / "eval" / "routing" / "20261203-1603" / "decisions.jsonl"


def run_report(build_id: str) -> bool:
    from core.retriever import INTENT_PROFILES
    from corpus.tokens import count_tokens, count_with_special

    out = paths.build_dir(build_id)
    chunks = build.read_jsonl(out / "chunks.jsonl")
    pages = build.read_jsonl(out / "pages.jsonl")
    inventory = build.read_jsonl(out / "inventory.jsonl")
    boiler = build.read_json(out / "boilerplate.json")
    inventory_report = build.read_json(out / "inventory_report.json")
    old = build.read_jsonl(paths.OLD_CHUNKS_FILE) if paths.OLD_CHUNKS_FILE.exists() else None
    failures = report.invariants(
        chunks,
        pages,
        count_tokens,
        count_with_special,
        inventory_urls=[e["url"] for e in inventory],
        denied_urls=inventory_report.get("denied_urls", []),
        boilerplate=boiler,
        old_chunks=old,
        decisions_path=ROUTING_DECISIONS if old is not None else None,
    )
    summary = report.summarise(
        chunks,
        pages,
        count_tokens,
        old_chunks=old,
        profiles=INTENT_PROFILES,
        boilerplate=boiler,
        inventory_report=inventory_report,
        parse_report=build.read_json(out / "parse_report.json"),
        failures=failures,
    )
    build.write_json(out / "report.json", summary)
    (out / "report.md").write_text(report.render(summary), encoding="utf-8", newline="\n")
    for f in failures:
        print(f"INVARIANT FAILED {f}")
    print(f"report: {out / 'report.md'} ({'ok' if not failures else 'FAILED'})")
    return not failures


def run_embed(build_id: str, batch: int) -> bool:
    from corpus import embed

    out = paths.build_dir(build_id)
    encoder: embed.Encoder | None = None  # loaded on first use: a fully cached build needs no GPU
    done, t0 = 0, time.time()

    def encode(texts: list[str]):
        nonlocal encoder, done
        if encoder is None:
            device = embed.select_device()
            print(f"loading {embed.EMBED_MODEL}@{embed.EMBED_REVISION[:7]} on {device}")
            encoder = embed.sentence_transformer_encoder(batch, device)
        vectors = encoder(texts)
        done += len(texts)
        if (done // batch) % 100 == 0:
            print(f"  encoded {done} texts ({time.time() - t0:.0f}s)", flush=True)
        return vectors

    cache = embed.EmbedCache(paths.EMBED_CACHE_FILE)
    try:
        meta = embed.embed_build(out, encode, cache, batch)
    finally:
        cache.close()
    print(
        f"embed: {meta['count']} vectors, {meta['encoded']} encoded, the rest from the cache; "
        f"ok={meta['ok']}"
    )
    if not meta["ok"]:
        print(f"VECTOR CHECKS FAILED {meta['checks']}")
    return meta["ok"]


def run_qdrant(args) -> int:
    """load / alias / snapshot against the local Qdrant."""
    from dotenv import load_dotenv

    from corpus import load

    load_dotenv(REPO / ".env")  # QDRANT_HOST / PORT / API_KEY, as upload.py read them
    client, base_url = load.connect(timeout=600 if args.stage == "snapshot" else 120)
    try:
        if args.stage == "load":
            collection = load.collection_name(args.build)
            n = load.load_build(client, paths.build_dir(args.build), collection)
            print(f"load: {n} points in {collection}, green")
            print(f"{load.ALIAS} still -> {load.alias_target(client)}; serve the new one with:")
            print(f"  build_corpus.py alias --to {collection}")
        elif args.stage == "alias":
            previous = load.switch_alias(client, args.to)
            print(f"alias: {load.ALIAS} -> {args.to} (was {previous})")
            if previous:
                print(f"roll back with: build_corpus.py alias --to {previous}")
        else:
            out = Path(args.out) if args.out else paths.SNAPSHOTS_DIR
            api_key = load.qdrant_settings()["api_key"]
            print(json.dumps(load.create_snapshot(client, args.collection, out, base_url, api_key)))
    except load.LoadRefused as e:
        print(f"REFUSED: {e}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    build_stages = ["inventory", "parse", "chunk", "report", "all", "embed"]
    ap.add_argument("stage", choices=[*build_stages, "load", "alias", "snapshot"])
    ap.add_argument("--build", help="build id ([a-z0-9_]+); also names the collection")
    ap.add_argument("--batch", type=int, default=32, help="embed batch size (32 fits 4 GB)")
    ap.add_argument("--to", help="alias: the collection elden_ring_live should name")
    ap.add_argument("--collection", help="snapshot: the collection to snapshot")
    ap.add_argument("--out", help="snapshot: output dir (default data_pipeline/data/snapshots)")
    args = ap.parse_args(argv)
    needs = {"alias": "to", "snapshot": "collection"}.get(args.stage, "build")
    if not getattr(args, needs):
        ap.error(f"{args.stage} needs --{needs}")
    if args.build:
        paths.build_dir(args.build)  # validates the id before any work
    if args.stage == "embed":
        return 0 if run_embed(args.build, args.batch) else 1
    if args.stage in ("load", "alias", "snapshot"):
        return run_qdrant(args)

    stages = ["inventory", "parse", "chunk", "report"] if args.stage == "all" else [args.stage]
    for stage in stages:
        t = time.time()
        if stage == "report":
            ok = run_report(args.build)
            print(f"report: {time.time() - t:.0f}s")
            if not ok:
                return 1
            continue
        result = getattr(build, f"run_{stage}")(args.build)
        shown = {k: (len(v) if isinstance(v, list) else v) for k, v in result.items()}
        print(f"{stage}: {shown} ({time.time() - t:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
