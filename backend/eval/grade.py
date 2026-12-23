"""
backend/eval/grade.py

Pooling and LLM grading for the retrieval evaluation (eval/preregistration-v2.md).

The pool of a question is the union of units in every list of a lists run (top 20 of 7
lists). Each question's pool is shuffled (seeded) and cut into balanced batches of at most
25; the grader sees the question (+ history), and for each passage its page, path, section
and text (capped at 6,000 characters). It never sees which setup found a passage.

  cd backend
  uv run python -m eval.grade --lists eval/runs/<run>/lists.jsonl --trial 10 --out <scratch>

--out is required: M5a graded into eval/qrels/v2.jsonl and re-graded into v2_recheck.jsonl, and
both are frozen (preregistration-v4.md), so no command may append to them by default.

A second corpus (M4) grades only its new pairs into a new file, then re-grades 10% of them
(<new> = the new build's embeddings/payloads.jsonl; each command is one line):
  uv run python -m eval.grade --lists <run>/lists.jsonl --payloads <new>
      --known eval/qrels/v2.jsonl --out eval/qrels/v2_m4.jsonl
  uv run python -m eval.grade --lists <run>/lists.jsonl --payloads <new>
      --recheck --qrels eval/qrels/v2_m4.jsonl --out eval/qrels/v2_m4_recheck.jsonl
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
QRELS = EVAL_DIR / "qrels" / "v2.jsonl"
RECHECK = EVAL_DIR / "qrels" / "v2_recheck.jsonl"
GRADER_MODEL = "gemini-3.5-flash-lite"
RUBRIC_VERSION = "v1"
BATCH_SIZE = 25
TEXT_CAP = 6000
SEED = 20261203
RECHECK_SHARE = 0.10
RATE_LIMIT_WAIT_S = 60
RATE_LIMIT_TRIES = 5

RUBRIC_V1 = (
    "2: the text states the answer or a necessary part of it (for a multi-part question, one "
    "part counts; for a count or list question, a section that lists or counts them).\n"
    "1: on topic and useful background, but the answer isn't in it.\n"
    "0: not useful for this question."
)

INSTRUCTIONS = (  # shown verbatim by the audit app too
    "You grade search results for an Elden Ring assistant. For each passage, grade how "
    "useful it is for answering the user's question, using this rubric:\n\n"
    f"{RUBRIC_V1}\n\n"
    "Grade each passage on its own, by what its text says."
)


# v7's yes/no audit (eval/model_swap.py): the rubric's line for a 2, as a question.
YES_NO_QUESTION = (
    "Does this passage state the answer to the question, or a necessary part of it?\n\n"
    "For a multi-part question, one part counts. For a count or list question, a section that "
    "lists or counts them counts. On topic without the answer is a No. Judge the passage on its "
    "own, by what its text says."
)


# ── pooling and batching ─────────────────────────────────────────────────────


def pool(rows: list[dict]) -> dict[str, list[str]]:
    """qid → distinct unit ids across all of its lists, in first-seen order."""
    out: dict[str, list[str]] = {}
    for row in rows:
        seen = out.setdefault(row["qid"], [])
        for units in row["lists"].values():
            for u in units:
                if u is not None and u not in seen:
                    seen.append(u)
    return out


def drop_known(pools: dict[str, list[str]], known: set[tuple[str, str]]):
    """(pools without the (qid, unit) pairs already labelled elsewhere, how many were dropped)."""
    out = {qid: [u for u in units if (qid, u) not in known] for qid, units in pools.items()}
    return out, sum(len(pools[q]) - len(out[q]) for q in pools)


def batches(pools: dict[str, list[str]], size: int = BATCH_SIZE, seed: int = SEED):
    """[(qid, [unit ids])]: each question's pool shuffled and cut into near-equal batches
    of at most `size`."""
    out = []
    for qid in sorted(pools):
        units = sorted(pools[qid])
        if not units:
            continue
        random.Random(f"{seed}|{qid}").shuffle(units)
        n = math.ceil(len(units) / size)
        step = len(units) / n
        for i in range(n):
            out.append((qid, units[round(i * step) : round((i + 1) * step)]))
    return out


# ── prompt and parsing ───────────────────────────────────────────────────────


def build_prompt(q: dict, units: list) -> str:
    parts = [INSTRUCTIONS, ""]
    if q.get("history"):
        parts += ["Conversation so far:", q["history"], ""]
    parts += [f"Question: {q['question']}", "", "Passages:"]
    for i, u in enumerate(units, 1):
        path = " > ".join(u.breadcrumb) or "-"
        text = u.text if len(u.text) <= TEXT_CAP else u.text[:TEXT_CAP] + " [truncated]"
        parts += [f"[P{i}] Page: {u.title} | Path: {path} | Section: {u.heading}", text, ""]
    parts.append(
        'Return JSON only, one entry per passage: {"P1": {"grade": 0, 1 or 2, "reason": '
        '"at most 15 words"}, ...}'
    )
    return "\n".join(parts)


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.S)


def parse_grades(text: str, n: int) -> dict[int, tuple[int, str]]:
    """{passage number: (grade, reason)} for P1..Pn; ValueError on anything malformed."""
    try:
        data = json.loads(_FENCE.sub("", text.strip()))
    except json.JSONDecodeError as e:
        raise ValueError(f"not JSON: {e}") from e
    if isinstance(data, list) and all(isinstance(x, dict) for x in data):
        merged: dict = {}  # [{"P1": ...}, {"P2": ...}]: the same answer in another shape
        for x in data:
            for k, v in x.items():
                if k in merged:
                    raise ValueError(f"{k} repeated")
                merged[k] = v
        data = merged
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    out: dict[int, tuple[int, str]] = {}
    for i in range(1, n + 1):
        entry = data.get(f"P{i}")
        if not isinstance(entry, dict):
            raise ValueError(f"P{i} missing")
        grade = entry.get("grade")
        if isinstance(grade, str) and grade.strip().isdigit():
            grade = int(grade)
        if isinstance(grade, bool) or grade not in (0, 1, 2):
            raise ValueError(f"P{i} grade {grade!r} not 0/1/2")
        out[i] = (grade, str(entry.get("reason") or "")[:200])
    return out


# ── running ──────────────────────────────────────────────────────────────────


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


_TRANSIENT = {"rate_limited", "unavailable", "timeout", "connection"}


def _call(invoke, prompt, sleep):
    """A per-minute rate limit, a 5xx, a timeout or a dropped connection waits and retries;
    a spent daily quota or any other error stops the run (the labels so far are saved)."""
    from core.fallback import classify

    for attempt in range(RATE_LIMIT_TRIES):
        try:
            return invoke(prompt)
        except Exception as e:  # noqa: BLE001 — classified; anything else is re-raised
            verdict = classify(e)
            if (verdict and verdict[0]) not in _TRANSIENT or attempt == RATE_LIMIT_TRIES - 1:
                raise
            sleep(RATE_LIMIT_WAIT_S)
    raise AssertionError("unreachable")


def _grade_units(q: dict, batch_units: list, ask: Callable[[str], str]):
    """([(unit, grade, reason)], parts left unlabelled). A batch is asked twice; if both
    answers are malformed it is split in half and each half graded the same way, so a
    dropped passage is never guessed at. A single passage that fails twice stays unlabelled."""
    prompt = build_prompt(q, batch_units)
    for _ in range(2):
        try:
            grades = parse_grades(ask(prompt), len(batch_units))
            return [(u, *grades[i]) for i, u in enumerate(batch_units, 1)], 0
        except ValueError:
            continue
    if len(batch_units) == 1:
        return [], 1
    mid = len(batch_units) // 2
    first, failed_first = _grade_units(q, batch_units[:mid], ask)
    second, failed_second = _grade_units(q, batch_units[mid:], ask)
    return first + second, failed_first + failed_second


def run_grading(
    questions: dict[str, dict],
    batch_list: list[tuple[str, list[str]]],
    units,
    invoke: Callable[[str], str],
    out_path: Path,
    model: str,
    thinking: str,
    pace_s: float = 4.5,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> dict:
    """Grade every batch, appending one label per unit to `out_path`. Units already
    labelled there are skipped (resume). Bad output is retried once; a batch that fails
    twice is split in half and the halves graded the same way; a single passage that fails
    twice stays unlabelled (judged@k shows it; `failed_batches` counts such parts). A rate
    limit waits and retries; if it persists (the day's quota) the run stops with the labels
    so far saved."""
    done = {(r["qid"], r["unit"]) for r in read_jsonl(out_path)}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    stats = {"batches": 0, "labelled": 0, "failed_batches": 0, "skipped": 0}
    last_start: float | None = None

    def ask(prompt: str) -> str:
        nonlocal last_start
        if last_start is not None and pace_s > 0:
            wait = pace_s - (clock() - last_start)
            if wait > 0:
                sleep(wait)
        last_start = clock()
        return _call(invoke, prompt, sleep)

    with out_path.open("a", encoding="utf-8") as f:
        for qid, unit_ids in batch_list:
            todo = [u for u in unit_ids if (qid, u) not in done]
            if not todo:
                stats["skipped"] += 1
                continue
            graded, failed = _grade_units(questions[qid], [units[u] for u in todo], ask)
            stats["batches"] += 1
            stats["failed_batches"] += failed
            at = datetime.now(UTC).isoformat(timespec="seconds")
            for u, grade, reason in graded:
                row = {
                    "qid": qid,
                    "unit": u.id,
                    "url": u.url,
                    "section": u.heading,
                    "grade": grade,
                    "reason": reason,
                    "source": "grader",
                    "model": model,
                    "thinking": thinking,
                    "rubric": RUBRIC_VERSION,
                    "at": at,
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                stats["labelled"] += 1
            f.flush()
    return stats


def recheck_sample(rows: list[dict], share: float = RECHECK_SHARE, seed: int = SEED):
    """A seeded random share of the grader's labels, as {qid: [unit ids]} for re-grading."""
    labelled = sorted((r["qid"], r["unit"]) for r in rows if r["source"] == "grader")
    picked = random.Random(f"{seed}|recheck").sample(labelled, round(len(labelled) * share))
    out: dict[str, list[str]] = {}
    for qid, u in sorted(picked):
        out.setdefault(qid, []).append(u)
    return out


def self_consistency(first: list[dict], second: list[dict]) -> dict:
    from eval.ir_metrics import quadratic_kappa

    a = {(r["qid"], r["unit"]): r["grade"] for r in first}
    pairs = [(a[(r["qid"], r["unit"])], r["grade"]) for r in second if (r["qid"], r["unit"]) in a]
    if not pairs:
        return {"n": 0}
    return {
        "n": len(pairs),
        "exact": sum(x == y for x, y in pairs) / len(pairs),
        "kappa": quadratic_kappa([x for x, _ in pairs], [y for _, y in pairs]),
    }


def make_invoke(model: str, thinking: str) -> Callable[[str], str]:
    from core.fallback import chunk_text
    from core.llm import GOOGLE_API_KEY, _gemini_chat_class, _gemini_safety

    if not GOOGLE_API_KEY:
        raise SystemExit("GOOGLE_API_KEY is not set")
    llm = _gemini_chat_class()(
        model=model,
        google_api_key=GOOGLE_API_KEY,
        temperature=0,
        safety_settings=_gemini_safety(),
        max_retries=0,
        timeout=180,
        thinking_level=thinking,
        response_mime_type="application/json",
    )
    return lambda prompt: chunk_text(llm.invoke(prompt))


def main(argv: list[str] | None = None) -> int:
    from eval.questionset import SET_V2, load_set
    from eval.sections import DEFAULT_PAYLOADS, load_units

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--lists", type=Path, required=True)
    ap.add_argument("--set", type=Path, default=SET_V2)
    ap.add_argument("--payloads", type=Path, default=DEFAULT_PAYLOADS)
    ap.add_argument(
        "--out",
        type=Path,
        required=True,
        help=f"labels file to append to; never {QRELS.name} or {RECHECK.name} (frozen by v4)",
    )
    ap.add_argument("--model", default=GRADER_MODEL)
    ap.add_argument("--thinking", default="low", help="thinking_level (minimal/low/medium/high)")
    ap.add_argument("--pace", type=float, default=4.5, help="seconds between calls")
    ap.add_argument("--trial", type=int, metavar="N", help="grade only the first N questions")
    ap.add_argument("--recheck", action="store_true", help="re-grade a seeded 10%% of labels")
    ap.add_argument("--qrels", type=Path, default=QRELS, help="labels to re-grade (--recheck)")
    ap.add_argument(
        "--known",
        type=Path,
        action="append",
        default=[],
        help="labels file whose (question, unit) pairs are not graded again (repeatable)",
    )
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(errors="replace")  # Windows consoles can't print every char

    questions = {q["id"]: q for q in load_set(args.set)["questions"]}
    units, _ = load_units(args.payloads)
    rows = read_jsonl(args.lists)
    if args.recheck:
        first = read_jsonl(args.qrels)
        batch_list = batches(recheck_sample(first), seed=SEED + 1)
        out = args.out
    else:
        pools = pool(rows)
        if args.trial:
            keep = [r["qid"] for r in rows][: args.trial]
            pools = {q: pools[q] for q in keep}
        known = {(r["qid"], r["unit"]) for p in args.known for r in read_jsonl(p)}
        pools, n_known = drop_known(pools, known)
        batch_list = batches(pools)
        out = args.out
        print(f"{n_known} known pairs skipped")
        print(f"{sum(len(v) for v in pools.values())} units in {len(batch_list)} batches")
    stats = run_grading(
        questions,
        batch_list,
        units,
        make_invoke(args.model, args.thinking),
        out,
        model=args.model,
        thinking=args.thinking,
        pace_s=args.pace,
    )
    print(json.dumps(stats))
    if args.recheck:
        print(json.dumps(self_consistency(read_jsonl(args.qrels), read_jsonl(out))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
