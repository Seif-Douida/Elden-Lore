"""
backend/eval/routing.py

Saved routing for the retrieval evaluation (eval/preregistration-v2.md). The production
router runs once per question (and repeat); every retrieval setup then replays the saved
decision, so scoring needs no LLM and M4 can be compared on the same decisions.

  cd backend
  uv run python -m eval.routing                         # 1 repeat, 5 s apart → eval/routing/<ts>/
  uv run python -m eval.routing --out eval/routing/<ts> --repeats 3   # resume / add repeats
  uv run python -m eval.routing --limit 3 --out <scratch>             # smoke

Each line of decisions.jsonl: qid, repeat, started_at, ms, decision (every ResolvedDecision
field) or null, error or null.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from core.router import ResolvedDecision

EVAL_DIR = Path(__file__).resolve().parent
ROUTING_DIR = EVAL_DIR / "routing"
_DEFAULTS = {
    "needs_retrieval": True,
    "entity_focus": [],
    "intent": None,
    "chunk_type_bias": None,
    "category_hint": None,
    "needs_image": False,
    "tone": "scholar",
    "retrieval_query": None,
    "enumerate_group": None,
    "facets": None,
    "raw_mentions": [],
    "resolution_debug": {},
    "used_call2": False,
}


def decision_from_dict(d: dict) -> ResolvedDecision:
    names = [f.name for f in dataclasses.fields(ResolvedDecision)]
    return ResolvedDecision(**{n: d.get(n, _DEFAULTS[n]) for n in names})


def oracle(decision: ResolvedDecision | None, gold: dict) -> ResolvedDecision:
    """The saved decision with the four gold fields swapped in (rewrite, facets, category
    and chunk type kept): retrieval as if the router had read the question right."""
    base = decision if decision is not None else decision_from_dict({})
    return dataclasses.replace(
        base,
        needs_retrieval=bool(gold["needs_retrieval"]),
        entity_focus=list(gold.get("entity_focus") or []),
        intent=gold.get("intent"),
        enumerate_group=gold.get("enumerate_group"),
    )


# ── entity comparison ────────────────────────────────────────────────────────


def _words(name: str) -> frozenset[str]:
    s = unicodedata.normalize("NFKD", name)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s = re.sub(r"['’]", "", s)  # "Radagon's" → "radagons", never "radagon" + "s"
    return frozenset(re.sub(r"[^a-z0-9]+", " ", s).split())


def _same_entity(a: str, b: str) -> bool:
    wa, wb = _words(a), _words(b)
    return bool(wa and wb) and (wa <= wb or wb <= wa)


def entity_match(decided: list[str], gold: list[str]) -> bool:
    """Every gold entity is named by a decided one and every decided one names a gold
    entity (whole words, case, punctuation and accents ignored: "Malenia" names
    "Malenia Blade of Miquella"). No gold entity → the router must pick none."""
    if not gold:
        return not decided
    return all(any(_same_entity(d, g) for d in decided) for g in gold) and all(
        any(_same_entity(d, g) for g in gold) for d in decided
    )


# ── recording ────────────────────────────────────────────────────────────────


def read_records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def record_routing(
    questions: list[dict],
    router,
    out_path: Path,
    repeats: int = 1,
    pace_s: float = 4.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Route every question `repeats` times, appending one line per call. Lines already
    in `out_path` are kept and skipped (resume). Returns the number of new lines."""
    done = {(r["qid"], r["repeat"]) for r in read_records(out_path)}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    last_start: float | None = None
    with out_path.open("a", encoding="utf-8") as f:
        for q in questions:
            for repeat in range(1, repeats + 1):
                if (q["id"], repeat) in done:
                    continue
                if last_start is not None and pace_s > 0:
                    wait = pace_s - (clock() - last_start)
                    if wait > 0:
                        sleep(wait)
                last_start = clock()
                row = {
                    "qid": q["id"],
                    "repeat": repeat,
                    "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "decision": None,
                    "error": None,
                }
                t0 = time.perf_counter()
                try:
                    row["decision"] = dataclasses.asdict(
                        router.route(q["question"], q.get("history"))
                    )
                except Exception as e:  # noqa: BLE001 — recorded, never retried
                    row["error"] = f"{type(e).__name__}: {e}"[:500]
                row["ms"] = int((time.perf_counter() - t0) * 1000)
                f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
                f.flush()
                written += 1
    return written


# ── router-layer metrics ─────────────────────────────────────────────────────


def _signature(decision: dict | None):
    if decision is None:
        return None
    return (
        decision.get("needs_retrieval"),
        decision.get("intent"),
        frozenset(_words(" ".join(sorted(decision.get("entity_focus") or [])))),
        (decision.get("enumerate_group") or "").strip().lower(),
    )


def _acc(hits: list[bool]) -> float | None:
    return sum(hits) / len(hits) if hits else None


def router_layer(records: list[dict], questions: list[dict]) -> dict:
    """needs_retrieval / intent / entity / group accuracy per repeat, plus the share of
    questions whose decision changes across repeats (an error counts as a change)."""
    by_q = {q["id"]: q for q in questions}
    by_repeat: dict[int, list[dict]] = defaultdict(list)
    per_question: dict[str, list] = defaultdict(list)
    for r in records:
        if r["qid"] in by_q:
            by_repeat[r["repeat"]].append(r)
            per_question[r["qid"]].append(_signature(r["decision"]))
    out: dict = {}
    for repeat, rows in sorted(by_repeat.items()):
        nr, intent, entity, group = [], [], [], []
        for r in rows:
            g, d = by_q[r["qid"]]["gold"], r["decision"]
            nr.append(d is not None and d.get("needs_retrieval") == g["needs_retrieval"])
            if not g["needs_retrieval"]:
                continue
            ok = d is not None
            entity.append(ok and entity_match(d.get("entity_focus") or [], g["entity_focus"]))
            group.append(
                ok
                and (d.get("enumerate_group") or "").strip().lower()
                == (g.get("enumerate_group") or "").strip().lower()
            )
            if g.get("intent") is not None:
                intent.append(ok and d.get("intent") == g["intent"])
        out[f"repeat_{repeat}"] = {
            "n": len(rows),
            "errors": sum(1 for r in rows if r["decision"] is None),
            "needs_retrieval_acc": _acc(nr),
            "intent_acc": _acc(intent),
            "entity_acc": _acc(entity),
            "group_acc": _acc(group),
        }
    repeated = [sigs for sigs in per_question.values() if len(sigs) > 1]
    out["flip_rate"] = _acc([len(set(sigs)) > 1 for sigs in repeated])
    return out


# ── CLI ──────────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    from eval.questionset import SET_V2, load_set
    from eval.record import REPO_ROOT, _write_json, system_manifest
    from eval.sections import committed_sha256

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument(
        "--out", type=Path, help="run dir (default eval/routing/<UTC ts>; reuse to resume)"
    )
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--pace", type=float, default=5.0, help="seconds between call starts")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char

    load_dotenv(REPO_ROOT / ".env")
    from core.router import Router

    raw = args.set.read_bytes()
    doc = json.loads(raw)
    questions = doc["questions"][: args.limit] if args.limit else doc["questions"]
    out_dir = args.out or ROUTING_DIR / datetime.now(UTC).strftime("%Y%m%d-%H%M")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    if not manifest_path.exists():
        _write_json(
            manifest_path,
            {
                "created": datetime.now(UTC).isoformat(timespec="seconds"),
                "question_set": {
                    "name": doc.get("name"),
                    "path": str(args.set.resolve().relative_to(REPO_ROOT)).replace("\\", "/"),
                    "sha256": committed_sha256(args.set),
                    "n": len(questions),
                },
                "pace_s": args.pace,
                "system": system_manifest(None),
            },
        )
    out = out_dir / "decisions.jsonl"
    n = record_routing(questions, Router(), out, repeats=args.repeats, pace_s=args.pace)
    layer = router_layer(read_records(out), load_set(args.set)["questions"])
    print(f"{n} new decisions → {out}")
    print(json.dumps(layer, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
