"""Build stages, each reading the previous stage's files under builds/<id>/:

  inventory -> inventory.jsonl, inventory_report.json
  parse     -> pages.jsonl (sorted by URL), parse_report.json
  chunk     -> chunks.jsonl (pages in URL order), boilerplate.json

No timestamps in any of them: the same cache gives byte-identical files.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

from corpus import paths
from corpus.blocks import render_block
from corpus.chunk import chunk_page
from corpus.copies import block_key, find_boilerplate, remove_boilerplate
from corpus.entities import (
    EntityTagger,
    case_insensitive_names,
    heading_page_counts,
    page_names,
)
from corpus.facets import compute_facets, dlc_flags, dlc_hub_members, with_set_weights
from corpus.inventory import PageEntry, build_inventory
from corpus.model import PageRecord
from corpus.pack import render
from corpus.parse import parse_page


def write_jsonl(path: Path, rows: Iterable[dict]) -> int:
    n = 0
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )


def _out(build_id: str) -> Path:
    out = paths.build_dir(build_id)
    out.mkdir(parents=True, exist_ok=True)
    return out


def run_inventory(build_id: str) -> dict:
    out = _out(build_id)
    entries, report = build_inventory(paths.CACHE_DIR, paths.DISCOVERED_FILE)
    write_jsonl(out / "inventory.jsonl", (asdict(e) for e in entries))
    write_json(out / "inventory_report.json", report)
    return report


def _parse_one(job: tuple[str, dict]) -> tuple[str, dict | None, str]:
    """(url, page dict or None, error). Top-level so worker processes can import it."""
    cache_dir, row = job
    entry = PageEntry(**row)
    html = (Path(cache_dir) / entry.file).read_text(encoding="utf-8", errors="replace")
    try:
        return entry.url, parse_page(html, entry).to_dict(), ""
    except Exception as exc:  # noqa: BLE001 - recorded, and the build then fails coverage
        return entry.url, None, f"{entry.url}: {type(exc).__name__}: {exc}"


def run_parse(build_id: str, workers: int | None = None) -> dict:
    """Parse every inventoried page (in worker processes; ~0.5 s a page in one). A page that
    raises is listed in parse_report.json and has no record, so the coverage invariant fails."""
    out = _out(build_id)
    jobs = [(str(paths.CACHE_DIR), row) for row in read_jsonl(out / "inventory.jsonl")]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    if workers == 1:
        results = [_parse_one(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(_parse_one, jobs, chunksize=8))
    results.sort(key=lambda r: r[0])
    write_jsonl(out / "pages.jsonl", (page for _, page, _ in results if page is not None))
    failed = [err for _, page, err in results if page is None]
    report = {"pages": len(results) - len(failed), "failed": failed}
    write_json(out / "parse_report.json", report)
    return report


def _block_lines(pages: list[PageRecord], keys: set[str]) -> dict[str, list[str]]:
    """The rendered lines of the first block found for each key (for the boilerplate invariant)."""
    found: dict[str, list[str]] = {}
    for page in pages:
        for section in page.sections:
            for block in section.blocks:
                key = block_key(block)
                if key in keys and key not in found:
                    found[key] = render(render_block(block, 0)).split("\n")
    return found


def run_chunk(build_id: str, count_tokens: Callable[[str], int] | None = None) -> dict:
    if count_tokens is None:
        from corpus.tokens import count_tokens
    out = _out(build_id)
    pages = sorted(
        (PageRecord.from_dict(row) for row in read_jsonl(out / "pages.jsonl")), key=lambda p: p.url
    )
    pages = with_set_weights(pages)  # an armor set weighs its pieces, not its helm
    boiler = find_boilerplate(pages)
    lines = _block_lines(pages, set(boiler))
    write_json(
        out / "boilerplate.json",
        [{"key": k, "home": h, "pages": n, "lines": lines[k]} for k, (h, n) in boiler.items()],
    )
    names = page_names(pages)
    tagger = EntityTagger(
        names,
        {p.url: p.breadcrumb for p in pages},
        {p.url: p.title for p in pages},
        heading_pages=heading_page_counts(pages),
        case_names=case_insensitive_names(pages, names),
    )
    flags = dlc_flags(pages, dlc_hub_members(pages))

    def chunks():
        for page in remove_boilerplate(pages, boiler):
            facets = compute_facets(page, flags[page.url])
            for c in chunk_page(page, tagger.tag, facets, count_tokens):
                yield c.to_dict()

    n = write_jsonl(out / "chunks.jsonl", chunks())
    return {"pages": len(pages), "chunks": n, "boilerplate": len(boiler)}
