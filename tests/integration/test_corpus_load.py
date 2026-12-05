"""Versioned collections behind an alias, against a REAL Qdrant (corpus/load.py).

Runs only with `-m integration`. Every collection and alias it makes is named
`elden_ring_test_*` (never `elden_ring` or `elden_ring_live`), holds SYNTHETIC points,
and is deleted afterwards.

    docker compose up -d
    uv run pytest -m integration
"""

from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path

import numpy as np
import pytest

from core.retriever import Retriever
from corpus import load
from tests.helpers import FakeVectorModel, make_embedded_build, synthetic_chunk

pytestmark = pytest.mark.integration

TEST_PREFIX = "elden_ring_test_"
HOST = os.getenv("QDRANT_TEST_HOST", "localhost")
PORT = int(os.getenv("QDRANT_TEST_PORT", "6333"))


def test_name(kind: str = "") -> str:
    name = f"{TEST_PREFIX}{kind}{uuid.uuid4().hex[:8]}"
    assert name.startswith(TEST_PREFIX) and name != load.ALIAS
    return name


test_name.__test__ = False  # a helper, not a test


@pytest.fixture
def qdrant():
    """A client; every test collection / alias registered in `made` is removed afterwards."""
    from qdrant_client import QdrantClient
    from qdrant_client.models import DeleteAlias, DeleteAliasOperation

    client = QdrantClient(host=HOST, port=PORT, check_compatibility=False, timeout=60)
    made = {"collections": [], "aliases": []}
    try:
        yield client, made
    finally:
        for alias in made["aliases"]:
            assert alias.startswith(TEST_PREFIX)
            if load.alias_target(client, alias) is not None:
                client.update_collection_aliases(
                    change_aliases_operations=[
                        DeleteAliasOperation(delete_alias=DeleteAlias(alias_name=alias))
                    ]
                )
        for name in made["collections"]:
            assert name.startswith(TEST_PREFIX)
            if client.collection_exists(name):
                client.delete_collection(name)


def test_load_then_second_load_refused(qdrant, tmp_path):
    client, made = qdrant
    out = make_embedded_build(tmp_path, "m4_it", [synthetic_chunk(i) for i in range(5)])
    name = test_name()
    made["collections"].append(name)

    assert load.load_build(client, out, name) == 5
    assert client.count(name, exact=True).count == 5
    schema = client.get_collection(name).payload_schema
    assert set(schema) == {field for field, _ in load.PAYLOAD_INDEXES}

    with pytest.raises(load.LoadRefused, match="exists"):
        load.load_build(client, out, name)
    assert client.count(name, exact=True).count == 5


def test_retriever_reads_through_the_alias_and_rollback_restores(qdrant, tmp_path):
    client, made = qdrant
    builds = {}
    for tag in ("alpha", "beta"):
        chunks = [synthetic_chunk(i, f"{tag.title()} {i}") for i in range(3)]
        out = make_embedded_build(tmp_path, f"m4_{tag}", chunks)
        name = test_name(f"{tag}_")
        made["collections"].append(name)
        load.load_build(client, out, name)
        builds[tag] = (name, np.load(out / "embeddings" / "vectors.npy"))
    alias = test_name("alias_")
    made["aliases"].append(alias)

    def served_title(tag: str) -> str:
        query = builds[tag][1][0].tolist()  # the vector of the build's first point
        retriever = Retriever(model=FakeVectorModel(query), client=client, collection=alias)
        return retriever.retrieve("q", k=1)[0].title

    alpha, beta = builds["alpha"][0], builds["beta"][0]
    assert load.switch_alias(client, alpha, alias) is None
    assert served_title("alpha") == "Alpha 0"
    assert load.switch_alias(client, beta, alias) == alpha
    assert load.alias_target(client, alias) == beta
    assert served_title("beta") == "Beta 0"
    assert load.switch_alias(client, alpha, alias) == beta  # rollback
    assert served_title("alpha") == "Alpha 0"


def test_snapshot_is_downloaded_checked_and_freed_on_the_server(qdrant, tmp_path):
    client, made = qdrant
    out = make_embedded_build(tmp_path, "m4_snap", [synthetic_chunk(i) for i in range(3)])
    name = test_name()
    made["collections"].append(name)
    load.load_build(client, out, name)

    info = load.create_snapshot(client, name, tmp_path / "snapshots", f"http://{HOST}:{PORT}")
    data = Path(info["file"]).read_bytes()
    assert info["bytes"] == len(data) > 0
    assert info["sha256"] == hashlib.sha256(data).hexdigest()
    assert client.list_snapshots(name) == []
