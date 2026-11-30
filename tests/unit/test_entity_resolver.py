"""Entity resolver regressions against the real gazetteer (backend/core/data).

The resolver's job is RECALL: get the intended entity into the shortlist; the
router's Call 2 supplies precision. The phonetic (Metaphone) scorer is LOCKED
because it is what puts Malenia into the shortlist for the typo "Melania".
"""

from __future__ import annotations

import pytest

import core.entity_resolver as er


@pytest.fixture(scope="module")
def resolver() -> er.EntityResolver:
    return er.EntityResolver()


def names(cands: list[tuple[str, float]]) -> list[str]:
    return [n for n, _ in cands]


def test_phonetic_typo_melania_reaches_malenia(resolver):
    """LOCKED: without the Metaphone scorer, Malenia drops out of the shortlist."""
    cands = dict(resolver.resolve("Melania"))
    assert cands.get("Malenia") == 100.0
    assert "Melina" in cands  # homophone: Call 2 disambiguates with the question


@pytest.mark.parametrize(
    ("mention", "expected"),
    [
        ("radan", "Radahn"),
        ("bloodhounds fang", "Bloodhound's Fang"),
        ("Placidusax", "Dragonlord Placidusax"),
    ],
)
def test_common_typos_resolve_to_the_top_candidate(resolver, mention, expected):
    assert resolver.resolve(mention)[0][0] == expected


@pytest.mark.parametrize(
    ("mention", "expected"),
    [
        ("marika", "Queen Marika"),
        ("godrick", "Godrick the grafted"),
        ("Malekith", "Maliketh, the Black Blade"),
        ("moonveil", "Moonveil"),
    ],
)
def test_partial_and_misspelt_names_are_in_the_shortlist(resolver, mention, expected):
    assert expected in names(resolver.resolve(mention))


def test_shortlist_respects_size_and_score_floor(resolver):
    cands = resolver.resolve("ranni", shortlist=3)
    assert len(cands) <= 3
    assert all(score >= er.SCORE_FLOOR for _, score in cands)


@pytest.mark.parametrize("mention", ["", "   "])
def test_blank_mentions_resolve_to_nothing(resolver, mention):
    assert resolver.resolve(mention) == []


def test_best_returns_the_single_top_name(resolver):
    assert resolver.best("radan") == "Radahn"


def test_consonant_skeleton_fallback_groups_homophones(monkeypatch):
    """Without jellyfish the fallback key must still group Melania with Malenia."""
    monkeypatch.setattr(er, "_HAVE_JELLYFISH", False)
    assert er._phonetic_key("Melania") == er._phonetic_key("Malenia")
    assert er._phonetic_key("") == ""


def test_missing_gazetteer_fails_loudly(tmp_path):
    with pytest.raises(FileNotFoundError):
        er.EntityResolver(gazetteer_path=tmp_path / "nope.json")
