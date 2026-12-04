"""
backend/eval/questionset.py

Question set v2 for the retrieval evaluation (eval/preregistration-v2.md).

  uv run python -m eval.questionset --check                 # schema check of sets/v2.json
  uv run python -m eval.questionset --assign-splits         # write the seeded dev/test split
  uv run python -m eval.questionset --check-corpus PAYLOADS   # gold vs the corpus (payloads.jsonl)
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import get_args

from core.router import IntentT

SET_V2 = Path(__file__).resolve().parent / "sets" / "v2.json"
KINDS = ("passage", "roster", "no_retrieval")
INTENTS = set(get_args(IntentT))
SPLITS = ("dev", "test")
DEV_SHARE = 2 / 3
_HISTORY = re.compile(r"^User: .+\nAssistant: .+", re.S)


def load_set(path: Path | str = SET_V2) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate(doc: dict) -> list[str]:
    """Schema errors in a question set (an empty list means valid)."""
    errors: list[str] = []
    seen: set[str] = set()
    for q in doc.get("questions", []):
        qid = q.get("id", "?")
        if qid in seen:
            errors.append(f"{qid}: duplicate id")
        seen.add(qid)
        if not q.get("question", "").strip():
            errors.append(f"{qid}: empty question")
        kind = q.get("kind")
        if kind not in KINDS:
            errors.append(f"{qid}: kind {kind!r} not in {KINDS}")
        if q.get("split") not in SPLITS:
            errors.append(f"{qid}: split {q.get('split')!r} not in {SPLITS}")
        history = q.get("history")
        if history is not None and not _HISTORY.match(history):
            errors.append(f"{qid}: history must read 'User: …\\nAssistant: …'")
        gold = q.get("gold") or {}
        intent = gold.get("intent")
        if intent is not None and intent not in INTENTS:
            errors.append(f"{qid}: intent {intent!r} not a router intent")
        if kind == "no_retrieval":
            if gold.get("needs_retrieval") is not False:
                errors.append(f"{qid}: no_retrieval needs gold.needs_retrieval = false")
            if gold.get("entity_focus"):
                errors.append(f"{qid}: no_retrieval has entities")
        elif gold.get("needs_retrieval") is not True:
            errors.append(f"{qid}: {kind} needs gold.needs_retrieval = true")
        if gold.get("enumerate_group") and kind != "roster":
            errors.append(f"{qid}: enumerate_group on a {kind} question")
    return errors


def assign_splits(questions: list[dict], seed: int) -> dict[str, str]:
    """Seeded split, stratified by (kind, gold intent): about 2/3 of each stratum to dev
    (a one-question stratum goes to dev)."""
    strata: dict[tuple, list[str]] = defaultdict(list)
    for q in questions:
        strata[(q["kind"], q["gold"]["intent"])].append(q["id"])
    out: dict[str, str] = {}
    for (kind, intent), ids in sorted(strata.items(), key=lambda kv: str(kv[0])):
        ids = sorted(ids)
        random.Random(f"{seed}|{kind}|{intent}").shuffle(ids)
        n_dev = max(1, round(len(ids) * DEV_SHARE))
        for i, qid in enumerate(ids):
            out[qid] = "dev" if i < n_dev else "test"
    return out


def check_corpus(doc: dict, payloads: Iterable[dict]) -> list[str]:
    """Gold entities must be payload entity strings (what the entity filter matches);
    gold groups must be breadcrumb values (what the roster matches)."""
    entities: set[str] = set()
    crumbs: set[str] = set()
    for p in payloads:
        entities.update(p.get("entities") or [])
        crumbs.update(p.get("breadcrumb") or [])
    errors = []
    for q in doc["questions"]:
        gold = q["gold"]
        for e in gold.get("entity_focus") or []:
            if e not in entities:
                errors.append(f"{q['id']}: entity {e!r} not in the corpus")
        group = gold.get("enumerate_group")
        if group:
            base = group[: -len(" Sets")] if group.lower().endswith(" sets") else group
            if base not in crumbs:
                errors.append(f"{q['id']}: group {group!r} is not a breadcrumb")
    return errors


def _payload_rows(path: Path) -> Iterable[dict]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def _write(doc: dict, path: Path) -> None:
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--assign-splits", action="store_true")
    ap.add_argument("--check-corpus", type=Path, metavar="PAYLOADS_JSONL")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char

    doc = load_set(args.set)
    if args.assign_splits:
        splits = assign_splits(doc["questions"], seed=doc["split_seed"])
        for q in doc["questions"]:
            q["split"] = splits[q["id"]]
        _write(doc, args.set)
        n_dev = sum(1 for s in splits.values() if s == "dev")
        print(f"splits written: {n_dev} dev, {len(splits) - n_dev} test")
    errors = validate(doc)
    if args.check_corpus:
        errors += check_corpus(doc, _payload_rows(args.check_corpus))
    for e in errors:
        print(e)
    print(f"{len(doc['questions'])} questions, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
