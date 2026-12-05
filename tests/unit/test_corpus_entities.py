"""Entity tags: every name of each page a chunk mentions (corpus/entities.py)."""

from __future__ import annotations

from corpus.entities import MAX_ENTITY_PAGES, EntityTagger, page_names, slug_to_name
from corpus.model import PageRecord, Section

WIKI = "https://eldenring.wiki.fextralife.com"


def url(title: str) -> str:
    return f"{WIKI}/{title.replace(' ', '+')}"


def page(title: str, *aliases: str, breadcrumb: tuple[str, ...] = ()) -> PageRecord:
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
        sections=[Section([], [])],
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
