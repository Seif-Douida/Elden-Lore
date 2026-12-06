"""Question set v2 (eval/questionset.py): schema checks, seeded stratified split, corpus check."""

import copy
from collections import Counter
from pathlib import Path

from eval.questionset import SET_V2, assign_splits, check_corpus, load_set, validate


def q(id, kind="passage", intent="lore", **over):
    base = {
        "id": id,
        "question": f"question {id}",
        "source": "user",
        "kind": kind,
        "split": "dev",
        "tags": [],
        "gold": {
            "needs_retrieval": kind != "no_retrieval",
            "entity_focus": [],
            "intent": intent,
            "enumerate_group": None,
        },
    }
    base.update(over)
    return base


def doc(*questions):
    return {"name": "v2", "split_seed": 1, "changelog": [], "questions": list(questions)}


def test_a_well_formed_set_has_no_errors():
    assert validate(doc(q("a"), q("b", kind="no_retrieval", intent=None))) == []


def test_duplicate_ids_are_reported():
    assert any("duplicate" in e for e in validate(doc(q("a"), q("a"))))


def test_unknown_kind_and_intent_are_reported():
    errors = validate(doc(q("a", kind="roster_ish"), q("b", intent="trivia")))
    assert any("kind" in e for e in errors) and any("intent" in e for e in errors)


def test_no_retrieval_questions_need_no_retrieval_and_no_entities():
    bad = q("a", kind="no_retrieval", intent=None)
    bad["gold"]["needs_retrieval"] = True
    bad["gold"]["entity_focus"] = ["Malenia"]
    assert len(validate(doc(bad))) == 2


def test_history_must_be_a_user_then_assistant_turn():
    good = q("a", history="User: Who is Malenia?\nAssistant: Miquella's twin.")
    bad = q("b", history="Who is Malenia? Miquella's twin.")
    assert validate(doc(good)) == []
    assert any("history" in e for e in validate(doc(bad)))


def test_a_group_is_only_allowed_on_roster_questions():
    bad = q("a", intent="summary")
    bad["gold"]["enumerate_group"] = "Katanas"
    assert any("enumerate_group" in e for e in validate(doc(bad)))


def test_split_must_be_dev_or_test():
    assert any("split" in e for e in validate(doc(q("a", split=None))))


def test_splits_are_stratified_and_deterministic():
    questions = [q(f"l{i}") for i in range(9)] + [q(f"d{i}", intent="drops") for i in range(3)]
    splits = assign_splits(questions, seed=20261203)
    assert splits == assign_splits(copy.deepcopy(questions), seed=20261203)
    by_stratum = Counter((s, i[0]) for i, s in splits.items())
    assert by_stratum[("dev", "l")] == 6 and by_stratum[("test", "l")] == 3
    assert by_stratum[("dev", "d")] == 2 and by_stratum[("test", "d")] == 1


def test_a_single_question_stratum_goes_to_dev():
    assert assign_splits([q("only", intent="dialogue")], seed=1) == {"only": "dev"}


def test_check_corpus_flags_unknown_entities_and_groups():
    rows = [
        {"entities": ["Malenia Blade of Miquella"], "breadcrumb": ["Bosses"]},
        {"entities": ["Katanas"], "breadcrumb": ["Weapons", "Katanas", "Armor"]},
    ]
    good = q("a", kind="roster", intent="summary")
    good["gold"]["enumerate_group"] = "Armor Sets"  # " Sets" → breadcrumb "Armor"
    good2 = q("b")
    good2["gold"]["entity_focus"] = ["Malenia Blade of Miquella"]
    bad = q("c", kind="roster", intent="summary")
    bad["gold"]["entity_focus"] = ["Malenia"]
    bad["gold"]["enumerate_group"] = "Swords"
    assert check_corpus(doc(good, good2), rows) == []
    assert len(check_corpus(doc(bad), rows)) == 2


def test_the_committed_v2_set_is_valid():
    assert Path(SET_V2).exists()
    assert validate(load_set(SET_V2)) == []


def test_the_committed_holdout_set_is_valid_and_held_out():
    """The holdout (written 2026-12-06, before the search milestone's tuning): 40 questions,
    every one in `test`, none sharing its text with v2."""
    holdout = load_set(Path(SET_V2).with_name("holdout1.json"))
    assert validate(holdout) == []
    questions = holdout["questions"]
    assert len(questions) == 40
    assert {x["split"] for x in questions} == {"test"}
    v2_texts = {x["question"].strip().lower() for x in load_set(SET_V2)["questions"]}
    assert not {x["question"].strip().lower() for x in questions} & v2_texts
