"""
backend/eval/audit.py

The maintainer's blind audit of the grader (eval/preregistration-v2.md, rule G).

Labelled units sampled with a fixed seed and stratified by the grader's grade (about a third
each, as available), shown in a shuffled order. The screen shows the question (+ history) and
the passage, never the grader's grade or reason. Quitting and re-running resumes where you
stopped.

Round 1 (200, eval/qrels/v2_audit.jsonl) failed rule G (kappa 0.587). Pre-registration,
amendment 1: round 2 audits a fresh 100, never a unit shown in round 1, with answers in
eval/qrels/v2_audit2.jsonl; G and the final labels use round 2 only.

  cd backend
  uv run python -m eval.audit            # grade: 0 / 1 / 2, s skip, b back, q quit (+ Enter)
  uv run python -m eval.audit --report   # agreement only (round 2)
  uv run python -m eval.audit --report --out eval/qrels/v2_audit.jsonl   # round 1
  uv run python -m eval.audit --report --also eval/qrels/v2_audit.jsonl  # both rounds (300)

A second corpus (M4): a spot audit of units that exist only in the new corpus
(<new>/<old> = the two corpora's payloads.jsonl; one line):
  uv run python -m eval.audit --qrels eval/qrels/v2_m4.jsonl --payloads <new>
      --only-new-units <old> --n 60 --out eval/qrels/v2_m4_audit.jsonl

Two runs on two corpora (v6, the holdout): the pairs in exactly one run's top 8, drawn with
v6's seed; each pair is shown from the corpus of the run that listed it (one line):
  uv run python -m eval.audit --set eval/sets/holdout1.json --qrels eval/qrels/holdout1.jsonl
      --base-lists <base run>/lists.jsonl --base-payloads <elden_ring payloads>
      --new-lists <new run>/lists.jsonl --new-arm rr_fu40_dmyes_p0_actual
      --new-payloads <final payloads> --seed 20261216 --out eval/qrels/holdout1_audit.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections.abc import Callable, Container
from datetime import UTC, datetime
from pathlib import Path

from eval.grade import INSTRUCTIONS, QRELS, TEXT_CAP, read_jsonl
from eval.ir_metrics import SEED, kappa_ci

AUDIT = QRELS.with_name("v2_audit2.jsonl")  # round 2 (amendment 1)
EARLIER_AUDITS = (QRELS.with_name("v2_audit.jsonl"),)  # round 1: G failed, kept as a record
N_AUDIT = 100
GRADES = (0, 1, 2)


def sample(
    rows: list[dict],
    n: int = N_AUDIT,
    seed: int = SEED,
    exclude: set | frozenset = frozenset(),
    old_units: Container[str] = frozenset(),
    only: Container[tuple[str, str]] | None = None,
) -> list[tuple[str, str]]:
    """(qid, unit) pairs: an equal share of each grader grade where available, the rest
    filled from the others; the result shuffled so the order says nothing about the grade.
    Pairs in `exclude` (shown in an earlier round) and units in `old_units` (the previous
    corpus, for a spot audit of new units only) are never drawn; with `only`, nothing outside
    it is (eval/dm_audit.py: the pairs where two rankings disagree)."""
    groups: dict[int, list[tuple[str, str]]] = {g: [] for g in GRADES}
    for r in rows:
        pair = (r["qid"], r["unit"])
        if r.get("source") != "grader" or pair in exclude or r["unit"] in old_units:
            continue
        if only is None or pair in only:
            groups[r["grade"]].append(pair)
    for g in GRADES:
        groups[g].sort()
        random.Random(f"{seed}|audit|{g}").shuffle(groups[g])
    quota = dict.fromkeys(GRADES, 0)
    remaining = n
    while remaining > 0:
        open_ = [g for g in GRADES if quota[g] < len(groups[g])]
        if not open_:
            break
        share = max(1, remaining // len(open_))
        for g in open_:
            take = min(share, len(groups[g]) - quota[g], remaining)
            quota[g] += take
            remaining -= take
    picked = [p for g in GRADES for p in groups[g][: quota[g]]]
    random.Random(f"{seed}|audit|order").shuffle(picked)
    return picked


def discordant_pairs(
    base_rows: list[dict],
    base_arm: str,
    new_rows: list[dict],
    new_arm: str,
    questions: dict[str, dict],
    k: int = 8,
) -> dict[tuple[str, str], str]:
    """(qid, unit) → "base" or "new": the units in exactly one run's top k, over the passage
    questions both lists runs cover (the pairs that decide the difference between them)."""
    new_by_q = {r["qid"]: r for r in new_rows}
    out: dict[tuple[str, str], str] = {}
    for r in base_rows:
        qid = r["qid"]
        if qid not in new_by_q or questions[qid]["kind"] != "passage":
            continue
        base_top = r["lists"][base_arm][:k]
        new_top = new_by_q[qid]["lists"][new_arm][:k]
        out |= {(qid, u): "base" for u in base_top if u not in new_top}
        out |= {(qid, u): "new" for u in new_top if u not in base_top}
    return out


def two_run_draw(
    qrels_rows: list[dict],
    base_rows: list[dict],
    base_arm: str,
    new_rows: list[dict],
    new_arm: str,
    questions: dict[str, dict],
    n: int = N_AUDIT,
    seed: int = SEED,
    exclude: set | frozenset = frozenset(),
) -> tuple[list[tuple[str, str]], dict[tuple[str, str], str]]:
    """The audit sample of two runs (stratified by the grader's grade, seeded) and each
    discordant pair's side, so a pair can be shown from its own run's corpus."""
    side_of = discordant_pairs(base_rows, base_arm, new_rows, new_arm, questions)
    return sample(qrels_rows, n=n, seed=seed, exclude=exclude, only=set(side_of)), side_of


TWO_RUN_OPTIONS = ("base_lists", "base_payloads", "new_lists", "new_payloads")


def add_two_run_options(ap: argparse.ArgumentParser) -> None:
    """The two-run options (v6), shared by this CLI and the audit app."""
    ap.add_argument("--base-lists", type=Path, help="v6: the base run's lists.jsonl")
    ap.add_argument("--base-arm", default="boost_actual")
    ap.add_argument("--base-payloads", type=Path, help="v6: the base run's corpus")
    ap.add_argument("--new-lists", type=Path, help="v6: the new run's lists.jsonl")
    ap.add_argument("--new-arm", default="boost_actual")
    ap.add_argument("--new-payloads", type=Path, help="v6: the new run's corpus")
    ap.add_argument("--seed", type=int, default=SEED, help=f"the draw's seed (default {SEED})")


def missing_two_run_options(args: argparse.Namespace) -> list[str]:
    """The two-run options still missing once any of them is given (none: [])."""
    given = [getattr(args, o) is not None for o in TWO_RUN_OPTIONS]
    if not any(given):
        return []
    return [
        "--" + o.replace("_", "-") for o, g in zip(TWO_RUN_OPTIONS, given, strict=True) if not g
    ]


def audited(paths) -> set[tuple[str, str]]:
    """Every (qid, unit) shown in the given answer files, skips included."""
    return {(r["qid"], r["unit"]) for p in paths for r in read_jsonl(Path(p))}


def load_items(path: Path) -> list[tuple[str, str]]:
    """A frozen sample (eval/dm_audit.py): its (qid, unit) pairs in the file's order."""
    return [(q, u) for q, u in json.loads(path.read_text(encoding="utf-8"))["items"]]


def passage(unit) -> dict:
    """A passage as the grader saw it: page, path, section, url, text capped at TEXT_CAP."""
    text = unit.text if len(unit.text) <= TEXT_CAP else unit.text[:TEXT_CAP] + " [truncated]"
    return {
        "title": unit.title,
        "path": " > ".join(unit.breadcrumb) or "-",
        "section": unit.heading,
        "url": unit.url,
        "text": text,
    }


def render(q: dict, unit, position: int, total: int) -> str:
    p = passage(unit)
    lines = [f"\n==== {position} / {total} " + "=" * 50]
    if q.get("history"):
        lines += ["Conversation so far:", q["history"], ""]
    lines += [
        f"QUESTION: {q['question']}",
        "",
        f"Page: {p['title']} | Path: {p['path']} | Section: {p['section']}",
        p["url"],
        "",
        p["text"],
        "",
        INSTRUCTIONS,  # the grader's own instructions, word for word (as in the audit app)
        "",
        "Keys: 0 / 1 / 2, s skip, b back, q quit (then Enter)",
    ]
    return "\n".join(lines)


def latest(audit_rows: list[dict]) -> dict[tuple[str, str], int]:
    """(qid, unit) → the maintainer's last answer (a later skip withdraws a grade)."""
    out: dict[tuple[str, str], int | None] = {}
    for r in audit_rows:
        out[(r["qid"], r["unit"])] = None if r.get("skip") else r["grade"]
    return {k: v for k, v in out.items() if v is not None}


def last_actions(audit_rows: list[dict]) -> dict[tuple[str, str], int | str]:
    """(qid, unit) → the maintainer's last answer, "skip" included (shown on going back)."""

    def said(r: dict) -> int | str:
        if r.get("skip"):
            return "skip"
        return ("yes" if r["yes"] else "no") if "yes" in r else r["grade"]

    return {(r["qid"], r["unit"]): said(r) for r in audit_rows}


def answer_row(item: tuple[str, str], grade: int | None) -> dict:
    """One line of the audit file: a grade 0/1/2, or a skip when grade is None."""
    qid, unit = item
    row: dict = {"qid": qid, "unit": unit, "at": datetime.now(UTC).isoformat(timespec="seconds")}
    if grade is None:
        row["skip"] = True
    else:
        row["grade"] = grade
    return row


def yes_no_row(item: tuple[str, str], yes: bool | None) -> dict:
    """One line of a yes/no audit file (v7): true, false, or a skip when `yes` is None."""
    row = answer_row(item, None)
    if yes is not None:
        del row["skip"]
        row["yes"] = yes
    return row


def next_open(items: list[tuple[str, str]], answered: set, start: int) -> int:
    """The first unanswered item from `start` on, else the first before it, else the end."""
    for i in [*range(start, len(items)), *range(min(start, len(items)))]:
        if items[i] not in answered:
            return i
    return len(items)


def run_audit(
    items: list[tuple[str, str]],
    show: Callable[[tuple[str, str], int, int], str],
    read_key: Callable[[], str],
    out_path: Path,
) -> None:
    answered = {(r["qid"], r["unit"]) for r in read_jsonl(out_path)}
    i = next_open(items, answered, 0)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a", encoding="utf-8") as f:
        while i < len(items):
            print(show(items[i], i + 1, len(items)))
            key = read_key().strip().lower()
            if key in ("0", "1", "2"):
                row = answer_row(items[i], int(key))
            elif key == "s":
                row = answer_row(items[i], None)
            elif key == "b":
                i = max(0, i - 1)
                continue
            elif key == "q":
                return
            else:
                print("  ? use 0, 1, 2, s, b or q")
                continue
            f.write(json.dumps(row) + "\n")
            f.flush()
            i += 1


def agreement(
    qrels_rows: list[dict], audit_rows: list[dict], n_boot: int = 10_000, seed: int = SEED
):
    grader = {(r["qid"], r["unit"]): r["grade"] for r in qrels_rows if r.get("source") == "grader"}
    maint = latest(audit_rows)
    keys = sorted(k for k in maint if k in grader)
    pairs = [(grader[k], maint[k]) for k in keys]
    if not pairs:
        return {"n": 0}
    kappa, lo, hi = kappa_ci(pairs, n=n_boot, seed=seed)
    confusion = [[0, 0, 0] for _ in GRADES]
    for x, y in pairs:
        confusion[x][y] += 1
    per_grade: dict[str, float | None] = {}
    for g in GRADES:
        row = [y for x, y in pairs if x == g]
        per_grade[str(g)] = sum(y == g for y in row) / len(row) if row else None
    mix = {g: sum(1 for v in grader.values() if v == g) / len(grader) for g in GRADES}
    known = [g for g in GRADES if per_grade[str(g)] is not None]
    weight = sum(mix[g] for g in known)
    return {
        "n": len(pairs),
        "kappa": kappa,
        "kappa_lo": lo,
        "kappa_hi": hi,
        "raw_agreement": sum(x == y for x, y in pairs) / len(pairs),
        "confusion": confusion,
        "per_grade": per_grade,
        "pool_mix": {str(g): mix[g] for g in GRADES},
        "reweighted_agreement": sum(mix[g] * per_grade[str(g)] for g in known) / weight
        if weight
        else None,
    }


def merged(qrels_rows: list[dict], audit_rows: list[dict]) -> list[dict]:
    """Final labels: the maintainer's grade replaces the grader's on audited units."""
    maint = latest(audit_rows)
    out = []
    for r in qrels_rows:
        key = (r["qid"], r["unit"])
        if key in maint:
            r = {**r, "grader_grade": r["grade"], "grade": maint[key], "source": "maintainer"}
        out.append(r)
    return out


def main(argv: list[str] | None = None) -> int:
    from eval.questionset import SET_V2, load_set
    from eval.sections import DEFAULT_PAYLOADS, load_units

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument(
        "--qrels", type=Path, action="append", help=f"repeatable (default {QRELS.name})"
    )
    ap.add_argument("--out", type=Path, default=AUDIT)
    ap.add_argument("--n", type=int, default=N_AUDIT)
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument("--payloads", type=Path, default=DEFAULT_PAYLOADS)
    ap.add_argument(
        "--exclude",
        type=Path,
        action="append",
        help="answer file of an earlier round (default: round 1)",
    )
    ap.add_argument(
        "--only-new-units",
        type=Path,
        metavar="OLD_PAYLOADS",
        help="draw only units absent from this (previous corpus') payloads.jsonl",
    )
    ap.add_argument(
        "--items", type=Path, help="a frozen sample (eval/dm_audit.py) instead of a fresh draw"
    )
    add_two_run_options(ap)
    ap.add_argument("--report", action="store_true", help="print agreement and exit")
    ap.add_argument(
        "--also",
        type=Path,
        action="append",
        default=[],
        help="another round's answer file, pooled with --out in the agreement",
    )
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")

    missing = missing_two_run_options(args)
    if missing:
        print(f"two runs need {', '.join(missing)} as well")
        return 2
    rows = [r for p in (args.qrels or [QRELS]) for r in read_jsonl(p)]
    if not args.report and args.base_lists:
        questions = {q["id"]: q for q in load_set(args.set)["questions"]}
        items, side_of = two_run_draw(
            rows,
            read_jsonl(args.base_lists),
            args.base_arm,
            read_jsonl(args.new_lists),
            args.new_arm,
            questions,
            n=args.n,
            seed=args.seed,
            exclude=audited(args.exclude) if args.exclude else frozenset(),
        )
        corpora = {
            "base": load_units(args.base_payloads)[0],
            "new": load_units(args.new_payloads)[0],
        }
        run_audit(
            items,
            lambda item, i, n: render(questions[item[0]], corpora[side_of[item]][item[1]], i, n),
            lambda: input("> "),
            args.out,
        )
    elif not args.report:
        questions = {q["id"]: q for q in load_set(args.set)["questions"]}
        units, _ = load_units(args.payloads)
        old_units = load_units(args.only_new_units)[0] if args.only_new_units else frozenset()
        if args.items:
            items = load_items(args.items)
        else:
            exclude = audited(args.exclude or EARLIER_AUDITS)
            items = sample(rows, n=args.n, exclude=exclude, old_units=old_units)
        run_audit(
            items,
            lambda item, i, n: render(questions[item[0]], units[item[1]], i, n),
            lambda: input("> "),
            args.out,
        )
    answers = [r for p in (args.out, *args.also) for r in read_jsonl(p)]
    print(json.dumps(agreement(rows, answers), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
