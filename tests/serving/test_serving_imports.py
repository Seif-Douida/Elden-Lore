"""The API server must run with the server dependencies only (no `pipeline` group).

Imports every module under backend/api and backend/core in a fresh interpreter and
asserts no pipeline-only library got pulled in. A subprocess, because other tests
in this process may already have imported them (e.g. the chunker tests load spaCy).
CI's `serving` job also runs this in an env where those libraries aren't installed.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
PIPELINE_ONLY = ["torch", "sentence_transformers", "transformers", "spacy", "bs4", "lxml"]
CLI_ONLY = {"core.build_gazetteer"}  # offline tool, run by hand after corpus changes


def serving_modules() -> list[str]:
    mods = []
    for pkg in ("api", "core"):
        for path in sorted((BACKEND / pkg).rglob("*.py")):
            rel = path.relative_to(BACKEND).with_suffix("")
            parts = [p for p in rel.parts if p != "__init__"]
            mods.append(".".join(parts))
    return [m for m in mods if m not in CLI_ONLY]


def test_serving_modules_import_without_pipeline_libraries():
    mods = serving_modules()
    assert "api.main" in mods and "core.retriever" in mods and "core.embedder" in mods
    assert "core.reranker" in mods
    code = (
        "import importlib, sys\n"
        f"for m in {mods!r}: importlib.import_module(m)\n"
        f"print(sorted(set({PIPELINE_ONLY!r}) & set(sys.modules)))\n"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, timeout=120
    )
    assert out.returncode == 0, out.stderr[-2000:]
    assert out.stdout.strip().splitlines()[-1] == "[]"
