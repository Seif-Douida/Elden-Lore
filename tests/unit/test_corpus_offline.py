"""The corpus build never fetches: it reads the cached HTML only (no HTTP client imported).

load.py reaches the local Qdrant with stdlib urllib (snapshot download); the wiki is never
contacted. A new import of an HTTP client library in data_pipeline/corpus/ fails here.
"""

from __future__ import annotations

import ast
from pathlib import Path

DATA_PIPELINE = Path(__file__).resolve().parents[2] / "data_pipeline"
HTTP_CLIENTS = {"httpx", "requests", "aiohttp", "urllib3", "cloudscraper", "httpcore"}


def imported_roots(path: Path) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def test_corpus_package_never_imports_httpx():
    files = sorted((DATA_PIPELINE / "corpus").glob("*.py")) + [DATA_PIPELINE / "build_corpus.py"]
    assert len(files) > 10  # the scan found the package
    hits = {f.name: sorted(imported_roots(f) & HTTP_CLIENTS) for f in files}
    assert {name: found for name, found in hits.items() if found} == {}
