"""Block text and section packing (data_pipeline/corpus/blocks.py, pack.py).

Token counting is stubbed with a whitespace word count, as the old chunker tests did:
the packing logic is under test, not the bge tokenizer.
"""

from __future__ import annotations

from corpus.blocks import Atom, render_block
from corpus.model import Block, Table
from corpus.pack import pack


def words(text: str) -> int:
    return len(text.split())


def sentence(n: int, tag: str) -> str:
    return " ".join(f"{tag}{i}" for i in range(n - 1)) + f" {tag}end."


PREFIX = "w1 w2 w3 w4"


def test_section_that_fits_is_one_piece():
    atoms = [Atom("one two three"), Atom("four five")]
    assert pack(PREFIX, atoms, words, budget=20) == ["one two three\nfour five"]


def test_long_section_splits_into_fewest_balanced_pieces_without_overlap():
    atoms = [Atom(sentence(30, f"a{i}x")) for i in range(10)]
    pieces = pack(PREFIX, atoms, words, budget=130)
    assert len(pieces) == 3
    assert "\n".join(pieces) == "\n".join(a.text for a in atoms)
    sizes = [len(p.split("\n")) for p in pieces]
    assert max(sizes) - min(sizes) <= 1
    assert all(words(PREFIX + "\n" + p) <= 130 for p in pieces)


def test_table_rows_split_between_rows_and_repeat_the_caption():
    table = Table(
        "Max Upgrades", ["Name", "Phy"], [[f"Std+{i}", sentence(18, f"r{i}v")] for i in range(6)]
    )
    atoms = render_block(Block("table", table=table), table_id=0)
    pieces = pack(PREFIX, atoms, words, budget=60)
    assert len(pieces) > 1
    assert all(p.split("\n")[0] == "Max Upgrades" for p in pieces)
    rows = [line for p in pieces for line in p.split("\n")[1:]]
    assert rows == [a.text for a in atoms]


def test_oversize_paragraph_splits_at_sentences():
    text = " ".join(sentence(20, f"s{i}w") for i in range(5))
    pieces = pack(PREFIX, [Atom(text)], words, budget=50)
    assert all(p.endswith(".") for p in pieces)
    assert all(words(PREFIX + "\n" + p) <= 50 for p in pieces)
    assert " ".join(pieces) == text


def test_short_atom_before_an_oversize_one_shares_its_piece():
    # Real case (Carian Royal Family, Dialogue): a short quote, then one entry over the budget.
    # Greedy pieces of the entry filled the budget, so the quote was left as a piece of its own.
    entry = " ".join(sentence(11, f"s{i}w") for i in range(10))
    pieces = pack(PREFIX, [Atom("A short quote - Iji"), Atom(entry)], words, budget=50)
    assert pieces[0].startswith("A short quote - Iji\n")
    assert all(len(p) >= 80 for p in pieces)
    assert all(words(PREFIX + "\n" + p) <= 50 for p in pieces)


def test_short_piece_joins_a_neighbour_with_room():
    sizes = [2, 14, 32, 14, 38]  # the balanced cuts leave the second 14-word atom alone
    atoms = [Atom(sentence(n, f"a{i}x")) for i, n in enumerate(sizes)]
    pieces = pack(PREFIX, atoms, words, budget=50)
    assert all(len(p) >= 80 for p in pieces)
    assert all(words(PREFIX + "\n" + p) <= 50 for p in pieces)
    assert "\n".join(pieces) == "\n".join(a.text for a in atoms)


def test_oversize_block_without_punctuation_splits_at_words():
    text = " ".join(f"w{i}" for i in range(300))
    pieces = pack(PREFIX, [Atom(text)], words, budget=100)
    assert all(words(PREFIX + "\n" + p) <= 100 for p in pieces)
    assert " ".join(pieces).split() == text.split()


def test_rows_render_as_header_value_pairs():
    table = Table("Max Upgrades", ["Name", "Phy"], [["Std+25", "269"]])
    assert render_block(Block("table", table=table), table_id=3) == [
        Atom("Name: Std+25; Phy: 269", "Max Upgrades", 3)
    ]


def test_empty_cells_are_skipped():
    table = Table("", ["Name", "Mag", "Fire", "Phy"], [["Std+25", "", "-", "269"]])
    [atom] = render_block(Block("table", table=table), table_id=0)
    assert atom.text == "Name: Std+25; Phy: 269"


def test_headerless_cells_render_alone_and_key_value_rows_pair_up():
    rows = Table("", ["", "NG", "NG+"], [["HP", "33,250", "33,749"]])
    assert render_block(Block("table", table=rows), 0)[0].text == "HP; NG: 33,250; NG+: 33,749"
    pairs = Table("", ["", ""], [["Location", "Caelid"]])
    assert render_block(Block("table", table=pairs), 0)[0].text == "Location: Caelid"


def test_list_items_render_with_depth():
    block = Block("list", items=[(0, "a"), (1, "b"), (2, "c")])
    assert [a.text for a in render_block(block, table_id=-1)] == ["- a", "  - b", "    - c"]


def test_paragraph_and_quote_are_one_atom_each():
    assert render_block(Block("paragraph", text="line one\nline two"), -1) == [
        Atom("line one\nline two")
    ]
    assert render_block(Block("quote", text="Heed my words."), -1) == [Atom("Heed my words.")]
