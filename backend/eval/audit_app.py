"""
backend/eval/audit_app.py

The maintainer's blind audit of the grader (eval/audit.py, rule G) in the browser: the same
sample and the same answer file as the terminal tool (round 2: eval/qrels/v2_audit2.jsonl,
never a unit shown in round 1), so the two can be mixed. It shows the grader's instructions
word for word and never the grader's grade or reason.

  cd backend
  uv run --with streamlit==1.68.0 streamlit run eval/audit_app.py
  # append `-- --out <scratch>.jsonl` to try it without touching the real answers
  # M4 spot audit (new units only): append `-- --qrels eval/qrels/v2_m4.jsonl
  #   --payloads <new payloads> --only-new-units <old payloads> --n 60
  #   --out eval/qrels/v2_m4_audit.jsonl`
  # M7a decision-model audit (a frozen sample, eval/dm_audit.py): append `-- --items
  #   eval/qrels/v2_m7a_dm_audit_items.json --payloads <m4c payloads> --qrels <each labels file>
  #   --out eval/qrels/v2_m7a_dm_audit.jsonl`
  # v6 holdout audit (two runs, two corpora; each pair shown from its own run's corpus):
  #   append `-- --set eval/sets/holdout1.json --qrels eval/qrels/holdout1.jsonl
  #   --base-lists <base run>/lists.jsonl --base-payloads <elden_ring payloads>
  #   --new-lists <new run>/lists.jsonl --new-arm rr_fu40_dmyes_p0_actual
  #   --new-payloads <final payloads> --seed 20261216 --out eval/qrels/holdout1_audit.jsonl`
  # v7 yes/no audit (eval/model_swap.py, a frozen sample over two question sets): see the
  #   command there; `--yes-no` asks only whether the passage states the answer (Y / N keys)

Keys: 0 / 1 / 2 grade, S skip, B back, N next unanswered. Streamlit is not a project
dependency: it stays out of uv.lock, so the evaluation's manifests stay clean. Settings
(localhost only, no usage stats) are in backend/.streamlit/config.toml.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # streamlit adds eval/, not backend/

import streamlit as st  # noqa: E402

from eval.audit import (  # noqa: E402
    AUDIT,
    EARLIER_AUDITS,
    N_AUDIT,
    add_two_run_options,
    answer_row,
    audited,
    last_actions,
    load_items,
    missing_two_run_options,
    next_open,
    passage,
    sample,
    two_run_draw,
    yes_no_row,
)
from eval.grade import INSTRUCTIONS, QRELS, YES_NO_QUESTION, read_jsonl  # noqa: E402
from eval.questionset import SET_V2, load_set  # noqa: E402
from eval.sections import DEFAULT_PAYLOADS, load_units  # noqa: E402

GRADE_BUTTONS = (
    (0, "0 · not useful"),
    (1, "1 · on topic, no answer"),
    (2, "2 · states the answer"),
)
YES_NO_BUTTONS = ((True, "Yes", "Y"), (False, "No", "N"))
FRESH_S = 120  # a labels file changed this recently may still be growing


def _args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--qrels", type=Path, action="append")
    ap.add_argument("--out", type=Path, default=AUDIT)
    ap.add_argument("--n", type=int, default=N_AUDIT)
    ap.add_argument("--set", type=Path, action="append", help="repeatable")
    ap.add_argument("--yes-no", action="store_true", help="v7: only yes / no")
    ap.add_argument("--payloads", type=Path, default=DEFAULT_PAYLOADS)
    ap.add_argument("--exclude", type=Path, action="append")
    ap.add_argument("--only-new-units", type=Path, metavar="OLD_PAYLOADS")
    ap.add_argument("--items", type=Path)
    add_two_run_options(ap)
    return ap.parse_known_args(sys.argv[1:])[0]


@st.cache_resource(show_spinner="Loading passages…")
def _units(payloads: str):
    return load_units(Path(payloads))[0]


@st.cache_resource
def _questions(paths: tuple[str, ...]) -> dict:
    return {q["id"]: q for p in paths for q in load_set(Path(p))["questions"]}


def _answer(items: list, out: Path, answer, row=answer_row) -> None:
    i = st.session_state.i
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row(items[i], answer)) + "\n")
    answered = {(r["qid"], r["unit"]) for r in read_jsonl(out)}
    st.session_state.i = next_open(items, answered, i + 1)


def _back() -> None:
    st.session_state.i = max(0, st.session_state.i - 1)


def _forward(items: list, out: Path) -> None:
    answered = {(r["qid"], r["unit"]) for r in read_jsonl(out)}
    st.session_state.i = next_open(items, answered, st.session_state.i + 1)


def _box(inner: str) -> str:
    return (
        '<div style="border:1px solid rgba(128,128,128,.4);border-radius:8px;padding:12px 14px">'
        f"{inner}</div>"
    )


def main() -> None:
    args = _args()
    qrels = args.qrels or [QRELS]
    sets = tuple(str(p) for p in args.set or [SET_V2])
    row = yes_no_row if args.yes_no else answer_row
    st.set_page_config(page_title="Grader audit", layout="centered")

    missing = missing_two_run_options(args)
    if missing:
        st.error(f"Two runs need {', '.join(missing)} as well.")
        return
    if "audit_items" not in st.session_state:  # drawn once per session, like the terminal tool
        st.session_state["audit_sides"] = {}
        if args.base_lists:
            items, sides = two_run_draw(
                [r for p in qrels for r in read_jsonl(p)],
                read_jsonl(args.base_lists),
                args.base_arm,
                read_jsonl(args.new_lists),
                args.new_arm,
                _questions(sets),
                n=args.n,
                seed=args.seed,
                exclude=audited(args.exclude) if args.exclude else frozenset(),
            )
            st.session_state["audit_items"], st.session_state["audit_sides"] = items, sides
        elif args.items:
            st.session_state["audit_items"] = load_items(args.items)
        else:
            old_units = _units(str(args.only_new_units)) if args.only_new_units else frozenset()
            st.session_state["audit_items"] = sample(
                [r for p in qrels for r in read_jsonl(p)],
                n=args.n,
                exclude=audited(args.exclude or EARLIER_AUDITS),
                old_units=old_units,
            )
    items: list = st.session_state["audit_items"]
    actions = last_actions(read_jsonl(args.out))
    if "i" not in st.session_state:
        st.session_state.i = next_open(items, set(actions), 0)
    i: int = st.session_state.i

    if any(p.exists() and time.time() - p.stat().st_mtime < FRESH_S for p in qrels):
        st.warning(
            "The grader's labels changed in the last two minutes: grading may still be running. "
            "The sample is drawn from the finished labels, so wait until grading is done."
        )
    if not items:
        st.error(f"No grader labels in {', '.join(p.name for p in qrels)}.")
        return

    done = sum(1 for it in items if it in actions)
    st.progress(done / len(items), text=f"{done} of {len(items)} answered")

    if i >= len(items):
        st.success(f"All {len(items)} passages answered. Saved to {args.out.name}.")
        st.button("Back", on_click=_back, shortcut="B")
        return

    qid, uid = items[i]
    side = st.session_state["audit_sides"].get(items[i])  # two runs: the corpus that listed it
    payloads = {"base": args.base_payloads, "new": args.new_payloads}.get(side, args.payloads)
    q, p = _questions(sets)[qid], passage(_units(str(payloads))[uid])
    st.caption(f"Passage {i + 1} of {len(items)}")
    if q.get("history"):
        st.html(
            _box(
                '<div style="opacity:.7;font-size:.85em">Conversation so far</div>'
                f'<div style="white-space:pre-wrap">{html.escape(q["history"])}</div>'
            )
        )
    st.html(f'<h3 style="margin:.4em 0">{html.escape(q["question"])}</h3>')
    st.html(
        _box(
            '<div style="opacity:.7;font-size:.85em">'
            f"Page: <b>{html.escape(p['title'])}</b> · Path: {html.escape(p['path'])} · "
            f"Section: <b>{html.escape(p['section'])}</b> · "
            f'<a href="{html.escape(p["url"])}" target="_blank" rel="noopener">wiki page</a></div>'
            '<div style="white-space:pre-wrap;margin-top:8px;max-height:50vh;overflow:auto">'
            f"{html.escape(p['text'])}</div>"
        )
    )

    previous = actions.get(items[i])
    if previous is not None:
        st.info(f"Your earlier answer: {'skipped' if previous == 'skip' else previous}")
    st.html(
        '<div style="opacity:.8;font-size:.9em;white-space:pre-wrap">'
        f"{html.escape(YES_NO_QUESTION if args.yes_no else INSTRUCTIONS)}</div>"
    )
    buttons = (
        [(answer, label, key, label.lower()) for answer, label, key in YES_NO_BUTTONS]
        if args.yes_no
        else [(grade, label, str(grade), grade) for grade, label in GRADE_BUTTONS]
    )
    for col, (answer, label, key, said) in zip(st.columns(len(buttons)), buttons, strict=True):
        col.button(
            label,
            on_click=_answer,
            args=(items, args.out, answer, row),
            shortcut=key,
            width="stretch",
            type="primary" if previous == said else "secondary",
        )
    nav = st.columns(3)
    nav[0].button("Skip", on_click=_answer, args=(items, args.out, None, row), shortcut="S")
    nav[1].button("Back", on_click=_back, shortcut="B", disabled=i == 0)
    nav[2].button(
        "Next unanswered",
        on_click=_forward,
        args=(items, args.out),
        shortcut="Right" if args.yes_no else "N",  # N answers "No" there
        disabled=previous is None,
    )


main()
