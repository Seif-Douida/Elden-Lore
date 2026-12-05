"""Offline corpus build: cached wiki HTML -> page records -> chunks -> embeddings -> Qdrant.

Stages (one CLI, `data_pipeline/build_corpus.py`): inventory, parse, chunk, report, embed, load.
Every stage reads and writes `data_pipeline/data/builds/<build-id>/`. Nothing here fetches
from the wiki: the June 2026 cache is the only source.
"""
