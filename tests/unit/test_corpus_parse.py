"""Parse: cached wiki HTML -> PageRecord (section tree of typed blocks)."""

from __future__ import annotations

from corpus.inventory import PageEntry
from corpus.model import Block, PageRecord, Table
from corpus.parse import clean_heading, parse_page
from tests.helpers import WIKI, wiki_html, wiki_url


def parse(body: str, title: str = "Moonveil", hint: str = "lore", **kw) -> PageRecord:
    url = wiki_url(title)
    entry = PageEntry(url=url, file="f.html", aliases=[], category_hint=hint, conflict=False)
    return parse_page(wiki_html(title, body, **kw), entry)


def paths(page: PageRecord) -> list[list[str]]:
    return [s.path for s in page.sections]


def texts(blocks: list[Block]) -> list[str]:
    out = []
    for b in blocks:
        if b.kind == "list":
            out.extend(t for _, t in b.items)
        elif b.kind == "table":
            out.extend(c for row in b.table.rows for c in row)
        else:
            out.append(b.text)
    return out


def tables(page: PageRecord) -> list[Table]:
    return [b.table for s in page.sections for b in s.blocks if b.kind == "table"]


def tabs(*tabs: tuple[str, str]) -> str:
    titles = "".join(
        f'<div class="tabtitle {i}-tab"><img src="x.png"></div>' for i in range(len(tabs))
    )
    contents = "".join(
        f'<div class="tabcontent {i}-tab"><h3>{caption}</h3>{inner}</div>'
        for i, (caption, inner) in enumerate(tabs)
    )
    return f"<div>{titles}<p></p>{contents}</div>"


def one_row_table(value: str) -> str:
    return f"<table><tr><th>Name</th></tr><tr><td>{value}</td></tr></table>"


# ── headings ──────────────────────────────────────────────────────────────────


def test_heading_path_follows_levels():
    page = parse(
        "<p>intro</p><h2>A</h2><p>a</p><h3>B</h3><p>b</p><h4>C</h4><p>c</p>"
        "<h3>D</h3><p>d</p><h2>E</h2><p>e</p>"
    )
    assert paths(page) == [[], ["A"], ["A", "B"], ["A", "B", "C"], ["A", "D"], ["E"]]
    assert [texts(s.blocks) for s in page.sections] == [
        ["intro"],
        ["a"],
        ["b"],
        ["c"],
        ["d"],
        ["e"],
    ]


def test_headings_inside_layout_divs_still_open_sections():
    page = parse(
        '<h3>Poise</h3><div class="row"><div class="col"><h4>One-Handed</h4>'
        "<ul><li>R1</li></ul></div></div>"
    )
    assert paths(page) == [[], ["Poise"], ["Poise", "One-Handed"]]


def test_empty_or_title_heading_opens_no_section():
    page = parse(
        "<h3>Location</h3><p>a</p><h3>Ranni the Witch</h3><p>b</p><h3> </h3><p>c</p>"
        "<h3>Elden Ring</h3><p>d</p>",
        title="Ranni the Witch",
    )
    assert paths(page) == [[], ["Location"]]
    assert texts(page.sections[1].blocks) == ["a", "b", "c", "d"]


def test_clean_heading_strips_the_title_and_returns_empty_for_nothing_left():
    assert clean_heading("Elden Ring Milady Notes & Tips", "Milady") == "Notes & Tips"
    assert clean_heading("Milady: Location", "Milady") == "Location"
    assert clean_heading("Milady", "Milady") == ""
    assert clean_heading("Where to Find Milady", "Milady") == "Where to Find Milady"


def test_repeated_heading_opens_a_new_numbered_section():
    page = parse(
        "<h3>Notes</h3><p>1</p><h3>Notes</h3><p>2</p><h3>Notes</h3><p>3</p>"
        "<h2>Quest</h2><h3>Step</h3><p>4</p><h2>Quest</h2><h3>Step</h3><p>5</p>"
    )
    assert paths(page) == [
        [],
        ["Notes"],
        ["Notes (2)"],
        ["Notes (3)"],
        ["Quest"],
        ["Quest", "Step"],
        ["Quest (2)"],
        ["Quest (2)", "Step"],
    ]


# ── tabs and upgrade tables ───────────────────────────────────────────────────


def test_tab_headings_open_sections_and_label_their_tables():
    # Walkthroughs and hubs keep whole sections in tabs (maintainer's call 2026-12-04):
    # a tab's heading opens a section like any heading and still captions that tab's tables.
    body = (
        "<h2>Walkthrough</h2><p>x</p>"
        + tabs(
            ("Moonveil Table A", "<p>tab text</p>" + one_row_table("a")),
            ("Moonveil Table B", one_row_table("b")),
        )
        + "<h2>After</h2><p>y</p>"
    )
    page = parse(body)
    assert paths(page) == [
        [],
        ["Walkthrough"],
        ["Walkthrough", "Table A"],
        ["Walkthrough", "Table B"],
        ["After"],
    ]
    assert [texts(s.blocks) for s in page.sections[1:]] == [["x"], ["tab text", "a"], ["b"], ["y"]]
    assert [t.caption for t in tables(page)] == ["Table A", "Table B"]


def test_upgrade_tabs_keep_max_and_standard_only():
    body = "<h3>Upgrades</h3>" + tabs(
        ("Longsword Max Upgrades", one_row_table("Std+25")),
        ("Longsword standard Upgrades", one_row_table("Standard +0")),
        ("Longsword Heavy Upgrades", one_row_table("Heavy +0")),
        ("Longsword Keen Upgrades", one_row_table("Keen +0")),
    )
    page = parse(body, title="Longsword")
    assert [t.caption for t in tables(page)] == ["Max Upgrades", "standard Upgrades"]
    assert [t.rows for t in tables(page)] == [[["Std+25"]], [["Standard +0"]]]


def test_single_upgrade_table_is_kept_whole():
    rows = "".join(f"<tr><td>Standard +{i}</td><td>{73 + i}</td></tr>" for i in range(11))
    page = parse(f"<h3>Upgrades</h3><table><tr><th>Name</th><th>Phy</th></tr>{rows}</table>")
    assert len(tables(page)[0].rows) == 11


def test_hub_tabs_without_a_max_upgrades_tab_are_all_kept():
    body = tabs(
        ("Elden Ring Katanas Base Values", one_row_table("Moonveil")),
        ("Elden Ring Katanas Max Heavy Upgrades", one_row_table("Moonveil Heavy")),
        ("Elden Ring Katanas Max Keen Upgrades", one_row_table("Moonveil Keen")),
    )
    page = parse(body, title="Katanas")
    assert [t.caption for t in tables(page)] == [
        "Base Values",
        "Max Heavy Upgrades",
        "Max Keen Upgrades",
    ]


# ── tables ────────────────────────────────────────────────────────────────────


def test_table_header_rows_and_spans():
    page = parse(
        "<table>"
        '<tr><td></td><th colspan="2">Attack Power</th><th rowspan="2">Wgt.</th></tr>'
        "<tr><th>Name</th><th>Phy</th><th>Mag</th></tr>"
        "<tr><th>Std+25</th><td>269</td><td>-</td><td>6</td></tr>"
        "</table>"
        "<table><tr><th>Region</th><th>Item</th></tr>"
        '<tr><td rowspan="2">Limgrave</td><td>a</td></tr><tr><td>b</td></tr></table>'
    )
    first, second = tables(page)
    assert first.header == ["Name", "Attack Power Phy", "Attack Power Mag", "Wgt."]
    assert first.rows == [["Std+25", "269", "-", "6"]]
    assert second.rows == [["Limgrave", "a"], ["Limgrave", "b"]]


def test_irregular_tables_keep_every_cell():
    page = parse(
        "<table><tr><th>A</th><th>B</th></tr>"
        "<tr><td>short</td></tr>"
        "<tr><td>x</td><td>y</td><td>z</td></tr>"
        '<tr><td colspan="2">wide</td></tr>'
        "<tr><td>outer</td><td><table><tr><td>inner</td></tr></table></td></tr>"
        "</table>"
    )
    outer, inner = tables(page)
    assert outer.header == ["A", "B", "Column 3"]
    assert outer.rows == [
        ["short", "", ""],
        ["x", "y", "z"],
        ["wide", "", ""],
        ["outer", "", ""],
    ]
    assert inner.rows == [["inner"]]


# ── lists, line breaks, short text ────────────────────────────────────────────


def test_nested_lists_keep_depth():
    page = parse("<ul><li>a<ul><li>b<ul><li>c</li></ul></li></ul></li><li>d</li></ul>")
    [block] = page.sections[0].blocks
    assert block.items == [(0, "a"), (1, "b"), (2, "c"), (0, "d")]


def test_br_becomes_newline():
    page = parse("<p>line one<br>line two</p>")
    assert page.sections[0].blocks[0].text == "line one\nline two"


def test_short_text_is_kept():
    page = parse("<p>+25</p><ul><li>S</li></ul>" + one_row_table("12.5"))
    assert texts(page.sections[0].blocks) == ["+25", "S", "12.5"]


def test_inline_tags_join_without_extra_spaces():
    page = parse("<p>Found in <a href='/Caelid'>Caelid</a>. Drops <b>Ranni</b>'s ring.</p>")
    assert page.sections[0].blocks[0].text == "Found in Caelid. Drops Ranni's ring."


# ── noise ─────────────────────────────────────────────────────────────────────


def test_noise_selectors_removed():
    page = parse(
        '<div class="wiki-commentslist">c</div><div class="toc">toc</div>'
        '<div class="youtube">v</div><div class="embed-responsive">v</div>'
        "<script>x</script><p>keep</p>"
    )
    assert texts(page.sections[0].blocks) == ["keep"]


def test_diamond_nav_list_dropped():
    page = parse(
        "<p>Axes ♦ Bows ♦ Claws ♦ Daggers</p><ul><li>Axes ♦ Bows ♦ Claws</li><li>real</li></ul>"
    )
    assert texts(page.sections[0].blocks) == ["real"]


def test_category_nav_list_dropped():
    page = parse(
        "<ul><li>Axes</li><li>Bows</li><li>Claws</li><li>Daggers</li></ul>"
        "<ul><li>Moonveil</li><li>Uchigatana</li><li>Nagakiba</li><li>Rivers of Blood</li></ul>"
    )
    assert texts(page.sections[0].blocks) == [
        "Moonveil",
        "Uchigatana",
        "Nagakiba",
        "Rivers of Blood",
    ]


def test_trailing_group_nav_table_dropped():
    nav = (
        '<table class="wiki_table"><tr><td>'
        '<a href="/Straight+Swords">Elden Ring Straight Swords</a>'
        '</td></tr><tr><td><a href="/Broadsword">Broadsword</a> ♦ <a href="/Cane+Sword">Cane Sword'
        "</a></td></tr></table>"
    )
    kept = (
        "<table><tr><td>Elden Ring Bosses</td><td>x</td></tr><tr><td>a</td><td>b</td></tr></table>"
    )
    page = parse("<p>body</p>" + kept + nav)
    assert [t.rows[0][0] for t in tables(page)] == ["Elden Ring Bosses"]


def test_infobox_not_in_body():
    infobox = (
        '<div id="infobox" class="infobox"><table class="wiki_table">'
        '<tr><th colspan="2"><h2>Moonveil</h2></th></tr>'
        "<tr><td>Type</td><td>Katana</td></tr></table></div>"
    )
    page = parse("<p>body</p>", infobox=infobox)
    assert paths(page) == [[]]
    assert texts(page.sections[0].blocks) == ["body"]
    assert page.infobox == {"Type": "Katana"}


def test_body_quote_equal_to_dialogue_or_description_dropped():
    desc = "A katana forged with a blade of glintstone, said to reflect the moon."
    line = "Thou art a Tarnished, art thou not? Then listen well."
    # (on a page with a Dialogue heading every loose blockquote counts as dialogue: moved rule)
    page = parse(
        f'<div class="lineleft"><em>{desc}</em></div>'
        f"<h3>Encounter</h3><table><tr><td><blockquote>{line}</blockquote></td></tr></table>"
        "<h3>Notes</h3><blockquote>A plain quote that is neither of those.</blockquote>"
    )
    assert page.item_descriptions == [desc]
    assert page.dialogue == [line]
    body = [b for s in page.sections for b in s.blocks]
    assert [(b.kind, b.text) for b in body] == [
        ("quote", "A plain quote that is neither of those.")
    ]


# ── links, unicode, whole pages ───────────────────────────────────────────────


def test_block_links_are_normalised_internal_targets():
    page = parse(
        '<p><a href="/Ranni%27s+Quest">q</a> <a href="//eldenring.wiki.fextralife.com/Moonveil#x">'
        'm</a> <a href="https://example.com/x">e</a> <a href="/file/Elden-Ring/a.png">i</a> '
        '<a href="/Moonveil">again</a></p>'
    )
    assert page.sections[0].blocks[0].links == [f"{WIKI}/Ranni's+Quest", f"{WIKI}/Moonveil"]


def test_page_with_only_tables_parses_into_sections():
    page = parse(
        "<h3>Katanas</h3>"
        + one_row_table("Moonveil")
        + "<h3>DLC</h3>"
        + one_row_table("Star-Lined")
    )
    assert paths(page) == [[], ["Katanas"], ["DLC"]]
    assert page.sections[0].blocks == []
    assert [texts(s.blocks) for s in page.sections[1:]] == [["Moonveil"], ["Star-Lined"]]


def test_text_normalises_nbsp_and_curly_apostrophes():
    page = parse(
        "<h3>Ranni’s\xa0Quest</h3><p>Ranni’s&nbsp;tower ‘rises’</p>",
        title="Ranni’s Rise",
    )
    assert page.title == "Ranni's Rise"
    assert paths(page) == [[], ["Ranni's Quest"]]
    assert page.sections[1].blocks[0].text == "Ranni's tower 'rises'"


def test_category_and_doc_type():
    boss = parse(
        "<p>x</p>", title="Malenia", hint="lore", breadcrumb=["World Information", "Bosses"]
    )
    assert (boss.category, boss.doc_type, boss.breadcrumb) == (
        "boss",
        "page",
        ["World Information", "Bosses"],
    )
    assert parse("<p>x</p>", hint="item").category == "item"
    assert parse("<p>x</p>", title="Walkthrough").doc_type == "walkthrough"


def test_page_record_round_trips_through_dict():
    page = parse(
        "<p>intro</p><h3>A</h3><ul><li>a<ul><li>b</li></ul></li></ul>" + one_row_table("x"),
        breadcrumb=["Equipment & Magic", "Weapons"],
    )
    assert PageRecord.from_dict(page.to_dict()) == page


def test_description_under_its_own_heading_stays_in_the_section():
    desc = "Ring depicting a leaden full moon. Symbolic of a cold oath sworn long ago."
    page = parse(
        "<h3>Lore Items Related to Ranni</h3><h4>Dark Moon Ring</h4>"
        f'<div class="lineleft"><em>{desc}</em></div>',
        title="Ranni the Witch",
    )
    assert texts(page.sections[2].blocks) == [desc]
    assert page.item_descriptions == []


def test_clean_heading_ignores_punctuation_in_the_title():
    title = "Malenia Blade of Miquella"
    assert clean_heading("Malenia, Blade of Miquella Boss Info", title) == "Boss Info"
    assert clean_heading("Elden Ring Malenia, Blade of Miquella Table of Content", title) == (
        "Table of Content"
    )
    assert clean_heading("Ranni's Quest", "Ranni") == "Ranni's Quest"


def test_in_page_table_of_contents_list_dropped():
    page = parse(
        '<ul><ul><li><a href="#overview">Boss Overview</a></li><li><a href="#lore">Lore</a></li>'
        "</ul></ul><ul><li><a href='#x'>Jump</a> then read on</li></ul>"
    )
    assert texts(page.sections[0].blocks) == ["Jump then read on"]


def test_headings_named_like_the_synthetic_chunks_are_numbered():
    # Overview / Stats / Dialogue / Item Description label chunks built outside the body; the
    # eval keys a section by (url, section_heading), so a body section can't share the label.
    page = parse(
        "<h3>Overview</h3><p>a</p><h3>Dialogue</h3><p>b</p><h3>Boss</h3><h4>Dialogue</h4><p>c</p>"
    )
    assert paths(page) == [[], ["Overview (2)"], ["Dialogue (2)"], ["Boss"], ["Boss", "Dialogue"]]
