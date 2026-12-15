"""Page chunks: section-whole chunks with the heading path (data_pipeline/corpus/chunk.py)."""

from __future__ import annotations

import hashlib

from corpus.chunk import build_prefix, chunk_page, make_chunk_id, section_label
from corpus.model import Block, PageRecord, Section, Table

URL = "https://eldenring.wiki.fextralife.com/Moonveil"


def words(text: str) -> int:
    return len(text.split())


def no_tags(raw_text: str, page_url: str, section: str) -> list[str]:
    return []


def page(sections=None, **kw) -> PageRecord:
    fields = dict(
        url=URL,
        title="Moonveil",
        aliases=[],
        category="item",
        doc_type="page",
        breadcrumb=["Equipment & Magic", "Weapons", "Katanas"],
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


def chunks_of(p: PageRecord, tag=no_tags, facets=None, budget: int = 480):
    return chunk_page(p, tag, facets or {"dlc": False, "subject": p.title}, words, budget=budget)


def test_section_label_joins_the_path_and_names_the_intro():
    assert section_label([]) == "Overview"
    assert section_label(["Ranni Questline", "First Meeting"]) == "Ranni Questline › First Meeting"


def test_every_page_gets_an_overview_even_without_intro_or_infobox():
    p = page([Section([], []), Section(["Notes"], [para("A katana note.")])])
    overview = [c for c in chunks_of(p) if c.section_heading == "Overview"]
    assert [c.raw_text for c in overview] == ["Moonveil\nEquipment & Magic / Weapons / Katanas"]


def test_overview_holds_intro_and_infobox_facts():
    p = page([Section([], [para("A katana.")])], infobox={"Type": "Katana", "FP": "12"})
    [overview] = chunks_of(p)
    assert overview.raw_text == "A katana.\nType: Katana\nFP: 12"
    assert (
        overview.text
        == "[Equipment & Magic / Weapons / Katanas / Moonveil]\nA katana.\nType: Katana\nFP: 12"
    )


def test_short_headed_section_stays_its_own_chunk():
    where = "Dropped by the Bloodhound Knight Darriwil, in the Forlorn Hound Evergaol in Limgrave."
    p = page(
        [
            Section([], [para("A curved greatsword.")]),
            Section(["Where to Find Bloodhound's Fang"], [para(where)]),
            Section(["Notes & Tips"], [para("Strong early.")]),
        ],
        title="Bloodhound's Fang",
    )
    found = [c for c in chunks_of(p) if c.section_heading == "Where to Find Bloodhound's Fang"]
    assert [c.raw_text for c in found] == [where]


def test_section_heading_is_the_path_joined_with_chevrons():
    p = page(
        [
            Section([], []),
            Section(
                ["Ranni Questline", "Ranni's Quest - First Meeting"],
                [para("Meet her at the church.")],
            ),
        ],
        title="Ranni the Witch",
        breadcrumb=["NPCs"],
    )
    [step] = [c for c in chunks_of(p) if c.section_heading != "Overview"]
    assert step.section_heading == "Ranni Questline › Ranni's Quest - First Meeting"
    assert step.text.startswith(
        "[NPCs / Ranni the Witch · Ranni Questline › Ranni's Quest - First Meeting]\n"
    )
    assert build_prefix(["NPCs"], "Ranni the Witch", "Overview") == "[NPCs / Ranni the Witch]"


def test_stats_dialogue_and_item_desc_chunk_types():
    p = page(
        [Section([], [para("A katana.")])],
        stats={"weight": 6.5, "scaling": {"str": "E"}},
        dialogue=["Heed my words."],
        item_descriptions=["A katana forged with a blade of glintstone."],
    )
    chunks = chunks_of(p)
    assert [(c.section_heading, c.chunk_type) for c in chunks] == [
        ("Stats", "body"),
        ("Overview", "body"),
        ("Dialogue", "dialogue"),
        ("Item Description", "item_desc"),
    ]
    assert chunks[0].raw_text == "Scaling — Str E. Weight 6.5"
    assert chunks[0].stats == p.stats
    assert all(c.stats == {} for c in chunks[1:])


def test_chunk_ids_depend_on_url_heading_and_text_not_position():
    notes = Section(["Notes"], [para("A katana note.")])
    before = {c.raw_text: c.chunk_id for c in chunks_of(page([Section([], []), notes]))}
    grown = page([Section([], []), Section(["Location"], [para("In Caelid.")]), notes])
    after = {c.raw_text: c.chunk_id for c in chunks_of(grown)}
    assert after["A katana note."] == before["A katana note."]
    expected = hashlib.sha1(f"{URL}\x00Notes\x00A katana note.".encode()).hexdigest()[:16]
    assert make_chunk_id(URL, "Notes", "A katana note.") == expected == after["A katana note."]


def test_in_page_repeat_dropped():
    p = page(
        [
            Section([], [para("Intro.")]),
            Section(["A"], [para("Same text.")]),
            Section(["B"], [para("Same text.")]),
        ]
    )
    assert [c.section_heading for c in chunks_of(p)] == ["Overview", "A"]


def test_template_placeholder_lines_are_dropped():
    # The wiki's page templates leave lines like these on hundreds of pages (937 in the first
    # real build, 89 sections made only of them). A real line with an inline map placeholder stays.
    notes = Block(
        "list",
        items=[
            (0, "Sell Value: 10"),
            (0, "Other notes and player tips go here."),
            (0, "[Notes go here]"),
        ],
    )
    where = "Dropped by Vyke upon defeat. [Elden Ring Map here]"
    p = page(
        [
            Section([], [para("A katana.")]),
            Section(["Where to Find"], [para(where)]),
            Section(["Notes & Tips"], [notes]),
            Section(["Map"], [para("[overall map goes here]")]),
            Section(
                ["Gallery"], [para("[screenshots and artwork go here]"), para("(Images go here)")]
            ),
            Section(
                ["Defense"],
                [para("Your Fire Damage Negation can be increased by Information goes here")],
            ),
        ],
        dialogue=["Heed my words.", "Small talk goes here."],
        item_descriptions=["Visit dialogue goes here."],
    )
    texts = {c.section_heading: c.raw_text for c in chunks_of(p)}
    assert texts == {
        "Overview": "A katana.",
        "Where to Find": where,
        "Notes & Tips": "- Sell Value: 10",
        "Dialogue": "Heed my words.",
    }


def test_repeated_block_in_a_section_is_dropped():
    drops = Block("list", items=[(0, "Moonveil"), (0, "Rune")])
    p = page([Section([], []), Section(["Drops"], [drops, para("Then more."), drops])])
    [section] = [c for c in chunks_of(p) if c.section_heading == "Drops"]
    assert section.raw_text == "- Moonveil\n- Rune\nThen more."


def test_tagger_sees_raw_text_not_prefix():
    calls = []

    def tag(raw_text: str, page_url: str, section: str) -> list[str]:
        calls.append((raw_text, page_url))
        return ["Moonveil", "Caelid"]

    chunks = chunks_of(page([Section([], [para("In Caelid.")])]), tag=tag)
    assert calls == [(c.raw_text, URL) for c in chunks]
    assert all(c.entities == ["Moonveil", "Caelid"] for c in chunks)


def test_tag_gets_the_section_label():
    seen = []

    def tag(raw_text: str, page_url: str, section: str) -> list[str]:
        seen.append(section)
        return []

    p = page([Section([], [para("Intro.")]), Section(["Lore", "Goldmask"], [para("He reads.")])])
    chunks = chunks_of(p, tag=tag)
    assert seen == [c.section_heading for c in chunks]
    assert seen == ["Overview", "Lore › Goldmask"]


def test_long_table_splits_into_pieces_under_the_same_heading():
    rows = [[f"Std+{i}", " ".join(f"v{i}x{j}" for j in range(10))] for i in range(10)]
    table = Block("table", table=Table("Max Upgrades", ["Name", "Phy"], rows))
    p = page([Section([], []), Section(["Upgrades"], [table])])
    pieces = [c for c in chunks_of(p, budget=60) if c.section_heading == "Upgrades"]
    assert len(pieces) > 1
    assert all(words(c.text) <= 60 for c in pieces)
    assert all(c.raw_text.startswith("Max Upgrades\n") for c in pieces)


def test_facets_and_page_fields_on_every_chunk():
    facets = {"dlc": True, "subject": "Moonveil", "weapon_type": "Katanas"}
    p = page(
        [Section([], [para("A katana.")]), Section(["Notes"], [para("Note.")])],
        image_url="https://x/m.png",
    )
    for c in chunks_of(p, facets=facets):
        assert (c.url, c.title, c.category, c.doc_type, c.source_type) == (
            URL,
            "Moonveil",
            "item",
            "page",
            "wiki",
        )
        assert c.facets == facets and c.image_url == "https://x/m.png"
        assert c.breadcrumb == ["Equipment & Magic", "Weapons", "Katanas"]
