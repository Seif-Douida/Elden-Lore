"""Page-level extractors moved from the old scrape.py / common.py (characterisation)."""

from __future__ import annotations

from bs4 import BeautifulSoup

from corpus.extract import (
    detect_doc_type,
    extract_breadcrumb,
    extract_dialogue,
    extract_image_url,
    extract_infobox,
    extract_item_descriptions,
    extract_stats,
    extract_title,
    infer_category,
    normalise,
)
from corpus.urls import BASE_URL
from tests.helpers import wiki_html

INFOBOX = (
    '<div id="infobox" class="infobox"><div class="table-responsive"><table class="wiki_table">'
    '<tr><th colspan="2"><h2>Moonveil</h2></th></tr>{rows}</table></div></div>'
)


def soup_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def test_normalise_collapses_spaces_and_straightens_apostrophes():
    assert normalise("Ranni’s\xa0 \tquest\n\n\n\nend ") == "Ranni's quest\n\nend"


def test_breadcrumb_skips_the_hidden_editor_div():
    page = wiki_html("Moonveil", breadcrumb=["Equipment & Magic", "Weapons", "Katanas"])
    assert extract_breadcrumb(soup_of(page)) == ["Equipment & Magic", "Weapons", "Katanas"]


def test_title_strips_the_wiki_suffix():
    assert extract_title(soup_of(wiki_html("Moonveil"))) == "Moonveil"


def test_category_from_the_deepest_matching_crumb():
    assert infer_category(["World Information", "Locations", "Bosses"], "lore") == "boss"
    assert infer_category(["Equipment & Magic", "Weapons", "Katanas"], "lore") == "item"
    assert infer_category([], "quest") == "quest"


def test_image_skips_icons_and_small_images_and_makes_urls_absolute():
    rows = (
        '<tr><td colspan="2"><img src="/file/Elden-Ring/arrow-icon.png" width="200">'
        '<img src="/file/Elden-Ring/tiny.png" width="18">'
        '<img src="//static.example/moonveil.png" width="200"></td></tr>'
    )
    page = wiki_html("Moonveil", infobox=INFOBOX.format(rows=rows))
    assert extract_image_url(soup_of(page)) == "https://static.example/moonveil.png"

    rows = '<tr><td colspan="2"><img src="/file/Elden-Ring/moonveil.png" width="200"></td></tr>'
    page = wiki_html("Moonveil", infobox=INFOBOX.format(rows=rows))
    assert extract_image_url(soup_of(page)) == f"{BASE_URL}/file/Elden-Ring/moonveil.png"


def test_stats_read_the_lineleft_card():
    rows = (
        '<tr><td>Scaling <div class="lineleft"><a href="/Strength">Str</a>&nbsp;E<br>'
        '<a href="/Dexterity">Dex</a>&nbsp;D</div></td>'
        '<td>Requires <div class="lineleft"><a href="/Strength">Str</a>&nbsp;12<br>'
        '<a href="/Intelligence">Int</a>&nbsp;23</div></td></tr>'
        "<tr><td>FP Cost 7</td><td>Wgt. 6.5</td></tr>"
    )
    page = wiki_html("Moonveil", infobox=INFOBOX.format(rows=rows))
    assert extract_stats(soup_of(page)) == {
        "scaling": {"str": "E", "dex": "D"},
        "requires": {"str": 12, "int": 23},
        "fp_cost": 7,
        "weight": 6.5,
    }


def test_dialogue_from_tables_and_only_under_a_dialogue_heading():
    in_table = (
        "<table><tr><td><blockquote>Thou art a Tarnished, art thou not?</blockquote>"
        "</td></tr></table>"
    )
    loose = "<blockquote>Shall I give thee a reward befitting thy deed?</blockquote>"

    without = extract_dialogue(soup_of(wiki_html("Ranni", in_table + loose)))
    assert without == ["Thou art a Tarnished, art thou not?"]

    heading = "<h3>Ranni Dialogue</h3>"
    with_heading = extract_dialogue(soup_of(wiki_html("Ranni", heading + in_table + loose)))
    assert with_heading == [
        "Thou art a Tarnished, art thou not?",
        "Shall I give thee a reward befitting thy deed?",
    ]


def test_item_descriptions_from_italic_lineleft_without_links():
    body = (
        '<div class="lineleft"><em>A katana forged with a blade of glintstone, said to'
        " reflect the moon.</em></div>"
        '<div class="lineleft"><em>Str <a href="/Strength">12</a> and other stat card text'
        " that is long enough.</em></div>"
    )
    assert extract_item_descriptions(soup_of(wiki_html("Moonveil", body))) == [
        "A katana forged with a blade of glintstone, said to reflect the moon."
    ]


def test_doc_type_walkthrough_by_title_or_size():
    assert detect_doc_type("Walkthrough", [], 10) == "walkthrough"
    assert detect_doc_type("Game Progress Route", [], 10) == "walkthrough"
    assert detect_doc_type("Moonveil", ["Weapons"], 10) == "page"
    assert detect_doc_type("Stormveil Castle", ["Locations"], 60_000) == "walkthrough"


def test_infobox_reads_only_the_infobox_table():
    rows = "<tr><td>Type</td><td>Katana</td></tr><tr><td>Location</td><td>Caelid</td></tr>"
    body = (
        '<table class="wiki_table"><tr><td>Drop</td><td>Moonveil</td></tr></table>'
        '<table class="wiki_table"><tr><td>NG+</td><td>1.5x</td></tr></table>'
    )
    page = wiki_html("Moonveil", body, infobox=INFOBOX.format(rows=rows))
    assert extract_infobox(soup_of(page)) == {"Type": "Katana", "Location": "Caelid"}


def test_infobox_values_keep_word_boundaries():
    rows = (
        "<tr><td>Drops</td><td>480,000<br><a href='/Malenias+Great+Rune'>Malenia's Great Rune</a>"
        "<br><a href='/Remembrance'>Remembrance of the Rot Goddess</a></td></tr>"
        '<tr><td>Attack <div class="lineleft"><a href="/Phy">Phy</a>&nbsp;73<br>'
        '<a href="/Mag">Mag</a>&nbsp;87</div></td>'
        '<td>Guard <div class="lineleft">Phy&nbsp;31<br>Mag&nbsp;57</div></td></tr>'
    )
    page = wiki_html("Malenia", infobox=INFOBOX.format(rows=rows))
    assert extract_infobox(soup_of(page)) == {
        "Drops": "480,000 Malenia's Great Rune Remembrance of the Rot Goddess"
    }


def _piece_table(name: str, wgt: str) -> str:
    return (
        f'<table class="wiki_table"><tr><td><a href="/{name.replace(" ", "+")}">{name}</a></td>'
        f'<td><a href="/Phy">Phy</a> 5.1</td><td>Wgt. {wgt}</td></tr></table>'
    )


def test_set_page_records_each_piece_and_its_weight():
    """A set page has one table per piece; the old first-cell rule gave the set its
    helm's weight. Each piece is kept in order (the wiki's own spacing '6 .6' too)."""
    total = (
        '<table class="wiki_table"><tr><td><a href="/Phy">Phy</a></td>'
        "<td>Weight 28.1</td></tr></table>"
    )
    body = total + "".join(
        _piece_table(n, w)
        for n, w in [("Knight Helm", "5.1"), ("Knight Armor", "11.8"), ("Knight Greaves", "6 .6")]
    )
    stats = extract_stats(soup_of(wiki_html("Knight Set", body)))
    assert stats["pieces"] == [
        {"name": "Knight Helm", "weight": 5.1},
        {"name": "Knight Armor", "weight": 11.8},
        {"name": "Knight Greaves", "weight": 6.6},
    ]


def test_a_single_weight_card_records_no_pieces():
    body = _piece_table("Moonveil", "6.5")
    assert "pieces" not in extract_stats(soup_of(wiki_html("Moonveil", body)))
