"""Page chunks: every section becomes one chunk, or the fewest balanced pieces that fit.

Order on a page: Stats (from the stat card), Overview (intro + infobox facts; with neither,
the title and breadcrumb), the body sections in document order, Dialogue, Item Description.
A chunk's id hashes its page URL, section heading and text, so it never depends on position.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field

from corpus.blocks import Atom, render_block
from corpus.model import PageRecord
from corpus.pack import pack
from corpus.parse import SECTION_SEP
from corpus.tokens import MAX_EMBED_TOKENS

# Literal template placeholders left in the wiki markup (moved from the old chunker).
_PLACEHOLDER_RE = re.compile(r"\[\s*other\s+\w+\s+go\s+here\s*\]", re.I)
# A whole line that is a page-template placeholder: "Other notes and player tips go here.",
# "[overall map goes here]", "[Elden Ring Map here]". Checked against every such line of the
# first real build (97 distinct, all placeholders); a real line ending in one is kept.
_PLACEHOLDER_LINE_RE = re.compile(
    r"[\[(]?[\w &',/.()-]{0,60}?\s+go(?:es)?\s+here\W{0,4}|\[[^\[\]]{0,40}\bhere\]\W?", re.I
)


def _is_placeholder(text: str) -> bool:
    line = re.sub(r"^\s*-\s*", "", text).strip()
    return bool(_PLACEHOLDER_RE.search(text) or _PLACEHOLDER_LINE_RE.fullmatch(line))


@dataclass
class Chunk:
    chunk_id: str
    text: str  # context prefix + content (this is embedded)
    raw_text: str  # content only (for display + dedup)
    url: str
    title: str
    category: str
    doc_type: str  # page | walkthrough
    breadcrumb: list[str]
    section_heading: str
    chunk_type: str  # body | dialogue | item_desc
    entities: list[str]
    image_url: str | None
    source_type: str = "wiki"
    facets: dict = field(default_factory=dict)  # flat, filterable (on every chunk)
    stats: dict = field(default_factory=dict)  # full stat card (Stats chunk only)

    def to_dict(self) -> dict:
        return asdict(self)


def section_label(path: list[str]) -> str:
    return SECTION_SEP.join(path) if path else "Overview"


def build_prefix(breadcrumb: list[str], title: str, section: str) -> str:
    """
    [World Information / Locations / Caelid · Bosses]
    The breadcrumb is the parent path; the page title is appended so the full
    location of the content is encoded. Section appended when meaningful.
    (Moved verbatim from the old chunker.)
    """
    full_path = list(breadcrumb) + [title]
    context = " / ".join(p for p in full_path if p)
    if section and section.lower() not in ("overview", title.lower()):
        context += f" · {section}"
    return f"[{context}]"


def stats_text(stats: dict) -> str:
    """One readable block for a stat card, so the (otherwise payload-only) numbers
    are embedded + retrievable. (Moved verbatim from the old chunker.)"""

    def _kv(d: dict) -> str:
        return ", ".join(f"{k.title()} {v}" for k, v in d.items())

    parts: list[str] = []
    if stats.get("attack"):
        parts.append("Attack — " + _kv(stats["attack"]))
    if stats.get("scaling"):
        parts.append("Scaling — " + _kv(stats["scaling"]))
    if stats.get("requires"):
        parts.append("Requires — " + _kv(stats["requires"]))
    for k, lab in (("weight", "Weight"), ("fp_cost", "FP Cost"), ("slots", "Slots")):
        if stats.get(k) is not None:
            parts.append(f"{lab} {stats[k]}")
    if stats.get("weak_to"):
        parts.append("Weak to " + ", ".join(stats["weak_to"]))
    if stats.get("strong_vs"):
        parts.append("Strong vs " + ", ".join(stats["strong_vs"]))
    return ". ".join(parts)


def make_chunk_id(url: str, section: str, raw_text: str) -> str:
    return hashlib.sha1(f"{url}\x00{section}\x00{raw_text}".encode()).hexdigest()[:16]


def _section_atoms(blocks, next_table_id: Callable[[], int]) -> list[Atom]:
    atoms: list[Atom] = []
    seen: set[tuple[Atom, ...]] = set()
    for block in blocks:
        rendered = render_block(block, next_table_id() if block.kind == "table" else -1)
        rendered = [a for a in rendered if not _is_placeholder(a.text)]
        key = tuple(Atom(a.text, a.table_caption) for a in rendered)
        if rendered and key not in seen:  # the HTML repeats some blocks verbatim
            seen.add(key)
            atoms.extend(rendered)
    return atoms


def chunk_page(
    page: PageRecord,
    tag: Callable[[str, str, str], list[str]],
    facets: dict,
    count_tokens: Callable[[str], int],
    budget: int = MAX_EMBED_TOKENS,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    seen_raw: set[str] = set()
    table_ids = iter(range(1_000_000))

    def emit(section: str, atoms: list[Atom], chunk_type: str, stats: dict | None = None) -> None:
        prefix = build_prefix(page.breadcrumb, page.title, section)
        for raw in pack(prefix, atoms, count_tokens, budget):
            if raw in seen_raw:
                continue
            seen_raw.add(raw)
            chunks.append(
                Chunk(
                    chunk_id=make_chunk_id(page.url, section, raw),
                    text=f"{prefix}\n{raw}",
                    raw_text=raw,
                    url=page.url,
                    title=page.title,
                    category=page.category,
                    doc_type=page.doc_type,
                    breadcrumb=list(page.breadcrumb),
                    section_heading=section,
                    chunk_type=chunk_type,
                    entities=tag(raw, page.url, section),
                    image_url=page.image_url,
                    facets=dict(facets),
                    stats=dict(stats or {}),
                )
            )

    def next_table_id() -> int:
        return next(table_ids)

    st = stats_text(page.stats)
    if st:
        emit("Stats", [Atom(st)], "body", stats=page.stats)

    intro = page.sections[0].blocks if page.sections and not page.sections[0].path else []
    overview = _section_atoms(intro, next_table_id)
    overview += [Atom(f"{k}: {v}") for k, v in page.infobox.items()]
    if not overview:
        overview = [Atom(page.title)]
        if page.breadcrumb:
            overview.append(Atom(" / ".join(page.breadcrumb)))
    emit("Overview", overview, "body")

    for section in page.sections:
        if section.path:
            emit(section_label(section.path), _section_atoms(section.blocks, next_table_id), "body")

    dialogue = [Atom(line) for line in page.dialogue if not _is_placeholder(line)]
    if dialogue:
        emit("Dialogue", dialogue, "dialogue")
    descriptions = [Atom(d) for d in page.item_descriptions if not _is_placeholder(d)]
    if descriptions:
        emit("Item Description", descriptions, "item_desc")
    return chunks
