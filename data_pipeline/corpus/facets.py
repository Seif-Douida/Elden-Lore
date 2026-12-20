"""Facets (flat, filterable, on every chunk of a page) and the DLC flag.

The DLC flag takes the strongest evidence in the cache, first true wins:
  1. the page is linked from a list or table in the content sections of the DLC hub, the
     "Shadow of the Erdtree" page (DLC_HUB_SECTIONS; its other sections link base-game pages, e.g.
     "How to access ..." links Radahn and Mohg). Tables captioned "Shadow of the Erdtree ..." on
     the class pages do not count: they hold the post-DLC values of the whole class, base weapons
     included;
  2. a breadcrumb segment names a DLC region;
  3. today's keyword rule: a DLC phrase in the first 2,000 characters of the page text.
"""

from __future__ import annotations

from dataclasses import replace

from corpus.model import PageRecord
from corpus.urls import BASE_URL

# Weapon-type breadcrumb leaves carry wiki-side typos/variants that fragment
# enumeration ("Glintstone Staffs" vs "Glinstone Staves"). Canonicalize them. (moved)
_WEAPON_TYPE_CANON = {
    "glinstone staves": "Glintstone Staffs",
    "glintstone staves": "Glintstone Staffs",
    "ballistas": "Ballistae",
}

DLC_MARKERS = ("shadow of the erdtree", "realm of shadow", "land of shadow")
DLC_LEAD_CHARS = 2_000
DLC_HUB_URLS = frozenset({f"{BASE_URL}/Shadow+of+the+Erdtree"})
# The hub's top-level sections that list DLC content (read from the cached page).
DLC_HUB_SECTIONS = frozenset({"Bosses", "Weapons", "Armor and Armor Sets", "Spells", "Locations"})

# The Shadow of the Erdtree regions that appear as breadcrumb segments in the June 2026 cache
# (every page under them is DLC; the other DLC regions have no crumb of their own there).
DLC_REGION_CRUMBS = frozenset(
    {"Abyss", "Gravesite Plain", "Rauh Ruins", "Scadu Altus", "Southern Shore"}
)


def _canon_weapon_type(leaf: str) -> str:
    return _WEAPON_TYPE_CANON.get(leaf.lower().strip(), leaf)


def compute_facets(page: PageRecord, dlc: bool) -> dict:
    """Flat, filterable facets attached to EVERY chunk of a page (today's keys and types)."""
    stats = page.stats or {}
    f: dict = {"dlc": dlc, "subject": page.title}
    bc = page.breadcrumb
    if "Weapons" in bc and len(bc) >= 3:
        f["weapon_type"] = _canon_weapon_type(bc[-1])
    for attr in ("str", "dex", "int", "fai", "arc"):
        g = stats.get("scaling", {}).get(attr)
        if g:
            f[f"scaling_{attr}"] = g
    if isinstance(stats.get("weight"), (int, float)):
        f["weight"] = stats["weight"]
    if isinstance(stats.get("fp_cost"), int):
        f["fp_cost"] = stats["fp_cost"]
    if stats.get("weak_to"):
        f["weak_to"] = stats["weak_to"]
    return f


ARMOR_SLOTS = frozenset({"Helms", "Chest Armor", "Gauntlets", "Leg Armor"})


def _is_armor_set(page: PageRecord) -> bool:
    return page.title.endswith(" Set") and "Armor" in page.breadcrumb


def set_weights(pages: list[PageRecord]) -> dict[str, float]:
    """url → full weight of each armor set: its pieces, summed. A page listing more pieces
    than ARMOR_SLOTS also lists variants (e.g. Guardian Garb (Full Bloom)): then only the first
    piece of each slot counts (the slot is the piece page's breadcrumb leaf; a piece without a
    page is its own slot). Up to four pieces all count, whatever their breadcrumbs say (the
    wiki files Omenkiller Robe under Helms). Only 4 of the 159 set pages carry a total; the
    others used to get their first piece's weight."""
    slot_of = {
        p.title: p.breadcrumb[-1] for p in pages if p.breadcrumb and p.breadcrumb[-1] in ARMOR_SLOTS
    }
    out: dict[str, float] = {}
    for page in pages:
        pieces = (page.stats or {}).get("pieces")
        if not pieces or not _is_armor_set(page):
            continue
        if len(pieces) <= len(ARMOR_SLOTS):
            out[page.url] = round(sum(piece["weight"] for piece in pieces), 1)
            continue
        by_slot: dict[str, float] = {}
        for piece in pieces:
            by_slot.setdefault(slot_of.get(piece["name"], piece["name"]), piece["weight"])
        out[page.url] = round(sum(by_slot.values()), 1)
    return out


def with_set_weights(pages: list[PageRecord]) -> list[PageRecord]:
    """The pages, each armor set carrying its full weight (copies; the input is unchanged)."""
    weights = set_weights(pages)
    return [
        replace(p, stats={**p.stats, "weight": weights[p.url]}) if p.url in weights else p
        for p in pages
    ]


def dlc_hub_members(pages: list[PageRecord]) -> set[str]:
    """Pages linked from the lists and tables of the DLC hub's content sections."""
    members: set[str] = set()
    for page in pages:
        if page.url not in DLC_HUB_URLS:
            continue
        for section in page.sections:
            if not section.path or section.path[0] not in DLC_HUB_SECTIONS:
                continue
            for block in section.blocks:
                if block.kind in ("list", "table"):
                    members.update(block.links)
    return members - DLC_HUB_URLS


def lead_text(page: PageRecord, chars: int = DLC_LEAD_CHARS) -> str:
    """The page text from the top (headings included), as today's flattened body began."""
    parts: list[str] = []
    for section in page.sections:
        if section.path:
            parts.append(section.path[-1])
        for block in section.blocks:
            parts.append(block.text)
            parts.extend(t for _, t in block.items)
            if block.table:
                parts.extend(" ".join(row) for row in block.table.rows)
        if sum(len(p) + 1 for p in parts) >= chars:
            break
    return "\n".join(parts)[:chars]


def dlc_flags(pages: list[PageRecord], hub_members: set[str]) -> dict[str, bool]:
    flags: dict[str, bool] = {}
    for page in pages:
        linked = page.url in hub_members or any(a in hub_members for a in page.aliases)
        if linked or any(c in DLC_REGION_CRUMBS for c in page.breadcrumb):
            flags[page.url] = True
        else:
            lead = lead_text(page).lower()
            flags[page.url] = any(m in lead for m in DLC_MARKERS)
    return flags
