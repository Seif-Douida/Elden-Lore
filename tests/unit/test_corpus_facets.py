"""Facets and the DLC flag (corpus/facets.py)."""

from __future__ import annotations

from corpus.facets import (
    DLC_HUB_URLS,
    DLC_REGION_CRUMBS,
    compute_facets,
    dlc_flags,
    dlc_hub_members,
)
from corpus.model import Block, PageRecord, Section, Table

WIKI = "https://eldenring.wiki.fextralife.com"


def url(title: str) -> str:
    return f"{WIKI}/{title.replace(' ', '+')}"


def page(title: str, sections=None, breadcrumb=(), **kw) -> PageRecord:
    fields = dict(
        url=kw.pop("url", url(title)),
        title=title,
        aliases=[],
        category="item",
        doc_type="page",
        breadcrumb=list(breadcrumb),
        image_url=None,
        infobox={},
        stats={},
        dialogue=[],
        item_descriptions=[],
        sections=sections if sections is not None else [Section([], [])],
    )
    fields.update(kw)
    return PageRecord(**fields)


def para(text: str) -> Block:
    return Block("paragraph", text=text)


def link_list(*titles: str) -> Block:
    return Block("list", items=[(0, t) for t in titles], links=[url(t) for t in titles])


def test_compute_facets_matches_todays_keys():
    p = page(
        "Carian Regal Scepter",
        breadcrumb=["Equipment & Magic", "Weapons", "Glinstone Staves"],
        stats={"scaling": {"int": "B"}, "weight": 3.5, "fp_cost": "12", "weak_to": ["Fire"]},
    )
    assert compute_facets(p, dlc=False) == {
        "dlc": False,
        "subject": "Carian Regal Scepter",
        "weapon_type": "Glintstone Staffs",  # wiki typo canonicalised
        "scaling_int": "B",
        "weight": 3.5,
        "weak_to": ["Fire"],
        # fp_cost "12" is a string -> not a facet (only ints are)
    }
    assert compute_facets(page("Moonveil", stats={"fp_cost": 12}), dlc=True) == {
        "dlc": True,
        "subject": "Moonveil",
        "fp_cost": 12,
    }


def test_hub_member_is_dlc_without_keyword():
    hub_url = sorted(DLC_HUB_URLS)[0]
    hub = page(
        "Shadow of the Erdtree",
        url=hub_url,
        sections=[
            Section([], [para("The expansion.")]),
            Section(["Weapons", "Katanas"], [link_list("Star-Lined Sword")]),
        ],
    )
    sword = page("Star-Lined Sword", sections=[Section([], [para("A katana.")])])
    moonveil = page("Moonveil", sections=[Section([], [para("A katana.")])])
    pages = [hub, sword, moonveil]
    members = dlc_hub_members(pages)
    assert url("Star-Lined Sword") in members and url("Moonveil") not in members
    flags = dlc_flags(pages, members)
    assert flags[url("Star-Lined Sword")] is True and flags[url("Moonveil")] is False


def test_hub_link_to_an_alias_marks_the_canonical_page_dlc():
    # the hub links "Metyr, Mother of Fingers"; the page's canonical URL drops the comma
    hub = page(
        "Shadow of the Erdtree",
        url=sorted(DLC_HUB_URLS)[0],
        sections=[Section(["Bosses"], [link_list("Metyr, Mother of Fingers")])],
    )
    metyr = page(
        "Metyr Mother of Fingers",
        aliases=[url("Metyr, Mother of Fingers")],
        sections=[Section([], [para("A boss.")])],
    )
    pages = [hub, metyr]
    assert dlc_flags(pages, dlc_hub_members(pages))[metyr.url] is True


def test_hub_sections_that_link_base_game_pages_do_not_count():
    # The real hub's "How to access ..." tables link Radahn's and Mohg's base-game pages, and its
    # "Expansion > Trailer!" list links the category hubs.
    hub = page(
        "Shadow of the Erdtree",
        url=sorted(DLC_HUB_URLS)[0],
        sections=[
            Section(
                ["How to access Shadow of the Erdtree?", "Mohg, Lord of Blood"],
                [link_list("Mohgwyn Palace")],
            ),
            Section(["Expansion", "Trailer!"], [link_list("Weapons")]),
            Section(["Locations", "Gravesite Plain"], [link_list("Castle Ensis")]),
        ],
    )
    assert dlc_hub_members([hub]) == {url("Castle Ensis")}


def test_dlc_captioned_stat_tables_do_not_count():
    # On the class pages, tables captioned "Shadow of the Erdtree ..." hold the post-DLC values of
    # the whole class, base-game weapons included (the real Thrusting Swords tables list only base
    # weapons). Counting them flagged Estoc, Darkness, ... as DLC (gate sample: 0.85).
    table = Table("Shadow of the Erdtree Thrusting Swords Base Values", ["Name"], [["Estoc"]])
    swords = page(
        "Thrusting Swords",
        sections=[
            Section([], []),
            Section(
                ["Shadow of the Erdtree Thrusting Swords"],
                [Block("table", table=table, links=[url("Estoc")])],
            ),
        ],
    )
    assert dlc_hub_members([swords]) == set()


def test_dlc_region_crumb_is_dlc():
    region = sorted(DLC_REGION_CRUMBS)[0]
    p = page("Some Ruin", breadcrumb=["World Information", "Locations", region])
    assert dlc_flags([p], set())[p.url] is True


def test_late_dlc_mention_on_base_page_is_not_dlc():
    late = page(
        "Moonveil",
        sections=[
            Section([], [para("A base-game katana. " + "x" * 2100 + " Shadow of the Erdtree")])
        ],
    )
    early = page(
        "Star-Lined Sword", sections=[Section([], [para("A katana found in the Realm of Shadow.")])]
    )
    flags = dlc_flags([late, early], set())
    assert flags[late.url] is False and flags[early.url] is True


def test_keyword_rule_reads_the_page_from_the_top_like_today():
    # today's rule read the first 2,000 characters of the flattened body, headings included
    p = page(
        "Ruin",
        sections=[
            Section([], [para("Short intro.")]),
            Section(["Location"], [para("In the Land of Shadow.")]),
        ],
    )
    assert dlc_flags([p], set())[p.url] is True
