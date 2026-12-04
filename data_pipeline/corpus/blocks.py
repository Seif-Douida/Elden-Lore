"""Block text: the lines a block contributes to a chunk ("atoms", the packer's units)."""

from __future__ import annotations

from dataclasses import dataclass

from corpus.model import Block

EMPTY_CELLS = frozenset({"", "-", "–", "—"})


@dataclass(frozen=True)
class Atom:
    text: str
    table_caption: str = ""  # repeated before the first row of this table in every piece
    table_id: int = -1  # which table a row belongs to (-1: not a table row)


def render_row(header: list[str], row: list[str]) -> str:
    """`Header: value; Header: value`. Empty cells are skipped; a cell without a header label
    stands alone, except that an unlabelled 2-cell row reads as `key: value`."""
    cells = [(h, v) for h, v in zip(header, row, strict=False) if v not in EMPTY_CELLS]
    cells += [("", v) for v in row[len(header) :] if v not in EMPTY_CELLS]
    if len(cells) == 2 and not cells[0][0] and not cells[1][0]:
        return f"{cells[0][1]}: {cells[1][1]}"
    return "; ".join(f"{h}: {v}" if h else v for h, v in cells)


def render_block(block: Block, table_id: int) -> list[Atom]:
    if block.kind == "list":
        return [Atom("  " * depth + "- " + text) for depth, text in block.items]
    if block.kind == "table" and block.table is not None:
        table = block.table
        rendered = (render_row(table.header, row) for row in table.rows)
        return [Atom(text, table.caption, table_id) for text in rendered if text]
    return [Atom(block.text)] if block.text else []
