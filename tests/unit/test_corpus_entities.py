"""Entity tags: every name of each page a chunk mentions (corpus/entities.py)."""

from __future__ import annotations

from corpus.entities import (
    MAX_ENTITY_PAGES,
    STRUCTURAL_HEADING_PAGES,
    EntityTagger,
    case_insensitive_names,
    heading_page_counts,
    page_names,
    slug_to_name,
)
from corpus.model import PageRecord, Section

WIKI = "https://eldenring.wiki.fextralife.com"


def url(title: str) -> str:
    return f"{WIKI}/{title.replace(' ', '+')}"


def page(
    title: str, *aliases: str, breadcrumb: tuple[str, ...] = (), sections: tuple[Section, ...] = ()
) -> PageRecord:
    return PageRecord(
        url=url(title),
        title=title,
        aliases=[url(a) for a in aliases],
        category="boss",
        doc_type="page",
        breadcrumb=list(breadcrumb),
        image_url=None,
        infobox={},
        stats={},
        dialogue=[],
        item_descriptions=[],
        sections=[Section([], []), *sections],
    )


def tagger(*pages: PageRecord) -> EntityTagger:
    return EntityTagger(page_names(list(pages)), {p.url: p.breadcrumb for p in pages})


MALENIA = page("Malenia Blade of Miquella", "Malenia", "Malenia, Blade of Miquella")
ELPHAEL = page("Elphael")


def test_slug_to_name():
    assert slug_to_name(f"{WIKI}/Starscourge+Radahn") == "Starscourge Radahn"


def test_page_names_are_the_title_then_alias_names():
    assert page_names([MALENIA])[MALENIA.url] == [
        "Malenia Blade of Miquella",
        "Malenia",
        "Malenia, Blade of Miquella",
    ]


def test_alias_mention_tags_every_name_of_the_page():
    tags = tagger(MALENIA, ELPHAEL).tag("Malenia waits below the Haligtree.", ELPHAEL.url)
    assert tags == ["Elphael", "Malenia Blade of Miquella", "Malenia", "Malenia, Blade of Miquella"]


def test_matching_is_case_sensitive():
    assert tagger(MALENIA, ELPHAEL).tag("malenia waits below.", ELPHAEL.url) == ["Elphael"]


def test_own_page_first_even_when_unmentioned():
    tags = tagger(MALENIA, ELPHAEL).tag("Malenia rests in Elphael.", MALENIA.url)
    assert tags[:3] == ["Malenia Blade of Miquella", "Malenia", "Malenia, Blade of Miquella"]
    assert tags[3:] == ["Elphael"]


def test_cap_is_30_pages_in_order_of_first_mention():
    assert MAX_ENTITY_PAGES == 30
    items = [page(f"Item {i:02d}", f"Thing {i:02d}") for i in range(31)]
    text = " and ".join(f"Item {i:02d}" for i in range(31))
    tags = tagger(*items).tag(text, items[0].url)
    expected = [n for i in range(30) for n in (f"Item {i:02d}", f"Thing {i:02d}")]
    assert tags == expected


def test_stoplisted_and_lowercase_names_never_tag():
    pages = [page("Weapons"), page("Fire"), page("Map"), page("Moonveil", "moonveil"), ELPHAEL]
    assert page_names(pages)[url("Moonveil")] == ["Moonveil"]
    tags = tagger(*pages).tag("Weapons Fire Map moonveil", ELPHAEL.url)
    assert tags == ["Elphael"]


def test_curly_apostrophe_mention_matches():
    rise = page("Ranni's Rise")
    assert tagger(rise, ELPHAEL).tag("Climb Ranni’s Rise.", ELPHAEL.url) == [
        "Elphael",
        "Ranni's Rise",
    ]


def test_breadcrumb_names_are_dropped():
    moonveil = page("Moonveil", breadcrumb=("Weapons", "Katanas"))
    katanas = page("Katanas")
    assert tagger(moonveil, katanas).tag("One of the Katanas.", moonveil.url) == ["Moonveil"]


def test_name_claimed_by_two_pages_goes_to_its_title_page():
    rennala = page("Rennala")
    queen = page("Rennala Queen of the Full Moon", "Rennala")
    names = page_names([rennala, queen])
    assert names[queen.url] == ["Rennala Queen of the Full Moon"]
    assert names[rennala.url] == ["Rennala"]


def test_subject_is_kept_even_when_its_title_is_stoplisted():
    # As the old chunker: a page's own title tags its chunks unless it is a global stop name.
    fire, weapons = page("Fire"), page("Weapons")
    pages = [fire, weapons, ELPHAEL]
    t = EntityTagger(
        page_names(pages), {p.url: p.breadcrumb for p in pages}, {p.url: p.title for p in pages}
    )
    assert t.tag("Burns. Elphael.", fire.url) == ["Fire", "Elphael"]
    assert t.tag("Swords.", weapons.url) == []


# ── F1: a section whose own last heading names a page (M7a Task 7) ─────────────────────

HUB = page("NPC Hub", sections=(Section(["Other NPCs", "Goldmask"], []),))
GOLDMASK = page("Goldmask")


def heading_tagger(*pages: PageRecord, counts: dict[str, int] | None = None) -> EntityTagger:
    ps = list(pages)
    return EntityTagger(
        page_names(ps),
        {p.url: p.breadcrumb for p in ps},
        heading_pages=heading_page_counts(ps) if counts is None else counts,
    )


def test_section_heading_names_a_page():
    t = heading_tagger(HUB, GOLDMASK)
    assert t.tag("He solves the riddle.", HUB.url, "Other NPCs › Goldmask") == [
        "NPC Hub",
        "Goldmask",
    ]


def test_structural_heading_tags_nothing():
    assert STRUCTURAL_HEADING_PAGES == 50
    at = heading_tagger(HUB, GOLDMASK, counts={"Goldmask": 50})
    over = heading_tagger(HUB, GOLDMASK, counts={"Goldmask": 51})
    assert at.tag("Text.", HUB.url, "Other NPCs › Goldmask") == ["NPC Hub", "Goldmask"]
    assert over.tag("Text.", HUB.url, "Other NPCs › Goldmask") == ["NPC Hub"]


def test_synthetic_section_tags_nothing():
    stats, overview = page("Stats"), page("Overview")
    t = heading_tagger(HUB, stats, overview, counts={"Stats": 1, "Overview": 1})
    assert t.tag("Weight 5.1", HUB.url, "Stats") == ["NPC Hub"]
    assert t.tag("A hub.", HUB.url, "Overview") == ["NPC Hub"]


def test_heading_page_survives_the_cap():
    items = [page(f"Item {i:02d}") for i in range(32)]
    text = " and ".join(f"Item {i:02d}" for i in range(31))
    t = heading_tagger(*items, counts={"Item 31": 1})
    tags = t.tag(text, items[0].url, "Gallery › Item 31")
    assert tags == ["Item 00", "Item 31", *(f"Item {i:02d}" for i in range(1, 29))]


def test_heading_page_counts():
    a = page("A", sections=(Section(["Lore", "Goldmask"], []), Section(["Goldmask"], [])))
    b = page("B", sections=(Section(["Bosses", "Goldmask"], []), Section(["Ranni’s  Rise"], [])))
    assert heading_page_counts([a, b]) == {"Goldmask": 2, "Ranni's Rise": 1}


def test_defaults_keep_todays_tags():
    t = tagger(HUB, GOLDMASK)
    assert t.tag("He solves the riddle.", HUB.url, "Other NPCs › Goldmask") == ["NPC Hub"]
    assert t.tag("he met goldmask.", HUB.url) == ["NPC Hub"]


# ── F2: case-insensitive names of things, multi-word only (M7a Task 7) ──────────────────

FLAME = page("The Frenzied Flame", breadcrumb=("World Information", "Lore"))
CRUCIBLE = page("Crucible", breadcrumb=("World Information", "Lore"))


def case_tagger(*pages: PageRecord) -> EntityTagger:
    ps = list(pages)
    names = page_names(ps)
    return EntityTagger(
        names, {p.url: p.breadcrumb for p in ps}, case_names=case_insensitive_names(ps, names)
    )


def test_lowercase_multiword_thing_is_tagged():
    t = case_tagger(FLAME, ELPHAEL)
    assert t.tag("Embrace the frenzied flame.", ELPHAEL.url) == ["Elphael", "The Frenzied Flame"]
    assert t.tag("The Frenzied Flame burns.", ELPHAEL.url) == ["Elphael", "The Frenzied Flame"]


def test_lowercase_single_word_is_not_tagged():
    ps = [CRUCIBLE, ELPHAEL]
    assert case_insensitive_names(ps, page_names(ps)) == set()
    assert case_tagger(*ps).tag("Aspects of the crucible.", ELPHAEL.url) == ["Elphael"]


def test_lowercase_mechanics_hub_and_stop_pages_are_not_tagged():
    rot = page("Scarlet Rot", breadcrumb=("Character Information", "Stats", "Status Effects"))
    magic = page("Magic Damage", breadcrumb=("Equipment & Magic", "Weapons", "Damage Types"))
    hub = page("Glintstone Sorceries", breadcrumb=("Equipment & Magic", "Magic"))
    comet = page("Comet Azur", breadcrumb=("Equipment & Magic", "Magic", "Glintstone Sorceries"))
    grace = page("Sites of Grace", "Site of Grace", breadcrumb=("World Information", "Locations"))
    ps = [rot, magic, hub, comet, grace, ELPHAEL]
    assert case_insensitive_names(ps, page_names(ps)) == {"Comet Azur"}
    t = case_tagger(*ps)
    text = "scarlet rot, magic damage, glintstone sorceries, a site of grace and comet azur."
    assert t.tag(text, ELPHAEL.url) == ["Elphael", "Comet Azur"]
