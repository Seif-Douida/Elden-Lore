"""Build stages: inventory -> parse -> chunk under builds/<id>/ (corpus/build.py)."""

from __future__ import annotations

import json

import pytest

from corpus import build, paths
from tests.helpers import WIKI, wiki_html, wiki_url, write_cache

INFOBOX = (
    '<div class="infobox"><table class="wiki_table">'
    "<tr><td>Type</td><td>Katana</td></tr></table></div>"
)


def words(text: str) -> int:
    return len(text.split())


@pytest.fixture
def mini(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    monkeypatch.setattr(paths, "CACHE_DIR", cache)
    monkeypatch.setattr(paths, "BUILDS_DIR", tmp_path / "builds")
    discovered = tmp_path / "discovered_urls.jsonl"
    discovered.write_text(json.dumps({"url": f"{WIKI}/moonveil", "category": "item"}) + "\n")
    monkeypatch.setattr(paths, "DISCOVERED_FILE", discovered)
    crumbs = ["Equipment & Magic", "Weapons", "Katanas"]
    write_cache(
        cache,
        wiki_url("Moonveil"),
        wiki_html(
            "Moonveil",
            "<p>A katana found in Caelid near Malenia.</p><h3>Where to Find Moonveil</h3>"
            "<p>Dropped by a Magma Wyrm.</p><h3>Notes</h3><ul><li>Strong.</li><li>Fast.</li></ul>",
            breadcrumb=crumbs,
            infobox=INFOBOX,
        ),
        mtime=1,
    )
    write_cache(
        cache,
        f"{WIKI}/moonveil",
        wiki_html("Moonveil", "<p>Old copy.</p>", url=wiki_url("Moonveil")),
        mtime=0,
    )
    write_cache(
        cache,
        wiki_url("Malenia"),
        wiki_html(
            "Malenia",
            "<p>A boss who fights with Moonveil users.</p><h3>Drops</h3><p>A rune.</p>",
            breadcrumb=["World Information", "Bosses"],
        ),
    )
    write_cache(
        cache,
        wiki_url("Katanas"),
        wiki_html(
            "Katanas",
            "<table><tr><th>Name</th></tr>"
            "<tr><td><a href='/Moonveil'>Moonveil</a></td></tr></table>",
            breadcrumb=["Equipment & Magic", "Weapons"],
        ),
    )
    return tmp_path


def run_all(build_id: str) -> None:
    build.run_inventory(build_id)
    build.run_parse(build_id, workers=1)
    build.run_chunk(build_id, count_tokens=words)


def test_stages_write_their_files(mini):
    run_all("m4_a")
    out = paths.build_dir("m4_a")
    inventory = [json.loads(x) for x in (out / "inventory.jsonl").read_text().splitlines()]
    assert [e["url"] for e in inventory] == [
        wiki_url("Katanas"),
        wiki_url("Malenia"),
        wiki_url("Moonveil"),
    ]
    chunks = [
        json.loads(x) for x in (out / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    moonveil = [c for c in chunks if c["url"] == wiki_url("Moonveil")]
    assert [c["section_heading"] for c in moonveil] == [
        "Overview",
        "Where to Find Moonveil",
        "Notes",
    ]
    assert moonveil[0]["raw_text"] == "A katana found in Caelid near Malenia.\nType: Katana"
    assert moonveil[0]["entities"] == ["Moonveil", "Malenia"]
    assert moonveil[0]["facets"] == {"dlc": False, "subject": "Moonveil", "weapon_type": "Katanas"}


def test_chunk_tags_heading_names_and_lowercase_things(mini):
    # M7a Task 7: F1 (the section's own heading names a page) and F2 (a multi-word thing in
    # another case) are wired into the chunk stage.
    cache = mini / "cache"
    write_cache(
        cache,
        wiki_url("Boss Hub"),
        wiki_html(
            "Boss Hub",
            "<p>All bosses.</p><h3>Malenia</h3><p>Beware the magma wyrm.</p>",
            breadcrumb=["World Information"],
        ),
    )
    write_cache(
        cache,
        wiki_url("Magma Wyrm"),
        wiki_html("Magma Wyrm", "<p>A foe.</p>", breadcrumb=["World Information", "Bosses"]),
    )
    run_all("m7a_a")
    text = (paths.build_dir("m7a_a") / "chunks.jsonl").read_text(encoding="utf-8")
    chunks = [json.loads(x) for x in text.splitlines()]
    hub = {c["section_heading"]: c["entities"] for c in chunks if c["url"] == wiki_url("Boss Hub")}
    assert hub["Malenia"] == ["Boss Hub", "Malenia", "Magma Wyrm"]


def _armor_table(name: str, wgt: str) -> str:
    return (
        f'<table class="wiki_table"><tr><td><a href="/{name.replace(" ", "+")}">{name}</a>'
        f"</td><td>Wgt. {wgt}</td></tr></table>"
    )


def test_chunk_gives_an_armor_set_its_full_weight(mini):
    # 2026-12-20: a set page's weight was its first piece's (the helm), so "heaviest armor"
    # ranked sets by their helms. The chunk stage now sums one piece per slot.
    cache = mini / "cache"
    for name, slot, wgt in [("Goat Helm", "Helms", "11.3"), ("Goat Armor", "Chest Armor", "26.5")]:
        write_cache(
            cache,
            wiki_url(name),
            wiki_html(
                name,
                "<p>A piece.</p>",
                breadcrumb=["Equipment & Magic", "Armor", slot],
                infobox=f'<div class="infobox">{_armor_table(name, wgt)}</div>',
            ),
        )
    write_cache(
        cache,
        wiki_url("Goat Set"),
        wiki_html(
            "Goat Set",
            "<p>A heavy set.</p>"
            + _armor_table("Goat Helm", "11.3")
            + _armor_table("Goat Armor", "26.5"),
            breadcrumb=["Equipment & Magic", "Armor"],
        ),
    )
    run_all("m7a_w")
    text = (paths.build_dir("m7a_w") / "chunks.jsonl").read_text(encoding="utf-8")
    chunks = [json.loads(x) for x in text.splitlines() if json.loads(x)["title"] == "Goat Set"]
    assert {c["facets"]["weight"] for c in chunks} == {37.8}
    stats = [c for c in chunks if c["section_heading"] == "Stats"]
    assert stats and "Weight 37.8" in stats[0]["raw_text"]


def test_build_is_byte_identical_across_runs(mini):
    run_all("m4_a")
    run_all("m4_b")
    for name in ("inventory.jsonl", "pages.jsonl", "chunks.jsonl", "boilerplate.json"):
        assert (paths.build_dir("m4_a") / name).read_bytes() == (
            paths.build_dir("m4_b") / name
        ).read_bytes()


def test_parallel_parse_matches_serial(mini):
    for build_id, workers in (("m4_a", 1), ("m4_b", 2)):
        build.run_inventory(build_id)
        build.run_parse(build_id, workers=workers)
    serial, parallel = paths.build_dir("m4_a"), paths.build_dir("m4_b")
    assert (serial / "pages.jsonl").read_bytes() == (parallel / "pages.jsonl").read_bytes()


def test_chunk_ids_ignore_page_order(mini):
    run_all("m4_a")
    first, second = paths.build_dir("m4_a"), paths.build_dir("m4_b")
    second.mkdir(parents=True)
    lines = (first / "pages.jsonl").read_text(encoding="utf-8").splitlines()
    (second / "pages.jsonl").write_text("\n".join(reversed(lines)) + "\n", encoding="utf-8")
    build.run_chunk("m4_b", count_tokens=words)
    assert (first / "chunks.jsonl").read_bytes() == (second / "chunks.jsonl").read_bytes()
