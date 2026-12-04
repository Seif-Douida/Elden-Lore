"""The page record: one wiki page as a tree of sections holding typed blocks."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal


@dataclass(frozen=True)
class Table:
    caption: str  # caption or tab label, "" if none
    header: list[str]  # one label per column (multi-row headers joined top-down with " ")
    rows: list[list[str]]  # data rows, spans expanded


@dataclass
class Block:
    kind: Literal["paragraph", "list", "table", "quote"]
    text: str = ""  # paragraph / quote, may contain "\n"
    items: list[tuple[int, str]] = field(default_factory=list)  # list: (depth, text)
    table: Table | None = None
    links: list[str] = field(default_factory=list)  # normalised internal link targets

    @classmethod
    def from_dict(cls, d: dict) -> Block:
        table = d.get("table")
        return cls(
            kind=d["kind"],
            text=d.get("text", ""),
            items=[(int(depth), text) for depth, text in d.get("items", [])],
            table=Table(table["caption"], list(table["header"]), [list(r) for r in table["rows"]])
            if table
            else None,
            links=list(d.get("links", [])),
        )


@dataclass
class Section:
    path: list[str]  # cleaned heading path; [] = the intro
    blocks: list[Block]


@dataclass
class PageRecord:
    url: str
    title: str
    aliases: list[str]
    category: str
    doc_type: str
    breadcrumb: list[str]
    image_url: str | None
    infobox: dict[str, str]
    stats: dict
    dialogue: list[str]
    item_descriptions: list[str]
    sections: list[Section]  # sections[0] is the intro (path == [])

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> PageRecord:
        sections = [
            Section(list(s["path"]), [Block.from_dict(b) for b in s["blocks"]])
            for s in d["sections"]
        ]
        return cls(
            url=d["url"],
            title=d["title"],
            aliases=list(d["aliases"]),
            category=d["category"],
            doc_type=d["doc_type"],
            breadcrumb=list(d["breadcrumb"]),
            image_url=d.get("image_url"),
            infobox=dict(d["infobox"]),
            stats=dict(d["stats"]),
            dialogue=list(d["dialogue"]),
            item_descriptions=list(d["item_descriptions"]),
            sections=sections,
        )
