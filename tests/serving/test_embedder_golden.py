"""Permanent parity guard: the ONNX serving embedder vs committed torch vectors.

tests/serving/data/bge_query_golden.json was written by
`backend/eval/embed_parity.py --write-golden` (sentence-transformers on torch, the
stack that embedded the corpus). Rule (pre-registered): cosine ≥ 0.999 per query.
Marker `model`: downloads the pinned 436 MB ONNX model on first run.
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from core.embedder import EMBED_MODEL_ID, EMBED_REVISION, OnnxEmbedder
from core.retriever import QUERY_INSTRUCTION

pytestmark = pytest.mark.model

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = json.loads((Path(__file__).parent / "data" / "bge_query_golden.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def embedder():
    return OnnxEmbedder()


def test_golden_file_matches_the_pinned_model_and_prefix():
    assert GOLDEN["model"] == EMBED_MODEL_ID
    assert GOLDEN["onnx_revision"] == EMBED_REVISION
    assert GOLDEN["query_prefix"] == QUERY_INSTRUCTION  # the LOCKED bge query prefix
    assert GOLDEN["min_cosine"] == 0.999
    assert len(GOLDEN["queries"]) >= 20


@pytest.mark.parametrize("row", GOLDEN["queries"], ids=lambda r: r["query"][:30])
def test_onnx_matches_torch_vector(embedder, row):
    torch_vec = np.frombuffer(base64.b64decode(row["vector_f32le_b64"]), dtype="<f4")
    onnx_vec = embedder.encode(f"{QUERY_INSTRUCTION} {row['query']}")
    assert onnx_vec.shape == torch_vec.shape == (768,)
    assert float(np.dot(onnx_vec, torch_vec)) >= GOLDEN["min_cosine"]


def test_default_retriever_embeds_without_torch():
    code = (
        "import sys\n"
        f"sys.path[:0] = [{str(ROOT / 'backend')!r}, {str(ROOT)!r}]\n"
        "from core.retriever import Retriever\n"
        "from tests.helpers import FakeQdrantClient\n"
        "r = Retriever(client=FakeQdrantClient([]))\n"
        "assert len(r.embed_query('who is ranni')) == 768\n"
        "print(sorted({'torch', 'sentence_transformers'} & set(sys.modules)))\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300
    )
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().splitlines()[-1] == "[]"
