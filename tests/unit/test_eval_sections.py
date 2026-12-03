"""Units (eval/sections.py): sections with identical text collapse into one graded unit."""

import hashlib

from eval.sections import build_units, committed_sha256


def row(url, heading, raw_text, title=None, breadcrumb=None):
    return {
        "url": f"https://wiki/{url}",
        "title": title or url,
        "section_heading": heading,
        "raw_text": raw_text,
        "breadcrumb": breadcrumb or [],
    }


def test_identical_sections_on_two_pages_are_one_unit():
    units = build_units(
        [
            row("Malenia", "Drops", "Remembrance of the Rot Goddess."),
            row("Haligtree", "Drops", "Remembrance of the Rot Goddess."),
            row("Malenia", "Lore", "Blade of Miquella."),
        ]
    )
    a = units.unit_of("https://wiki/Malenia", "Drops")
    assert a == units.unit_of("https://wiki/Haligtree", "Drops")
    assert a != units.unit_of("https://wiki/Malenia", "Lore")
    assert len(units) == 2
    assert units[a].sections == [
        ("https://wiki/Malenia", "Drops"),
        ("https://wiki/Haligtree", "Drops"),
    ]
    assert units[a].title == "Malenia"  # the first section seen represents the unit


def test_a_sections_text_is_its_chunks_in_file_order_with_whitespace_collapsed():
    units = build_units(
        [
            row("Godrick", "Strategy", "Phase one:  dodge\nleft."),
            row("Godrick", "Notes", "Other."),
            row("Godrick", "Strategy", "Phase two: fire."),
        ]
    )
    uid = units.unit_of("https://wiki/Godrick", "Strategy")
    assert units[uid].text == "Phase one: dodge left. Phase two: fire."


def test_the_unit_id_is_a_hash_of_the_text():
    a = build_units([row("A", "X", "same text")])
    b = build_units([row("B", "Y", "same  text")])
    assert a.unit_of("https://wiki/A", "X") == b.unit_of("https://wiki/B", "Y")


def test_empty_sections_do_not_collapse_together():
    units = build_units([row("A", "Gallery", ""), row("B", "Gallery", "")])
    assert units.unit_of("https://wiki/A", "Gallery") != units.unit_of("https://wiki/B", "Gallery")


def test_an_unknown_section_has_no_unit():
    assert build_units([row("A", "X", "t")]).unit_of("https://wiki/Z", "X") is None


def test_committed_sha256_is_the_lf_form_git_stores(tmp_path):
    # A Windows checkout (autocrlf) and Python's text mode write CRLF; git stores LF. The
    # hash in a committed manifest must match the file a Linux checkout gets.
    lf, crlf = tmp_path / "lf.json", tmp_path / "crlf.json"
    lf.write_bytes(b'{\n  "a": 1\n}\n')
    crlf.write_bytes(b'{\r\n  "a": 1\r\n}\r\n')
    expected = hashlib.sha256(b'{\n  "a": 1\n}\n').hexdigest()
    assert committed_sha256(lf) == committed_sha256(crlf) == expected
    assert committed_sha256(tmp_path / "missing.json") is None
