"""Real pages from a local corpus build (marker `cache`; deselected by default).

The build is made from the local wiki HTML cache, which is never committed:
    uv run python data_pipeline/build_corpus.py all --build <id>
    uv run pytest -m cache                  # reads $CORPUS_BUILD, else the newest build
Expectations were checked by hand against each cached page (see the M4 ledger).
"""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import pytest

from corpus import paths
from corpus.facets import dlc_flags, dlc_hub_members
from corpus.model import PageRecord
from corpus.urls import BASE_URL, normalise_url

pytestmark = pytest.mark.cache

SAMPLE_FILE = Path(paths.__file__).with_name("dlc_sample.json")
MIN_AGREEMENT = 0.95
# Two hand-labelled rounds of 30 base + 30 DLC item/boss/location pages, each drawn in seed order.
# Round 20261204 failed the first rule (0.85) and was then used to choose the fix (development
# data); round 20261205 was drawn afterwards, excluding round 1's pages, to confirm it.
SAMPLE_SEEDS = (20261204, 20261205)


def _build_dir() -> Path | None:
    if os.environ.get("CORPUS_BUILD"):
        return paths.build_dir(os.environ["CORPUS_BUILD"])
    builds = [d for d in paths.BUILDS_DIR.glob("*") if (d / "pages.jsonl").exists()]
    return max(builds, key=lambda d: (d / "pages.jsonl").stat().st_mtime) if builds else None


def _read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


@pytest.fixture(scope="module")
def build() -> Path:
    out = _build_dir()
    if out is None or not (out / "pages.jsonl").exists():
        pytest.skip("no local corpus build (run data_pipeline/build_corpus.py all --build <id>)")
    return out


@pytest.fixture(scope="module")
def pages(build) -> dict[str, PageRecord]:
    return {row["url"]: PageRecord.from_dict(row) for row in _read_jsonl(build / "pages.jsonl")}


@pytest.fixture(scope="module")
def dlc_flag(pages) -> dict[str, bool]:
    page_list = list(pages.values())
    return dlc_flags(page_list, dlc_hub_members(page_list))


@pytest.fixture(scope="module")
def chunks(build) -> dict[str, list[dict]]:
    if not (build / "chunks.jsonl").exists():
        pytest.skip(f"{build.name} has no chunks.jsonl yet (run the chunk stage)")
    by_url: dict[str, list[dict]] = defaultdict(list)
    for row in _read_jsonl(build / "chunks.jsonl"):
        by_url[row["url"]].append(row)
    return by_url


def url(title: str) -> str:
    return f"{BASE_URL}/{title.replace(' ', '+')}"


@pytest.mark.parametrize("seed", SAMPLE_SEEDS)
def test_dlc_flag_agrees_with_the_hand_labelled_sample(dlc_flag, seed):
    sample = [s for s in json.loads(SAMPLE_FILE.read_text(encoding="utf-8")) if s["seed"] == seed]
    assert len(sample) == 60 and sum(s["dlc"] for s in sample) == 30
    misses = [s for s in sample if dlc_flag[s["url"]] != s["dlc"]]
    agreement = 1 - len(misses) / len(sample)

    today: dict[str, bool] = {}
    if paths.OLD_CHUNKS_FILE.exists():
        for row in _read_jsonl(paths.OLD_CHUNKS_FILE):
            today.setdefault(normalise_url(row["url"]), bool((row.get("facets") or {}).get("dlc")))
    scored = [s for s in sample if s["url"] in today]
    if scored:
        today_agreement = sum(today[s["url"]] == s["dlc"] for s in scored) / len(scored)
        print(f"\n{seed} today's rule: {today_agreement:.3f} on {len(scored)} sample pages")
    print(f"{seed} build rule: {agreement:.3f}; misses: {[(s['url'], s['dlc']) for s in misses]}")
    assert agreement >= MIN_AGREEMENT, misses


# The expectations below were checked against each page's cached HTML, read with BeautifulSoup
# independently of the parser (the M4 ledger, Task 9, lists what was compared).


def _page(chunks, title: str) -> list[dict]:
    rows = chunks.get(url(title), [])
    assert rows, f"no chunks for {title}"
    return rows


def _lines(rows: list[dict], section: str) -> list[str]:
    return [
        line for c in rows if c["section_heading"] == section for line in c["raw_text"].split("\n")
    ]


def _first_cells(lines: list[str]) -> list[str]:
    return [line.split(";", 1)[0] for line in lines if ";" in line]


def _step_order(rows: list[dict], parent: str) -> list[str]:
    steps: list[str] = []
    for c in rows:
        if c["section_heading"].startswith(parent + " › "):
            step = c["section_heading"].split(" › ", 1)[1]
            if not steps or steps[-1] != step:
                steps.append(step)
    return steps


def test_moonveil_has_its_standard_rows_plus_zero_to_ten(chunks):
    rows = _first_cells(_lines(_page(chunks, "Moonveil"), "Upgrades in Elden Ring"))
    expected = ["Standard"] + [f"Standard +{i}" for i in range(1, 11)]
    assert rows == [f"Moonveil: {label}" for label in expected]


def test_longsword_keeps_the_max_and_standard_tables_only(chunks):
    # each kept upgrade tab is a section of its own (tab headings open sections: final review)
    kept = ["Max Upgrades", "standard Upgrades"]
    upgrades = [c for c in _page(chunks, "Longsword") if "Upgrades" in c["section_heading"]]
    assert {c["section_heading"] for c in upgrades} == set(kept)
    assert {c["raw_text"].split("\n", 1)[0] for c in upgrades} == set(kept)  # the caption line
    rows = [r for section in kept for r in _first_cells(_lines(upgrades, section))]
    max_rows = "Std Hvy Keen Qua Fire Flame Lit Sac Mag Col Poi Blood Occ".split()
    assert [r for r in rows if r.endswith("+25") and "Standard" not in r] == [
        f"Longsword: {a}+25" for a in max_rows
    ]
    standard = ["Standard"] + [f"Standard +{i}" for i in range(1, 26)]
    assert [r for r in rows if "Standard" in r] == [f"Longsword: {s}" for s in standard]
    # the cached page also holds 12 full per-affinity tables (Heavy, Keen, ...); they are dropped
    assert not [r for r in rows if r.startswith(("Longsword: Heavy", "Longsword: Keen +"))]


def test_malenia_keeps_the_ng_plus_and_attacks_tables(chunks):
    rows = _page(chunks, "Malenia Blade of Miquella")
    ng = _lines(rows, "Combat information › Resistances")
    assert _first_cells(ng) == [
        "HP", "Defense", "Runes", "Poison", "Scarlet Rot", "Hemorrhage", "Frostbite", "Sleep",
        "Madness",
    ]  # fmt: skip
    assert next(line for line in ng if line.startswith("HP;")).endswith("NG+7: 47,249")
    attacks = _first_cells(_lines(rows, "Boss Guide › Attacks & Counters"))
    assert attacks == [
        "Attack", "Malenia's Dance (1.00 only)", "Waterfowl Dance", "Kick", "Thrust",
        "Rapid Prosthesis Slices", "Uppercut + Slam OR Charge + Spin", "Lunging Grab",
        "Scarlet Aeonia", "Scarlet Explosion", "Flying Sweep + Thrust", "Counter Kick",
        "Phantom Spirits",
    ]  # fmt: skip


def test_ranni_quest_steps_are_in_page_order_with_dialogue(chunks):
    rows = _page(chunks, "Ranni the Witch")
    parent = "Ranni Questline: How to Complete Ranni's Quest in Elden Ring"
    assert _step_order(rows, parent) == [
        "Ranni's Quest - First Meeting",
        "Ranni's Quest - Missed First Meeting",
        "Ranni's Quest - The Hidden Treasure of Nokron",
        "Ranni's Quest - Releasing Ranni",
        "Ranni's Quest - Returning to Ranni",
    ]
    assert any(c["chunk_type"] == "dialogue" for c in rows)


def test_stormveil_walkthrough_steps_are_in_order(chunks):
    rows = _page(chunks, "Stormveil Castle")
    assert {c["doc_type"] for c in rows} == {"walkthrough"}
    # the cached page's h3 steps under "Full Stormveil Castle Walkthrough"; the title prefix of
    # "Stormveil Castle - Courtyard" and "STORMVEIL CASTLE TRIVIA" is stripped, and the empty
    # Map / Videos / Speed Run headings make no chunk
    assert _step_order(rows, "Full Stormveil Castle Walkthrough") == [
        "The Castle's Entrance", "The Wine Cellar", "The Banished Knight",
        "Wine Cellar - Top Level", "Castle Rooftops", "The Grafted Scion", "Courtyard Stock Room",
        "An Extra Stonesword Key", "Courtyard", "Clearing the Castle", "Mini-Boss: Lion Guardian",
        "Where to find the Claw Talisman", "Facing Godrick the Grafted",
        "Godrick the Grafted's Throne Room", "Using Godrick's Great Rune",
        "Exploring the Castle's Underground Crypt", "Where to find the Crucible Knight", "TRIVIA",
        "Entry to Cliffside", "Cliffside to Rampart Tower", "Rampart Towers to Liftside Chamber",
        "Liftside Chamber to the Courtyard and Godrick", "After Godrick",
    ]  # fmt: skip


def test_katanas_hub_keeps_every_table_row_incl_moonveil(chunks):
    caption_prefix = "Shadow of the Erdtree Katanas "
    found: list[tuple[str, str]] = []
    for c in _page(chunks, "Katanas"):
        caption = ""
        for line in c["raw_text"].split("\n"):
            if line.startswith(caption_prefix):
                caption = line[len(caption_prefix) :]
            elif line.startswith("Name: "):
                found.append((caption, line.split(";", 1)[0][len("Name: ") :]))
    # 14 tables in the cached page: two of 10 katanas, twelve affinity tables of 2
    assert len(found) == 2 * 10 + 12 * 2
    assert ("Base Values", "Moonveil") in found
    assert ("Max Standard Values", "Moonveil") in found


def test_highland_attire_has_its_location_section(chunks):
    rows = _page(chunks, "Highland Attire")
    [where] = [
        c for c in rows if c["section_heading"] == "Where to find Highland Attire in Elden Ring"
    ]
    assert "Highland Warrior Set" in where["raw_text"]
    assert all(c["facets"]["dlc"] for c in rows)  # a Shadow of the Erdtree chest piece


def test_glintstone_pebble_has_its_fp_cost_in_stats(chunks):
    [stats] = [c for c in _page(chunks, "Glintstone Pebble") if c["section_heading"] == "Stats"]
    assert "FP Cost 7" in stats["raw_text"]
    assert stats["stats"]["fp_cost"] == 7


def test_erdtrees_favor_has_effect_location_and_description(chunks):
    rows = _page(chunks, "Erdtree's Favor")
    assert [(c["section_heading"], c["chunk_type"]) for c in rows] == [
        ("Overview", "body"),
        ("Effect in Elden Ring", "body"),
        ("Where to find Erdtree's Favor in Elden Ring", "body"),
        ("Notes & Tips", "body"),
        ("Builds with Erdtree's Favor", "body"),
        ("Item Description", "item_desc"),
    ]
    assert not any(c["facets"]["dlc"] for c in rows)
    # the +1 and +2 variants are pages of their own
    assert {url("Erdtree's Favor 1"), url("Erdtree's Favor 2")} <= chunks.keys()


def test_flask_of_crimson_tears_keeps_the_healing_table(chunks):
    section = (
        "Upgrade Guide › Total Healing by Upgrade Level of the Flask of Crimson Tears in Elden Ring"
    )
    lines = _lines(_page(chunks, "Flask of Crimson Tears"), section)
    assert lines[0] == "; ".join(f"+{i}" for i in range(13))
    assert lines[1].startswith("Standard; 250;") and lines[1].endswith("; 810")


def test_messmer_is_a_dlc_boss_with_chunks(chunks):
    rows = _page(chunks, "Messmer the Impaler")
    assert all(c["facets"]["dlc"] for c in rows)
    assert rows[0]["section_heading"] == "Stats"
    assert rows[0]["stats"]["weak_to"] == ["Slash", "Holy", "Frostbite"]
    assert any(c["section_heading"] == "Boss Guide › Attacks & Counters" for c in rows)


def test_rellanas_twin_blades_is_a_dlc_weapon(chunks):
    rows = _page(chunks, "Rellana's Twin Blades")
    assert all(c["facets"]["dlc"] for c in rows)
    upgrades = _first_cells(_lines(rows, "Upgrades in Elden Ring"))
    labels = ["Standard"] + [f"Standard +{i}" for i in range(1, 11)]
    assert upgrades == [f"Rellana's Twin Blades: {label}" for label in labels]


def test_walkthrough_page_is_a_walkthrough(chunks):
    rows = _page(chunks, "Walkthrough")
    assert {c["doc_type"] for c in rows} == {"walkthrough"}
    assert len(rows) > 100


def test_tabbed_walkthrough_steps_are_sections_in_page_order(chunks):
    # Both walkthroughs keep their steps in tab widgets: each tab heading opens a section
    # (final review of M4a: before the fix 412 of 416 chunks sat in one section).
    base = _step_order(_page(chunks, "Walkthrough"), "100% Walkthrough Guide")
    assert base[:4] == [
        "The Chapel of Anticipation",
        "Tutorial - Stranded Graveyard",
        "Entering Limgrave",
        "Limgrave - Church of Elleh",
    ]
    assert len(base) >= 30  # its legacy-dungeon tabs are top-level sections of their own
    dlc = _step_order(_page(chunks, "Shadow of the Erdtree Walkthrough"), "100% Guide")
    assert dlc.index("How to Enter the Shadow Realm") < dlc.index("Clearing Belurat Gaol")
    for title in ("Walkthrough", "Shadow of the Erdtree Walkthrough"):
        sizes = Counter(c["section_heading"] for c in _page(chunks, title))
        assert max(sizes.values()) <= 20, title
