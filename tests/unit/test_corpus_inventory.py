"""Inventory: which cache files are pages, under which canonical URL (data_pipeline/corpus)."""

from __future__ import annotations

import json

import pytest

from corpus import paths
from corpus.inventory import build_inventory, canonical_url
from corpus.urls import normalise_url
from tests.helpers import WIKI, wiki_html, wiki_url, write_cache


def manifest(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


@pytest.fixture
def cache(tmp_path):
    return tmp_path / "cache"


@pytest.fixture
def discovered(tmp_path):
    return manifest(tmp_path / "discovered_urls.jsonl", [])


def test_normalise_url_decodes_and_unifies_apostrophes():
    assert normalise_url(f"{WIKI}/Ranni%27s+Quest/") == f"{WIKI}/Ranni's+Quest"
    assert normalise_url(f"{WIKI}/Ranni%E2%80%99s+Quest") == f"{WIKI}/Ranni's+Quest"
    assert normalise_url(f"{WIKI}/Ranni’s+Quest") == f"{WIKI}/Ranni's+Quest"
    assert normalise_url(f"{WIKI}/Moonveil#Location") == f"{WIKI}/Moonveil"
    assert normalise_url(f"{WIKI}/Ranni the%20Witch") == f"{WIKI}/Ranni+the+Witch"
    assert normalise_url(f"{WIKI}/godrick+the+Grafted") == f"{WIKI}/godrick+the+Grafted"


def test_canonical_url_reads_the_link_and_ignores_other_domains():
    assert canonical_url(wiki_html("Moonveil")) == f"{WIKI}/Moonveil"
    assert canonical_url(wiki_html("Ranni", url=f"{WIKI}/Ranni%27s+Quest")) == (
        f"{WIKI}/Ranni's+Quest"
    )
    other = wiki_html("Estus", url="https://darksouls3.wiki.fextralife.com/Estus+Flask")
    assert canonical_url(other) is None
    assert canonical_url(wiki_html("Moonveil", canonical=False)) is None


def test_variants_collapse_into_one_page_with_aliases(cache, tmp_path):
    write_cache(cache, wiki_url("Moonveil"), wiki_html("Moonveil"), mtime=1_000)
    newer = write_cache(cache, f"{WIKI}/moonveil", wiki_html("Moonveil"), mtime=2_000)
    found = manifest(
        tmp_path / "d.jsonl",
        [{"url": wiki_url("Moonveil"), "category": "item"}, {"url": f"{WIKI}/moonveil"}],
    )

    entries, report = build_inventory(cache, found)

    assert len(entries) == 1
    assert entries[0].url == f"{WIKI}/Moonveil"
    assert entries[0].aliases == [f"{WIKI}/moonveil"]
    assert entries[0].file == newer.name
    assert report["files"] == 2 and report["pages"] == 1


def test_conflict_flagged_only_when_content_text_differs(cache, discovered):
    body = "<p>A katana.</p>"
    write_cache(cache, wiki_url("Moonveil"), wiki_html("Moonveil", body), mtime=1)
    write_cache(
        cache,
        f"{WIKI}/moonveil",
        wiki_html("Moonveil", body, url=wiki_url("Moonveil"), head="<meta name='x'>"),
        mtime=2,
    )
    write_cache(cache, wiki_url("Uchigatana"), wiki_html("Uchigatana", "<p>Old.</p>"), mtime=1)
    write_cache(
        cache,
        f"{WIKI}/uchigatana",
        wiki_html("Uchigatana", "<p>New.</p>", url=wiki_url("Uchigatana")),
        mtime=2,
    )

    entries, report = build_inventory(cache, discovered)

    flags = {e.url: e.conflict for e in entries}
    assert flags == {wiki_url("Moonveil"): False, wiki_url("Uchigatana"): True}
    assert report["conflicts"] == [wiki_url("Uchigatana")]


def test_files_without_canonical_and_denied_pages_are_counted_not_included(cache, discovered):
    write_cache(cache, f"{WIKI}/Broken", wiki_html("Broken", canonical=False))
    write_cache(cache, f"{WIKI}/Patch+Notes", wiki_html("Patch Notes"))
    write_cache(cache, wiki_url("Moonveil"), wiki_html("Moonveil"))

    entries, report = build_inventory(cache, discovered)

    assert [e.url for e in entries] == [wiki_url("Moonveil")]
    assert (report["files"], report["no_canonical"], report["denied"], report["pages"]) == (
        3,
        1,
        1,
        1,
    )


def test_urls_that_reach_a_denied_page_are_listed(cache, tmp_path):
    # A cached file under an allowed URL whose canonical is deny-listed: the build drops it on
    # purpose and lists both URLs.
    denied = f"{WIKI}/Interactive+Map"
    write_cache(cache, f"{WIKI}/Map+Link", wiki_html("Interactive Map", url=denied))
    write_cache(cache, wiki_url("Moonveil"), wiki_html("Moonveil"))
    found = manifest(tmp_path / "d.jsonl", [{"url": f"{WIKI}/Map+Link"}])

    entries, report = build_inventory(cache, found)

    assert [e.url for e in entries] == [wiki_url("Moonveil")]
    assert report["denied_urls"] == [denied, f"{WIKI}/Map+Link"]


def test_the_front_page_is_a_page_under_its_canonical_url(cache, tmp_path):
    # M4c: the old crawl kept the front page under /Elden+Ring; its canonical is /Elden+Ring+Wiki.
    home = f"{WIKI}/Elden+Ring+Wiki"
    write_cache(cache, f"{WIKI}/Elden+Ring", wiki_html("Elden Ring Wiki", url=home))
    write_cache(cache, wiki_url("Moonveil"), wiki_html("Moonveil"))
    found = manifest(tmp_path / "d.jsonl", [{"url": f"{WIKI}/Elden+Ring"}])

    entries, report = build_inventory(cache, found)

    assert [e.url for e in entries] == [home, wiki_url("Moonveil")]
    assert entries[0].aliases == [f"{WIKI}/Elden+Ring"]
    assert report["denied_urls"] == []


def test_canonical_pointing_elsewhere_joins_that_page(cache, tmp_path):
    # A file name is md5(url), so a file's own URL is known only from the manifest or a link.
    target = wiki_url("Godefroy the Grafted")
    source = wiki_url("Godfrey the Grafted")
    write_cache(cache, target, wiki_html("Godefroy the Grafted"), mtime=1)
    write_cache(cache, source, wiki_html("Godefroy the Grafted", url=target), mtime=2)
    found = manifest(tmp_path / "d.jsonl", [{"url": source, "category": "boss"}])

    entries, _ = build_inventory(cache, found)

    assert [(e.url, e.aliases) for e in entries] == [(target, [wiki_url("Godfrey the Grafted")])]


def test_link_targets_that_hit_a_cached_file_become_aliases(cache, discovered):
    # The old crawler cached some pages under link spellings that are in no manifest.
    write_cache(cache, f"{WIKI}/ranni's+rise", wiki_html("Ranni's Rise"))
    link = '<p><a href="/ranni&#39;s+rise">rise</a> <a href="/Missing+Page">gone</a></p>'
    write_cache(cache, wiki_url("Ranni"), wiki_html("Ranni", link))

    entries, _ = build_inventory(cache, discovered)

    assert [(e.url, e.aliases) for e in entries] == [
        (wiki_url("Ranni"), []),
        (f"{WIKI}/Ranni's+Rise", [f"{WIKI}/ranni's+rise"]),
    ]


def test_uncached_link_naming_a_page_in_another_word_order_becomes_its_alias(cache, discovered):
    # Today's corpus (and the saved M5a routing) has "Castle Redmane", from a link to a page that
    # was never cached; the page is "Redmane Castle". Case-only variants are not aliased: tags
    # match case-sensitively, and lowercase titles are prose words ("glaive", "dexterity").
    links = (
        '<p><a href="/Castle+Redmane">a</a> <a href="/redmane+castle">b</a>'
        ' <a href="/Castle+Morne">c</a></p>'
    )
    write_cache(cache, wiki_url("Redmane Castle"), wiki_html("Redmane Castle"))
    write_cache(cache, wiki_url("Radahn"), wiki_html("Radahn", links))

    entries, _ = build_inventory(cache, discovered)

    aliases = {e.url: e.aliases for e in entries}
    assert aliases[wiki_url("Redmane Castle")] == [f"{WIKI}/Castle+Redmane"]


def test_category_hint_from_manifest_else_lore(cache, tmp_path):
    write_cache(cache, wiki_url("Moonveil"), wiki_html("Moonveil"))
    write_cache(cache, wiki_url("Unlisted"), wiki_html("Unlisted"))
    found = manifest(tmp_path / "d.jsonl", [{"url": wiki_url("Moonveil"), "category": "item"}])

    entries, _ = build_inventory(cache, found)

    assert {e.url: e.category_hint for e in entries} == {
        wiki_url("Moonveil"): "item",
        wiki_url("Unlisted"): "lore",
    }


def test_build_id_must_be_lowercase_alnum():
    assert paths.build_dir("m4_20261210") == paths.BUILDS_DIR / "m4_20261210"
    for bad in ("M4", "m4-1", "", "../x", "m4 1"):
        with pytest.raises(ValueError):
            paths.build_dir(bad)
