"""The wiki link graph (eval/link_graph.py): the routed entity's pages plus every page
linking to them or linked from them, as M4c's graph_reach.py built it (front page kept)."""

from __future__ import annotations

import json

from eval.link_graph import LinkGraph

W = "https://wiki.example/"


def page(title, links, aliases=()):
    return {
        "url": W + title,
        "title": title,
        "aliases": list(aliases),
        "sections": [{"path": [title], "blocks": [{"links": links}, {"text": "no links"}]}],
    }


def write_pages(tmp_path):
    pages = [
        page("A", [W + "B"], aliases=["The A"]),
        page("B", []),
        page("C", [W + "A"]),
        page("D", [W + "B"]),
    ]
    path = tmp_path / "pages.jsonl"
    path.write_text("\n".join(json.dumps(p) for p in pages) + "\n", encoding="utf-8")
    return path


def test_neighbourhood_is_the_page_and_its_in_and_out_links(tmp_path):
    graph = LinkGraph.from_pages(write_pages(tmp_path))
    assert graph.neighbourhood(["A"]) == [W + "A", W + "B", W + "C"]


def test_entities_match_titles_and_aliases_case_insensitively(tmp_path):
    graph = LinkGraph.from_pages(write_pages(tmp_path))
    assert graph.neighbourhood(["the a"]) == graph.neighbourhood(["A"])
    assert graph.neighbourhood(["b"]) == [W + "A", W + "B", W + "D"]


def test_unknown_entity_gives_nothing(tmp_path):
    graph = LinkGraph.from_pages(write_pages(tmp_path))
    assert graph.neighbourhood(["Nobody"]) == [] and graph.neighbourhood([]) == []


def test_several_entities_union(tmp_path):
    graph = LinkGraph.from_pages(write_pages(tmp_path))
    assert graph.neighbourhood(["C", "D"]) == [W + "A", W + "B", W + "C", W + "D"]
