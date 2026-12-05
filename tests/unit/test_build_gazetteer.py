"""The gazetteer is built from a named chunks file (backend/core/build_gazetteer.py)."""

from __future__ import annotations

import json

import pytest

from core import build_gazetteer


def write_chunks(path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_gazetteer_counts_entity_frequencies(tmp_path):
    chunks = tmp_path / "chunks.jsonl"
    write_chunks(
        chunks,
        [
            {"entities": ["Malenia", " Ranni "]},
            {"entities": ["Malenia", ""]},
            {"entities": []},
            {},
        ],
    )
    out = tmp_path / "data" / "gazetteer.json"

    build_gazetteer.build(chunks, out)

    assert json.loads(out.read_text(encoding="utf-8")) == {
        "entities": {"Malenia": 2, "Ranni": 1},
        "count": 2,
    }


def test_gazetteer_refuses_a_missing_chunks_file(tmp_path):
    out = tmp_path / "gazetteer.json"
    with pytest.raises(FileNotFoundError):
        build_gazetteer.build(tmp_path / "missing.jsonl", out)
    assert not out.exists()


def test_cli_requires_the_chunks_file():
    with pytest.raises(SystemExit) as exc:
        build_gazetteer.main([])
    assert exc.value.code == 2
