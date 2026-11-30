"""Prompt invariants (core/prompts.py). The prompt TEXT is load-bearing and is not
asserted verbatim; these tests pin the rules that past bugs depended on."""

from __future__ import annotations

import pytest

import core.prompts as p
from tests.helpers import make_chunk

TONE_PROMPTS = {
    "SCHOLAR_SYSTEM": p.SCHOLAR_SYSTEM,
    "CRYPTIC_RESTRAINED": p.CRYPTIC_RESTRAINED,
    "CRYPTIC_STRONG": p.CRYPTIC_STRONG,
}


@pytest.mark.parametrize("name", TONE_PROMPTS)
def test_every_tone_says_the_interface_shows_images_automatically(name):
    """The 'I'm text-based, I can't show images' bug: the model must know the UI
    renders images itself."""
    text = TONE_PROMPTS[name].lower()
    assert "interface" in text and "image" in text and "automatically" in text


@pytest.mark.parametrize("name", TONE_PROMPTS)
def test_no_tone_claims_the_assistant_is_text_only(name):
    text = TONE_PROMPTS[name].lower()
    for phrase in ("text-based", "can't show images", "cannot show images", "unable to show"):
        assert phrase not in text


def test_cryptic_restrained_is_the_default_cryptic_voice():
    assert p.CRYPTIC_SYSTEM is p.CRYPTIC_RESTRAINED


@pytest.mark.parametrize(
    ("tone", "expected"),
    [
        ("scholar", p.SCHOLAR_SYSTEM),
        ("cryptic", p.CRYPTIC_RESTRAINED),
        ("unknown", p.SCHOLAR_SYSTEM),
    ],
)
def test_build_messages_picks_the_system_prompt_by_tone(tone, expected):
    messages = p.build_messages("q", [make_chunk("Radahn")], tone=tone)
    assert messages[0] == ("system", expected)


def test_strong_cryptic_variant_is_opt_in():
    messages = p.build_messages(
        "q", [make_chunk("Radahn")], tone="cryptic", cryptic_variant=p.CRYPTIC_STRONG
    )
    assert messages[0][1] is p.CRYPTIC_STRONG


def test_human_message_carries_history_roster_context_and_question_in_order():
    human = p.build_messages(
        "how many katanas?",
        [make_chunk("Uchigatana", raw_text="A katana.")],
        history="User: hi",
        enumerate_group="Katanas",
        roster=["Moonveil", "Uchigatana"],
    )[1][1]
    order = [
        human.index(s)
        for s in (
            "Recent conversation:",
            "COMPLETE LIST — Katanas: 2 total",
            "Wiki reference material:",
            "Player's question:",
        )
    ]
    assert order == sorted(order)
    assert "A katana." in human


def test_ranked_roster_announces_that_the_first_entry_is_the_answer():
    text = p.format_roster("Armor", ["Bull-Goat Set (50.0)", "Lionel's Set (48.5)"])
    assert text.startswith("RANKED LIST — Armor")
    assert "FIRST entry is the answer" in text


def test_roster_sample_is_capped_but_the_count_is_exact():
    text = p.format_roster("Talismans", [f"T{i}" for i in range(154)], max_show=15)
    assert "154 total" in text and "(15 of 154)" in text
