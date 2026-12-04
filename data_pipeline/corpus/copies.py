"""Boilerplate: a block whose text is on 20 or more pages is kept once, on its home page.

Text shared by 2-19 pages stays on each page (each copy keeps its own page's filter fields;
the retriever's exact-raw_text dedup keeps one per result list).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from corpus.blocks import render_block
from corpus.model import Block, PageRecord, Section
from corpus.pack import render

BOILERPLATE_MIN_PAGES = 20


def block_key(block: Block) -> str:
    """The block's rendered text, whitespace collapsed."""
    return " ".join(render(render_block(block, 0)).split())


def _home(key: str, pages: list[PageRecord]) -> str:
    """The page whose title occurs earliest in the text (ties: first URL), else the first URL."""
    named = [(key.find(p.title), p.url) for p in pages if p.title and key.find(p.title) >= 0]
    if named:
        return min(named)[1]
    return min(p.url for p in pages)


def find_boilerplate(pages: list[PageRecord]) -> dict[str, tuple[str, int]]:
    """{block key: (home URL, number of pages holding it)} for blocks on >= 20 pages."""
    holders: dict[str, dict[str, PageRecord]] = defaultdict(dict)
    for page in pages:
        for section in page.sections:
            for block in section.blocks:
                key = block_key(block)
                if key:
                    holders[key][page.url] = page
    return {
        key: (_home(key, list(by_url.values())), len(by_url))
        for key, by_url in sorted(holders.items())
        if len(by_url) >= BOILERPLATE_MIN_PAGES
    }


def remove_boilerplate(
    pages: list[PageRecord], boiler: dict[str, tuple[str, int]]
) -> list[PageRecord]:
    """New records without boilerplate blocks, except on each block's home page."""
    out: list[PageRecord] = []
    for page in pages:
        sections = [
            Section(
                list(s.path),
                [
                    b
                    for b in s.blocks
                    if (key := block_key(b)) not in boiler or boiler[key][0] == page.url
                ],
            )
            for s in page.sections
        ]
        out.append(replace(page, sections=sections))
    return out
