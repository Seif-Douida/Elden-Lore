"""Boilerplate: a block on 20+ pages is kept once, on its home page (corpus/copies.py)."""

from __future__ import annotations

from corpus.chunk import chunk_page
from corpus.copies import BOILERPLATE_MIN_PAGES, block_key, find_boilerplate, remove_boilerplate
from corpus.model import Block, PageRecord, Section

WIKI = "https://eldenring.wiki.fextralife.com"
PVP = "Patch 1.10 adjusted PVP Poise Damage of all Weapons."


def page(title: str, *blocks: Block, intro: tuple[Block, ...] = ()) -> PageRecord:
    return PageRecord(
        url=f"{WIKI}/{title.replace(' ', '+')}",
        title=title,
        aliases=[],
        category="item",
        doc_type="page",
        breadcrumb=["Weapons"],
        image_url=None,
        infobox={},
        stats={},
        dialogue=[],
        item_descriptions=[],
        sections=[Section([], list(intro)), Section(["Notes"], list(blocks))],
    )


def para(text: str) -> Block:
    return Block("paragraph", text=text)


def weapons(n: int, text: str = PVP) -> list[PageRecord]:
    return [page(f"Sword {i:02d}", para(text), para(f"Own note {i}.")) for i in range(n)]


def body_texts(p: PageRecord) -> list[str]:
    return [b.text for s in p.sections for b in s.blocks]


def test_block_key_collapses_whitespace():
    assert block_key(para("A  b\n c")) == block_key(para("A b c")) == "A b c"


def test_block_on_20_pages_kept_only_on_its_home():
    assert BOILERPLATE_MIN_PAGES == 20
    pages = weapons(20)
    boiler = find_boilerplate(pages)
    assert boiler == {PVP: (pages[0].url, 20)}
    kept = remove_boilerplate(pages, boiler)
    assert [PVP in body_texts(p) for p in kept] == [True] + [False] * 19
    assert all(f"Own note {i}." in body_texts(p) for i, p in enumerate(kept))
    assert PVP in body_texts(pages[5])  # inputs untouched


def test_block_on_19_pages_stays_everywhere():
    pages = weapons(19)
    assert find_boilerplate(pages) == {}
    assert remove_boilerplate(pages, {}) == pages


def test_home_is_the_page_named_earliest_in_the_text():
    text = "Sword 07 and Sword 03 share this paragraph with many weapons."
    pages = weapons(25, text)
    assert find_boilerplate(pages)[text] == (pages[7].url, 25)


def test_home_falls_back_to_first_url():
    pages = list(reversed(weapons(21)))
    assert find_boilerplate(pages)[PVP] == (f"{WIKI}/Sword+00", 21)


def test_a_page_never_loses_all_its_chunks():
    pages = [
        page(f"Sword {i:02d}", para(PVP), intro=(para("Shared intro text."),)) for i in range(20)
    ]
    kept = remove_boilerplate(pages, find_boilerplate(pages))
    stripped = kept[5]
    assert body_texts(stripped) == []
    chunks = chunk_page(stripped, lambda r, u, s: [], {}, lambda t: len(t.split()))
    assert [(c.section_heading, c.raw_text) for c in chunks] == [("Overview", "Sword 05\nWeapons")]
