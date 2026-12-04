"""
backend/eval/sections.py

Units for the retrieval evaluation (eval/preregistration-v2.md): a section is
(page url, section heading); its text is its chunks' raw_text in upload order, whitespace
collapsed; a unit is every section with the same text. Identical text repeated across
pages (an item description on every page that drops it) is one unit with one label.

Built from the embeddings' payloads.jsonl, the exact source of the served collection: it
keeps the chunk order, which the collection's hashed point ids don't.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PAYLOADS = REPO_ROOT / "data_pipeline" / "data" / "embeddings_v2" / "payloads.jsonl"
_WS = re.compile(r"\s+")


@dataclass
class Unit:
    id: str
    text: str
    title: str
    url: str
    heading: str
    breadcrumb: list[str]
    sections: list[tuple[str, str]] = field(default_factory=list)


class Units:
    def __init__(self, units: dict[str, Unit], index: dict[tuple[str, str], str]):
        self._units = units
        self._index = index

    def unit_of(self, url: str, heading: str) -> str | None:
        return self._index.get((url, heading))

    def __getitem__(self, unit_id: str) -> Unit:
        return self._units[unit_id]

    def __contains__(self, unit_id: str) -> bool:
        return unit_id in self._units

    def __len__(self) -> int:
        return len(self._units)


def _unit_id(text: str, url: str, heading: str) -> str:
    # An empty section has no content to share: keep it on its own.
    key = text if text else f"\x00empty\x00{url}\x00{heading}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def build_units(rows: Iterable[dict]) -> Units:
    order: list[tuple[str, str]] = []
    parts: dict[tuple[str, str], list[str]] = {}
    meta: dict[tuple[str, str], dict] = {}
    for p in rows:
        key = (p["url"], p.get("section_heading") or "")
        if key not in parts:
            order.append(key)
            parts[key] = []
            meta[key] = p
        parts[key].append(p.get("raw_text") or "")
    units: dict[str, Unit] = {}
    index: dict[tuple[str, str], str] = {}
    for key in order:
        text = _WS.sub(" ", " ".join(parts[key])).strip()
        uid = _unit_id(text, *key)
        if uid not in units:
            p = meta[key]
            units[uid] = Unit(
                id=uid,
                text=text,
                title=p.get("title", ""),
                url=key[0],
                heading=key[1],
                breadcrumb=list(p.get("breadcrumb") or []),
            )
        units[uid].sections.append(key)
        index[key] = uid
    return Units(units, index)


def repo_relative(path: Path) -> str:
    """A path as stored in committed manifests: repo-relative, never the user's home."""
    p = Path(path).resolve()
    try:
        return p.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return p.name


def committed_sha256(path: Path) -> str | None:
    """sha256 of a text file as git stores it (LF), so a manifest's hash matches any
    checkout: Windows (autocrlf) and Python's text mode write CRLF. None if missing."""
    p = Path(path)
    if not p.exists():
        return None
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_units(payloads: Path = DEFAULT_PAYLOADS) -> tuple[Units, dict]:
    """Units from a payloads.jsonl, plus facts for run manifests (rows, sha256)."""
    raw = payloads.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line]
    units = build_units(rows)
    info = {
        "payloads": repo_relative(payloads),
        "payloads_sha256": hashlib.sha256(raw).hexdigest(),
        "chunks": len(rows),
        "sections": sum(len(units[u].sections) for u in units._units),
        "units": len(units),
    }
    return units, info
