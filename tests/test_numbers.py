"""AUD-06 — the spoken-number normaliser and the fact diff."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory.audio.numbers import (
    audit_spoken_numbers,
    is_number_token,
    numbers_in,
    parse_token,
    parse_word_run,
)

GOLDEN = Path("tests/fixtures/audio/numbers.json")


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("82,000", 82000.0),
        ("$3.5", 3.5),
        ("12%", 12.0),
        ("-4.2", -4.2),
    ],
)
def test_figures_read_as_values(text: str, value: float) -> None:
    assert parse_token(text) == pytest.approx(value)


@pytest.mark.parametrize(
    ("words", "value"),
    [
        (["eighty", "two", "thousand"], 82000.0),
        (["three", "point", "five"], 3.5),
        (["one", "point", "two", "billion"], 1.2e9),
        (["one", "hundred", "and", "five"], 105.0),
        (["minus", "four"], -4.0),
        (["a", "million"], 1e6),
    ],
)
def test_word_runs_read_as_values(words: list[str], value: float) -> None:
    assert parse_word_run(words) == pytest.approx(value)


def test_the_golden_fixture_holds() -> None:
    payload = json.loads(GOLDEN.read_text(encoding="utf-8"))
    for case in payload["cases"]:
        text = str(case["text"])
        value = parse_token(text) if " " not in text else parse_word_run(text.split())
        if case["value"] is None:
            assert value is None, f"{case['text']!r} should not read as a number"
            continue
        assert value == pytest.approx(case["value"]), case["text"]


def test_numbers_in_text_keeps_reading_order() -> None:
    found = numbers_in("It grew 3.5 percent to reach 1.2 billion dollars in 2024.")
    assert [n.value for n in found] == pytest.approx([3.5, 1.2e9, 2024.0])


def test_a_number_word_inside_prose_is_found() -> None:
    found = numbers_in("The top ten countries add eighty-two thousand people.")
    assert [n.value for n in found] == pytest.approx([10.0, 82000.0])


def test_a_sentence_without_numbers_returns_nothing() -> None:
    assert numbers_in("Switzerland looks ordinary but it reaches the top.") == ()


def test_number_tokens_are_recognised() -> None:
    assert is_number_token("82,000")
    assert is_number_token("three")
    assert not is_number_token("Switzerland")


def test_a_matching_transcript_passes() -> None:
    audit = audit_spoken_numbers(
        "GDP per person is 82,000 dollars.",
        "GDP per person is eighty-two thousand dollars.",
        (82000.0,),
    )
    assert audit.ok, audit.to_json()
    assert audit.spoken == pytest.approx((82000.0,))
    assert audit.heard == pytest.approx((82000.0,))


def test_a_misread_number_fails_both_ways() -> None:
    audit = audit_spoken_numbers(
        "GDP per person is 82,000 dollars.",
        "GDP per person is eighty-two hundred dollars.",
        (82000.0,),
    )
    assert not audit.ok
    kinds = {finding.kind for finding in audit.findings}
    assert kinds == {"missing", "extra"}
    assert 8200.0 in [f.value for f in audit.findings]
    assert 82000.0 in [f.value for f in audit.findings]


def test_a_number_missing_from_the_speech_fails() -> None:
    audit = audit_spoken_numbers("It rose 12 percent.", "It rose.")
    assert not audit.ok
    assert [f.kind for f in audit.findings] == ["missing"]


def test_a_number_that_was_never_written_fails() -> None:
    audit = audit_spoken_numbers("It rose sharply.", "It rose 12 percent.")
    assert not audit.ok
    assert [f.kind for f in audit.findings] == ["extra"]


def test_a_number_outside_the_fact_ledger_fails() -> None:
    audit = audit_spoken_numbers("It rose 12 percent.", "It rose 12 percent.", (7.0,))
    assert not audit.ok
    assert [f.kind for f in audit.findings] == ["ungrounded"]


def test_a_number_inside_the_fact_tolerance_passes() -> None:
    audit = audit_spoken_numbers("It rose 12 percent.", "It rose 12 percent.", (12.4,))
    assert audit.ok, audit.to_json()


def test_no_numbers_on_either_side_passes() -> None:
    audit = audit_spoken_numbers("Switzerland is at the top.", "Switzerland is at the top.", (1.0,))
    assert audit.ok
    assert audit.spoken == ()
