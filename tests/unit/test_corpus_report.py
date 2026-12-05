"""Build report and invariants (corpus/report.py)."""

from __future__ import annotations

import json

from corpus import report

WIKI = "https://eldenring.wiki.fextralife.com"
LONG = (
    "A sentence that is comfortably longer than eighty characters, so no short-chunk rule applies."
)


def url(title: str) -> str:
    return f"{WIKI}/{title.replace(' ', '+')}"


def chunk(title: str, section: str = "Overview", raw: str = LONG, n: int = 0, **kw) -> dict:
    row = {
        "chunk_id": kw.pop("chunk_id", f"{title}|{section}|{n}"),
        "text": f"Elden Ring > {title} > {section}\n{raw}",
        "raw_text": raw,
        "url": url(title),
        "title": title,
        "category": "item",
        "doc_type": "page",
        "breadcrumb": [],
        "section_heading": section,
        "chunk_type": "body",
        "entities": [title],
        "image_url": None,
        "source_type": "wiki",
        "facets": {"dlc": False, "subject": title},
        "stats": {},
    }
    row.update(kw)
    return row


def page(title: str, *aliases: str) -> dict:
    return {"url": url(title), "aliases": [url(a) for a in aliases]}


def words(text: str) -> int:
    return len(text.split())


def check(chunks, pages=None, **kw) -> list[str]:
    pages = pages if pages is not None else [page(t) for t in sorted({c["title"] for c in chunks})]
    return report.invariants(chunks, pages, words, lambda t: words(t) + 2, **kw)


def names(failures: list[str]) -> set[str]:
    return {f.split(":", 1)[0] for f in failures}


def test_clean_build_has_no_failures():
    assert check([chunk("Moonveil"), chunk("Moonveil", "Notes")]) == []


def test_invariant_flags_size():
    big = " ".join(["word"] * 479)  # 479 + the 6-word prefix line > 480
    assert names(check([chunk("Moonveil", raw=big)])) == {"size"}


def test_invariant_flags_short_chunk_split():
    split = [chunk("Moonveil", "Notes", "Short.", 0), chunk("Moonveil", "Notes", LONG, 1)]
    assert names(check([chunk("Moonveil"), *split])) == {"short_chunk"}
    whole = [chunk("Moonveil"), chunk("Moonveil", "Notes", "Short.")]
    assert check(whole) == []


def test_invariant_flags_boilerplate():
    nav = {
        "key": "- Weapons - Armor",
        "home": url("Weapons"),
        "pages": 25,
        "lines": ["- Weapons", "- Armor"],
    }
    on_home = chunk("Weapons", raw="Intro.\n- Weapons\n- Armor")
    leaked = chunk("Moonveil", raw=LONG + "\n- Weapons\n- Armor")
    partial = chunk("Katanas", raw="- Weapons\n- Armor and more")  # not the whole run of lines
    assert names(check([on_home, leaked, partial], boilerplate=[nav])) == {"boilerplate"}
    assert check([on_home, partial], boilerplate=[nav]) == []


def test_boilerplate_lines_inside_a_longer_kept_block_are_not_a_leak():
    # A two-line Notes list is boilerplate; longer Notes lists ending with the same two lines are
    # other blocks and stay (the real build had 402 such line-run hits, none a leaked block).
    tail = {
        "key": "- Sell Value: 10 - Notes go here",
        "home": url("Black Pyrefly"),
        "pages": 21,
        "lines": ["- Sell Value: 10", "- Notes go here"],
    }
    notes = {
        "kind": "list",
        "items": [[0, "You can hold up to 999."], [0, "Sell Value: 10"], [0, "Notes go here"]],
    }
    moss = page("Budding Cave Moss") | {"sections": [{"path": ["Notes"], "blocks": [notes]}]}
    home = chunk("Black Pyrefly", raw=LONG + "\n- Sell Value: 10\n- Notes go here")
    kept = chunk(
        "Budding Cave Moss", raw="- You can hold up to 999.\n- Sell Value: 10\n- Notes go here"
    )
    assert check([home, kept], [page("Black Pyrefly"), moss], boilerplate=[tail]) == []
    # the same page with the two-line copy as well: that copy is the leak
    leaked = chunk("Budding Cave Moss", "Notes", LONG + "\n- Sell Value: 10\n- Notes go here")
    pages = [page("Black Pyrefly"), moss]
    assert names(check([home, kept, leaked], pages, boilerplate=[tail])) == {"boilerplate"}


def test_a_longer_boilerplate_block_kept_on_its_home_is_not_a_leak():
    # Spear is the home of a 3-line boilerplate list that holds a 2-line boilerplate list's lines
    # (Backhand Blade's); Spear's copy stays, so its two lines there are not a leak.
    short = {
        "key": "- Flaming Strike - Flame of the Redmanes",
        "home": url("Backhand Blade"),
        "pages": 45,
        "lines": ["- Flaming Strike", "- Flame of the Redmanes"],
    }
    long_lines = ["- Flaming Strike", "- Flame of the Redmanes", "- Flame Spear"]
    longer = {
        "key": " ".join(long_lines),
        "home": url("Spear"),
        "pages": 27,
        "lines": long_lines,
    }
    block = {"kind": "list", "items": [[0, line[2:]] for line in long_lines]}
    spear = page("Spear") | {"sections": [{"path": ["Ashes"], "blocks": [block]}]}
    chunks = [
        chunk("Backhand Blade", raw=LONG + "\n- Flaming Strike\n- Flame of the Redmanes"),
        chunk("Spear", "Ashes", "\n".join(long_lines)),
        chunk("Spear"),
    ]
    pages = [page("Backhand Blade"), spear]
    assert check(chunks, pages, boilerplate=[short, longer]) == []


def test_invariant_flags_missing_overview():
    assert names(check([chunk("Moonveil", "Notes")])) == {"overview"}


def test_invariant_flags_duplicate_ids():
    twins = [chunk("Moonveil", chunk_id="x"), chunk("Moonveil", "Notes", chunk_id="x")]
    assert names(check(twins)) == {"unique_ids"}


def test_invariant_flags_too_many_points():
    assert names(check([chunk("Moonveil"), chunk("Moonveil", "Notes")], max_points=1)) == {"points"}


def test_invariant_flags_page_without_chunks():
    pages = [page("Moonveil"), page("Malenia")]
    assert names(check([chunk("Moonveil")], pages)) == {"coverage"}
    inventory = [url("Moonveil"), url("Ranni")]
    assert names(check([chunk("Moonveil")], [page("Moonveil")], inventory_urls=inventory)) == {
        "coverage"
    }


def test_invariant_flags_lost_old_page():
    pages = [page("Moonveil", "moonveil")]
    old = [chunk("moonveil"), chunk("Malenia")]
    assert names(check([chunk("Moonveil")], pages, old_chunks=old)) == {"old_pages"}
    denied = [chunk("moonveil"), {**chunk("x"), "url": f"{WIKI}/Elden+Ring+Wiki"}]
    assert check([chunk("Moonveil")], pages, old_chunks=denied) == []
    # /Elden+Ring is not deny-listed itself, but its cached file's canonical is (inventory)
    home = [chunk("moonveil"), {**chunk("x"), "url": f"{WIKI}/Elden+Ring"}]
    assert names(check([chunk("Moonveil")], pages, old_chunks=home)) == {"old_pages"}
    reached = [f"{WIKI}/Elden+Ring", f"{WIKI}/Elden+Ring+Wiki"]
    assert check([chunk("Moonveil")], pages, old_chunks=home, denied_urls=reached) == []


def test_invariant_flags_lost_routing_name(tmp_path):
    decisions = tmp_path / "decisions.jsonl"
    rows = [
        {"qid": "q1", "decision": {"entity_focus": ["Malenia", "Moonveil"]}},
        {"qid": "q2", "decision": {"entity_focus": None}},
    ]
    decisions.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    old = [chunk("Moonveil", entities=["Moonveil", "Malenia"])]
    failures = check([chunk("Moonveil")], old_chunks=old, decisions_path=decisions)
    assert names(failures) == {"routing_vocab"}


def test_routing_vocab_missing_lists_lost_names(tmp_path):
    decisions = tmp_path / "decisions.jsonl"
    rows = [
        {"qid": "q1", "decision": {"entity_focus": ["Malenia", "Moonveil", "Ranni"]}},
        {"qid": "q2", "decision": {"entity_focus": ["Godrick"]}},
        {"qid": "q3", "decision": {}},
    ]
    decisions.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    old = [
        chunk("Malenia", entities=["Malenia", "Moonveil"]),
        chunk("Godrick", entities=["Godrick"]),
    ]
    new = [chunk("Moonveil", entities=["Moonveil"])]
    # Ranni was never in the old entities: not the build's loss
    assert report.routing_vocab_missing(new, old, decisions) == ["Godrick", "Malenia"]


def test_roster_counts_by_breadcrumb_group():
    rows = [
        chunk("Moonveil", breadcrumb=["Equipment & Magic", "Weapons", "Katanas"]),
        chunk("Moonveil", "Notes", breadcrumb=["Equipment & Magic", "Weapons", "Katanas"]),
        chunk("Uchigatana", breadcrumb=["Equipment & Magic", "Weapons", "Katanas"]),
        chunk("Katanas", breadcrumb=["Equipment & Magic", "Weapons"], doc_type="hub"),
        chunk("Erdtree's Favor", breadcrumb=["Equipment & Magic", "Talismans"]),
    ]
    counts = report.roster_counts(rows, groups=("Katanas", "Talismans", "Torches"))
    assert counts == {"Katanas": 2, "Talismans": 1, "Torches": 0}


def test_intent_heading_match_counts():
    profiles = {
        "drops": {"sections": {"drops", "overview"}},
        "dialogue": {"sections": {"dialogue"}},
    }
    rows = [
        chunk("Malenia"),
        chunk("Malenia", "Drops"),
        chunk("Malenia", "Rune Drops"),
        chunk("Ranni", "Notes"),
    ]
    assert report.intent_heading_matches(rows, profiles) == {"drops": 3, "dialogue": 0}


def test_diff_lists_new_and_removed_pages_through_aliases():
    new = [chunk("Moonveil"), chunk("Star-Lined Sword")]
    old = [chunk("moonveil"), chunk("Malenia")]
    d = report.diff(new, old, aliases={url("moonveil"): url("Moonveil")})
    assert d["pages_new"] == [url("Star-Lined Sword")]
    assert d["pages_removed"] == [url("Malenia")]
    assert (d["pages"]["old"], d["pages"]["new"]) == (2, 2)
