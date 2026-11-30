"""Chunker helpers (data_pipeline/chunker.py).

Token counting is stubbed with a whitespace word count so the tests don't
download the bge tokenizer; the packing logic is what's under test.
"""

from __future__ import annotations

import pytest

import chunker as ch


@pytest.fixture(autouse=True)
def word_tokens(monkeypatch):
    monkeypatch.setattr(ch, "_count_tokens", lambda text: len(text.split()))


def words(n: int, tag: str) -> str:
    return " ".join(f"{tag}{i}" for i in range(n - 1)) + f" {tag}end."


# ── headings, prefix, sections ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("heading", "title", "expected"),
    [
        ("Elden Ring Milady Notes & Tips", "Milady", "Notes & Tips"),
        ("Milady: Location", "Milady", "Location"),
        ("Elden Ring", "Milady", "Overview"),
        ("Fight Strategy", "Margit", "Fight Strategy"),
    ],
)
def test_clean_heading(heading, title, expected):
    assert ch._clean_heading(heading, title) == expected


def test_prefix_encodes_the_full_path_and_meaningful_section():
    assert (
        ch.build_prefix(["World", "Caelid"], "Radahn", "Drops")
        == "[World / Caelid / Radahn · Drops]"
    )
    assert ch.build_prefix(["World"], "Radahn", "Overview") == "[World / Radahn]"


def test_split_sections_labels_the_intro_overview_and_drops_empty_sections():
    body = "Intro line.\n## Location\nIn Caelid.\n## Empty\n\n## Drops\nA rune."
    assert ch.split_sections(body) == [
        ("Overview", "Intro line."),
        ("Location", "In Caelid."),
        ("Drops", "A rune."),
    ]


# ── sentence packing ─────────────────────────────────────────────────────────


def test_packing_respects_the_budget_and_carries_one_sentence_of_overlap():
    text = " ".join(words(3, f"s{i}") for i in range(6))  # six 3-word sentences
    chunks = ch.pack_sentences(text, max_tokens=7, overlap=1)
    assert len(chunks) > 1
    for prev, nxt in zip(chunks, chunks[1:]):
        assert nxt.split(". ")[0] + "." == prev.split(". ")[-1]  # last sentence carried over


def test_an_overlong_sentence_is_hard_split_on_words():
    chunks = ch.pack_sentences(words(20, "w"), max_tokens=6, overlap=0)
    assert [len(c.split()) for c in chunks] == [6, 6, 6, 2]


@pytest.mark.xfail(
    strict=True,
    reason="C5: after a flush the overlap sentence + the next "
    "sentence are not re-checked, so a chunk can reach ~2x the budget. "
    "Fix lands with the M4 re-chunk (keeps code == current corpus until then).",
)
def test_every_chunk_stays_within_the_budget():
    text = " ".join(words(5, f"s{i}") for i in range(4))
    chunks = ch.pack_sentences(text, max_tokens=6, overlap=1)
    assert all(len(c.split()) <= 6 for c in chunks)


# ── dedup + entities ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Video Location Video Location", "Video Location"),
        ("Drops a rune. Drops a rune. Then leaves.", "Drops a rune. Then leaves."),
        ("Nothing repeated here.", "Nothing repeated here."),
    ],
)
def test_dedup_text_collapses_rendered_duplicates(raw, expected):
    assert ch._dedup_text(raw) == expected


def test_denoise_entities_keeps_real_names_and_guarantees_the_subject():
    ents = ["Elden Ring", "Str", "daggers", "Malenia", "Caelid"]
    out = ch._denoise_entities(ents, breadcrumb=["Caelid"], title="Swamp of Aeonia")
    assert out == ["Swamp of Aeonia", "Malenia"]


def test_slug_to_name_decodes_wiki_urls():
    assert ch.slug_to_name("https://w/Starscourge+Radahn") == "Starscourge Radahn"
    assert ch.slug_to_name("https://w/Bloodhound%27s+Fang/") == "Bloodhound's Fang"


def test_gazetteer_drops_stopwords_and_short_names():
    pages = [
        {
            "title": "Malenia",
            "internal_links": ["https://w/Map", "https://w/Ab", "https://w/Haligtree"],
        }
    ]
    assert ch.build_gazetteer(pages) == ["Haligtree", "Malenia"]


# ── facets + stats ───────────────────────────────────────────────────────────


def test_compute_facets_from_breadcrumb_and_stat_card():
    page = {
        "title": "Carian Regal Scepter",
        "body_text": "A staff.",
        "breadcrumb": ["Equipment & Magic", "Weapons", "Glinstone Staves"],
    }
    stats = {"scaling": {"int": "B"}, "weight": 3.5, "fp_cost": "12", "weak_to": ["Fire"]}
    assert ch.compute_facets(page, stats) == {
        "dlc": False,
        "subject": "Carian Regal Scepter",
        "weapon_type": "Glintstone Staffs",  # wiki typo canonicalised
        "scaling_int": "B",
        "weight": 3.5,
        "weak_to": ["Fire"],
        # fp_cost "12" is a string → not a facet (only ints are)
    }


@pytest.mark.parametrize(
    ("intro", "expected"),
    [
        ("A katana found in the Realm of Shadow.", True),
        ("Brand new weapon in the Shadow of the Erdtree DLC.", True),
        ("A base-game katana.", False),
        ("A base-game katana. " + "x" * 2100 + " Shadow of the Erdtree", False),  # past intro
    ],
)
def test_is_dlc_reads_only_the_intro(intro, expected):
    assert ch._is_dlc({"body_text": intro}) is expected


def test_stats_text_renders_a_readable_block():
    stats = {"attack": {"phy": 100}, "scaling": {"dex": "B"}, "weight": 3.5, "weak_to": ["Fire"]}
    assert ch.stats_text(stats) == "Attack — Phy 100. Scaling — Dex B. Weight 3.5. Weak to Fire"
    assert ch.stats_text({}) == ""


def test_chunk_ids_are_deterministic_but_positional():
    """Ids shift when a page gains/loses chunks, so nothing may key on them long-term
    (eval labels use (url, section) instead; merge_embeddings keys on content hash)."""
    a = ch.make_chunk_id("u", "body", 0)
    assert a == ch.make_chunk_id("u", "body", 0)
    assert a != ch.make_chunk_id("u", "body", 1)


# ── chunk_page end to end (blank spaCy, no model download) ───────────────────


def test_chunk_page_emits_stats_body_dialogue_and_descriptions():
    page = {
        "url": "https://w/Rennala",
        "title": "Rennala",
        "category": "boss",
        "breadcrumb": ["Bosses"],
        "image_url": None,
        "stats": {"weak_to": ["Strike"]},
        "body_text": "Rennala is the Queen of the Full Moon and head of the Academy of "
        "Raya Lucaria in Liurnia.\n## Drops\nShe drops the Great Rune of the "
        "Unborn and Remembrance of the Full Moon Queen when defeated.\n"
        "## Tiny\nToo short.",
        "dialogue": [
            "Thou'rt a stranger to me. Return to the Academy and leave me be, "
            "I have no need of thee or thy kind."
        ],
        "item_descriptions": [],
    }
    ctx = ch.build_matcher(["Rennala", "Liurnia", "Great Rune of the Unborn"])
    chunks = ch.chunk_page(page, ctx)
    kinds = [(c.section_heading, c.chunk_type) for c in chunks]
    assert kinds == [
        ("Stats", "body"),
        ("Overview", "body"),
        ("Drops", "body"),
        ("Dialogue", "dialogue"),
    ]  # "Too short." dropped (< MIN_CHUNK_CHARS)
    assert chunks[0].raw_text == "Weak to Strike"  # short stats chunk kept on purpose
    assert all("Rennala" in c.entities for c in chunks)  # the page subject is always tagged
    assert "Liurnia" in chunks[1].entities
    assert all(c.facets["subject"] == "Rennala" for c in chunks)
    assert chunks[1].text.startswith("[Bosses / Rennala]\n")
