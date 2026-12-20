"""
backend/eval/link_graph.py

The wiki link graph of a corpus build (M7a's third candidate source, eval only).

neighbourhood(entities) = the pages of the routed entities (matched on title or alias,
case-insensitively) plus every page linking to them or linked from them: one hop either
way, as backend/eval/runs/20261206-1111_m4c/analysis/graph_reach.py measured it, the
wiki's front page included. Links come from the build's pages.jsonl (gitignored; the
build must exist locally). Serving has no link field yet: if a graph arm wins on `dev`,
serving it needs a new build (STOP B).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


class LinkGraph:
    def __init__(self, title_url: dict[str, str], out_links: dict, in_links: dict) -> None:
        self._title_url = title_url
        self._out = out_links
        self._in = in_links

    @classmethod
    def from_pages(cls, path: Path) -> LinkGraph:
        title_url: dict[str, str] = {}
        out_links: dict[str, set[str]] = defaultdict(set)
        with Path(path).open(encoding="utf-8") as f:
            for line in f:
                page = json.loads(line)
                for title in [page["title"], *page.get("aliases", [])]:
                    title_url.setdefault(title.lower(), page["url"])
                for section in page["sections"]:
                    for block in section["blocks"]:
                        out_links[page["url"]].update(block.get("links") or [])
        in_links: dict[str, set[str]] = defaultdict(set)
        for src, dsts in out_links.items():
            for dst in dsts:
                in_links[dst].add(src)
        return cls(title_url, dict(out_links), dict(in_links))

    def neighbourhood(self, entities: list[str]) -> list[str]:
        seeds = {self._title_url[e.lower()] for e in entities if e.lower() in self._title_url}
        urls = set(seeds)
        for seed in seeds:
            urls |= self._out.get(seed, set()) | self._in.get(seed, set())
        return sorted(urls)
