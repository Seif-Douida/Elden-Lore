"""Corpus build CLI: the cached wiki HTML -> builds/<id>/ (see data_pipeline/corpus/).

    uv run python data_pipeline/build_corpus.py all --build m4_1   # inventory, parse, chunk, report
    uv run python data_pipeline/build_corpus.py report --build m4_1  # one stage

Reads only the local cache (data_pipeline/data/cache/); never fetches. `report` exits 1 when an
invariant fails.
"""

from __future__ import annotations

import argparse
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("stage", choices=["inventory", "parse", "chunk", "report", "all"])
    ap.add_argument(
        "--build", required=True, help="build id ([a-z0-9_]+); also names the collection"
    )
    args = ap.parse_args(argv)
    paths.build_dir(args.build)  # validates the id before any work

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
