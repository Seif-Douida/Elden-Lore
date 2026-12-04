"""Load a build into its own collection; the alias names the served one (corpus/load.py)."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from corpus import build, load
from tests.helpers import make_embedded_build, synthetic_chunk


class FakeAdminClient:
    """Records the admin calls load.py makes; holds collections, aliases and points in memory."""

    def __init__(self, collections=(), aliases=None, fail_upserts: int = 0):
        self.collections: dict[str, list] = {c: [] for c in collections}
        self.aliases: dict[str, str] = dict(aliases or {})
        self.indexes: dict[str, list[str]] = {}
        self.alias_requests: list[list] = []
        self.upsert_sizes: list[int] = []
        self.created: list[tuple] = []
        self.fail_upserts = fail_upserts

    def collection_exists(self, name: str) -> bool:
        return name in self.collections

    def create_collection(self, collection_name, vectors_config, optimizers_config=None):
        self.created.append((collection_name, vectors_config, optimizers_config))
        self.collections[collection_name] = []

    def create_payload_index(self, collection_name, field_name, field_schema):
        self.indexes.setdefault(collection_name, []).append(field_name)

    def upsert(self, collection_name, points, wait=True):
        if self.fail_upserts:
            self.fail_upserts -= 1
            raise ConnectionError("blip")
        self.upsert_sizes.append(len(points))
        self.collections[collection_name].extend(points)

    def get_collection(self, name):
        n = len(self.collections[name])
        return SimpleNamespace(status="green", points_count=n, indexed_vectors_count=0)

    def get_aliases(self):
        rows = [SimpleNamespace(alias_name=a, collection_name=c) for a, c in self.aliases.items()]
        return SimpleNamespace(aliases=rows)

    def update_collection_aliases(self, change_aliases_operations):
        self.alias_requests.append(change_aliases_operations)
        for op in change_aliases_operations:
            if getattr(op, "delete_alias", None) is not None:
                del self.aliases[op.delete_alias.alias_name]
            if getattr(op, "create_alias", None) is not None:
                c = op.create_alias
                self.aliases[c.alias_name] = c.collection_name


@pytest.fixture
def built(tmp_path):
    """A build dir with chunks.jsonl and a finished embeddings/ (n chunks)."""

    def _make(n: int = 3, build_id: str = "m4_test"):
        return make_embedded_build(tmp_path, build_id, [synthetic_chunk(i) for i in range(n)])

    return _make


def no_sleep(_seconds: float) -> None:
    pass


def test_collection_name_is_versioned_by_build_id():
    assert load.collection_name("m4_20261210") == "elden_ring_m4_20261210"
    with pytest.raises(ValueError):
        load.collection_name("M4-final")


def test_load_creates_indexes_and_upserts_in_batches(built):
    client = FakeAdminClient()
    n = load.load_build(client, built(300), "elden_ring_m4_test", sleep=no_sleep)
    assert n == 300
    assert client.upsert_sizes == [256, 44]
    [(name, vectors, optimizers)] = client.created
    assert (name, vectors.size, str(vectors.distance)) == ("elden_ring_m4_test", 768, "Cosine")
    assert optimizers.max_optimization_threads == 1
    assert client.indexes["elden_ring_m4_test"] == [f for f, _ in load.PAYLOAD_INDEXES]
    assert len(load.PAYLOAD_INDEXES) == 17
    first = client.collections["elden_ring_m4_test"][0]
    assert first.id == 1 and first.payload["subject"] == "Page 0"


def test_load_retries_a_failed_batch(built):
    client = FakeAdminClient(fail_upserts=2)
    assert load.load_build(client, built(), "elden_ring_m4_test", sleep=no_sleep) == 3
    assert client.upsert_sizes == [3]


def test_load_refuses_an_existing_collection(built):
    client = FakeAdminClient(collections=["elden_ring_m4_test"])
    with pytest.raises(load.LoadRefused, match="exists"):
        load.load_build(client, built(), "elden_ring_m4_test", sleep=no_sleep)
    assert client.created == [] and client.upsert_sizes == []


@pytest.mark.parametrize("damage", ["missing", "not_ok", "count", "chunks_changed", "revision"])
def test_load_refuses_a_mismatched_meta(built, damage):
    out = built()
    meta_path = out / "embeddings" / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if damage == "missing":
        meta_path.unlink()
    elif damage == "not_ok":
        build.write_json(meta_path, {**meta, "ok": False})
    elif damage == "count":
        build.write_json(meta_path, {**meta, "count": 4})
    elif damage == "chunks_changed":
        with (out / "chunks.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(synthetic_chunk(9)) + "\n")
    elif damage == "revision":
        build.write_json(meta_path, {**meta, "revision": "main"})
    client = FakeAdminClient()
    with pytest.raises(load.LoadRefused):
        load.load_build(client, out, "elden_ring_m4_test", sleep=no_sleep)
    assert client.created == []


def test_switch_is_one_request_with_delete_and_create():
    client = FakeAdminClient(
        collections=["elden_ring", "elden_ring_m4_a"], aliases={"elden_ring_live": "elden_ring"}
    )
    assert load.switch_alias(client, "elden_ring_m4_a") == "elden_ring"
    [ops] = client.alias_requests
    assert [type(op).__name__ for op in ops] == ["DeleteAliasOperation", "CreateAliasOperation"]
    assert ops[0].delete_alias.alias_name == "elden_ring_live"
    assert (ops[1].create_alias.alias_name, ops[1].create_alias.collection_name) == (
        "elden_ring_live",
        "elden_ring_m4_a",
    )
    assert load.alias_target(client) == "elden_ring_m4_a"


def test_switch_creates_when_no_alias_exists():
    client = FakeAdminClient(collections=["elden_ring"])
    assert load.alias_target(client) is None
    assert load.switch_alias(client, "elden_ring") is None
    [ops] = client.alias_requests
    assert [type(op).__name__ for op in ops] == ["CreateAliasOperation"]
    assert load.alias_target(client) == "elden_ring"


def test_switch_refuses_an_unknown_collection():
    client = FakeAdminClient(collections=["elden_ring"], aliases={"elden_ring_live": "elden_ring"})
    with pytest.raises(load.LoadRefused, match="no collection"):
        load.switch_alias(client, "elden_ring_m4_typo")
    assert client.alias_requests == []
    assert load.alias_target(client) == "elden_ring"
