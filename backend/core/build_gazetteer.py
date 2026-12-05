"""
backend/core/build_gazetteer.py

Builds the canonical entity gazetteer the resolver uses, from the entities[]
fields already present in chunks.jsonl. Run once (and re-run whenever the corpus
changes). The output is a small JSON the resolver loads at startup.

Why frequencies: when a fuzzy match is ambiguous between near-duplicate names
("Malenia" vs "Malenia, Blade of Miquella"), the resolver can prefer the variant
that actually appears most often as a filterable entity in the corpus — i.e. the
one most likely to return results from Qdrant.

Output (default):
    backend/core/data/gazetteer.json
        { "entities": { "<canonical name>": <count>, ... }, "count": N }

Usage (from the repo root, with a build's chunks):
    uv run python backend/core/build_gazetteer.py --chunks <build dir>/chunks.jsonl
    (<build dir> = data_pipeline/data/builds/<id>)
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from rich.console import Console

console = Console()

OUT_FILE = Path(__file__).resolve().parent / "data" / "gazetteer.json"


def build(chunks_file: Path, out_file: Path) -> Counter[str]:
    """Count every chunk's entities[] into out_file; FileNotFoundError if chunks_file is missing."""
    if not chunks_file.exists():
        raise FileNotFoundError(f"no chunks file at {chunks_file}")

    counter: Counter[str] = Counter()
    n_chunks = 0
    with chunks_file.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            n_chunks += 1
            for ent in json.loads(line).get("entities", []):
                ent = ent.strip()
                if ent:
                    counter[ent] += 1

    out_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "entities": dict(counter),  # name → frequency across all chunks
        "count": len(counter),
    }
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    console.print(f"[green]Built gazetteer[/green] from {n_chunks} chunks")
    console.print(f"  unique entities: {len(counter)}")
    console.print(f"  most common: {counter.most_common(8)}")
    console.print(f"  → {out_file}")
    return counter


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build core/data/gazetteer.json from chunks.jsonl.")
    ap.add_argument("--chunks", type=Path, required=True, help="a build's chunks.jsonl")
    ap.add_argument("--out", type=Path, default=OUT_FILE, help=f"default: {OUT_FILE.name}")
    args = ap.parse_args(argv)
    try:
        build(args.chunks, args.out)
    except FileNotFoundError as e:
        raise SystemExit(str(e)) from None


if __name__ == "__main__":
    main()
