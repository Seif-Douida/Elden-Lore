"""Facets and the DLC flag (corpus/facets.py)."""

from __future__ import annotations

from corpus.facets import (
    DLC_HUB_URLS,
    DLC_REGION_CRUMBS,
    compute_facets,
    dlc_flags,
    dlc_hub_members,
    set_weights,
    with_set_weights,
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


ARMOR = ["Equipment & Magic", "Armor"]


def _piece(title: str, slot: str, weight: float) -> PageRecord:
    return page(title, breadcrumb=ARMOR + [slot], stats={"weight": weight})


def _set(title: str, pieces: list[tuple[str, float]], weight: float) -> PageRecord:
    stats = {"weight": weight, "pieces": [{"name": n, "weight": w} for n, w in pieces]}
    return page(title, breadcrumb=ARMOR, stats=stats)


def test_set_weight_sums_one_piece_per_slot():
    """The wiki lists variants on the set page (Guardian Garb (Full Bloom)); the first
    piece of each slot counts. A piece the corpus lacks counts as its own slot."""
    pages = [
        _piece("Guardian Mask", "Helms", 3.8),
        _piece("Guardian Garb", "Chest Armor", 7.7),
        _piece("Guardian Garb (Full Bloom)", "Chest Armor", 8.8),
        _piece("Guardian Bracers", "Gauntlets", 2.9),
        _set(
            "Guardian Set",
            [
                ("Guardian Mask", 3.8),
                ("Guardian Garb", 7.7),
                ("Guardian Bracers", 2.9),
                ("Guardian Greaves", 5.5),  # no page in the corpus
                ("Guardian Garb (Full Bloom)", 8.8),
            ],
            weight=3.8,  # the old rule: the helm's weight
        ),
    ]
    assert set_weights(pages) == {url("Guardian Set"): 19.9}


def test_set_weight_ignores_pages_without_pieces_and_non_sets():
    pages = [
        _piece("Bull-Goat Helm", "Helms", 11.3),
        page(
            "Moonveil",
            breadcrumb=["Equipment & Magic", "Weapons", "Katanas"],
            stats={"weight": 6.5},
        ),
        page("Old Set", breadcrumb=ARMOR, stats={"weight": 4.0}),
        page(
            "Weapon Set",
            breadcrumb=["Equipment & Magic", "Weapons"],
            stats={"pieces": [{"name": "A", "weight": 1.0}, {"name": "B", "weight": 2.0}]},
        ),
    ]
    assert set_weights(pages) == {}


def test_with_set_weights_replaces_the_sets_weight_only():
    pages = [
        _piece("Bull-Goat Helm", "Helms", 11.3),
        _piece("Bull-Goat Armor", "Chest Armor", 26.5),
        _set("Bull-Goat Set", [("Bull-Goat Helm", 11.3), ("Bull-Goat Armor", 26.5)], weight=11.3),
    ]
    out = {p.title: p.stats["weight"] for p in with_set_weights(pages)}
    assert out == {"Bull-Goat Helm": 11.3, "Bull-Goat Armor": 26.5, "Bull-Goat Set": 37.8}
    assert pages[2].stats["weight"] == 11.3  # the input is not mutated


def test_a_set_of_four_or_fewer_pieces_counts_every_piece():
    """The wiki files Omenkiller Robe under Helms; with at most one piece per slot there
    is nothing to drop, so the slots are only read when the page lists more than four."""
    pages = [
        _piece("Omensmirk Mask", "Helms", 3.0),
        _piece("Omenkiller Robe", "Helms", 7.1),  # a chest piece, mis-filed by the wiki
        _piece("Omenkiller Long Gloves", "Gauntlets", 2.4),
        _piece("Omenkiller Boots", "Leg Armor", 4.4),
        _set(
            "Omenkiller Set",
            [
                ("Omensmirk Mask", 3.0),
                ("Omenkiller Robe", 7.1),
                ("Omenkiller Long Gloves", 2.4),
                ("Omenkiller Boots", 4.4),
            ],
            weight=3.0,
        ),
    ]
    assert set_weights(pages) == {url("Omenkiller Set"): 16.9}
