"""AUD-02 — the pronunciation lexicon and the pause preprocessor."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory.audio.lexicon import Entry, Lexicon, LexiconError, PronunciationPreprocessor

ROOT = Path(__file__).resolve().parents[1]
LEXICON_PATH = ROOT / "config" / "audio" / "lexicon.json"

REQUIRED = ("Gini", "PPP", "OECD", "Liechtenstein", "Luxembourg", "CHF", "UAE")


@pytest.fixture(scope="module")
def lexicon() -> Lexicon:
    return Lexicon.load()


@pytest.fixture(scope="module")
def preprocessor(lexicon: Lexicon) -> PronunciationPreprocessor:
    return PronunciationPreprocessor(lexicon)


def test_lexicon_covers_at_least_100_terms(lexicon: Lexicon) -> None:
    assert len(lexicon) >= 100, f"expected >=100 terms, got {len(lexicon)}"
    assert lexicon.version


def test_lexicon_covers_the_named_tricky_terms(lexicon: Lexicon) -> None:
    missing = [term for term in REQUIRED if lexicon.lookup(term) is None]
    assert not missing, f"terms with no entry: {missing}"


def test_preprocessor_respells_a_country(preprocessor: PronunciationPreprocessor) -> None:
    result = preprocessor.process("Liechtenstein sells machinery.")
    assert "LIK-ten-styne" in result.plain
    assert "Liechtenstein" not in result.plain
    assert [a.term for a in result.applied] == ["Liechtenstein"]


def test_preprocessor_respects_word_boundaries(preprocessor: PronunciationPreprocessor) -> None:
    result = preprocessor.process("CHF-denominated debt, but not CHFX.")
    assert result.plain.startswith("swiss francs-denominated")
    assert "CHFX" in result.plain


def test_longest_term_wins_over_its_prefix(preprocessor: PronunciationPreprocessor) -> None:
    result = preprocessor.process("Measured in PPP$ per head.")
    assert "purchasing-power-parity dollars" in result.plain
    assert "purchasing power parity$" not in result.plain


def test_unknown_words_are_left_alone(preprocessor: PronunciationPreprocessor) -> None:
    text = "Ordinary words stay exactly as written."
    result = preprocessor.process(text)
    assert result.plain == text
    assert result.applied == ()
    assert result.changed is False


def test_ssml_carries_explicit_breaks(preprocessor: PronunciationPreprocessor) -> None:
    result = preprocessor.process("Growth fell, then rose.")
    assert result.breaks == 2
    assert result.ssml.count("<break time=") == 2
    assert '<break time="250ms"/>' in result.ssml
    assert '<break time="450ms"/>' in result.ssml


def test_a_decimal_point_is_not_a_sentence_break(preprocessor: PronunciationPreprocessor) -> None:
    result = preprocessor.process("It rose 3.5 percent.")
    assert result.breaks == 1


def test_blocked_terms_are_reported_not_guessed(preprocessor: PronunciationPreprocessor) -> None:
    entry = preprocessor.lexicon.lookup("CZK")
    assert entry is not None and entry.blocked is True
    result = preprocessor.process("Priced in CZK.")
    assert result.blocked == ("CZK",)


def test_processing_twice_changes_nothing_the_second_time(
    preprocessor: PronunciationPreprocessor,
) -> None:
    first = preprocessor.process("Gini and GDP moved.")
    second = preprocessor.process(first.plain)
    assert second.applied == ()


def test_a_malformed_entry_names_itself(tmp_path: Path) -> None:
    path = tmp_path / "lexicon.json"
    path.write_text(
        json.dumps({"version": "1.0", "entries": [{"term": "PPP", "spoken": ""}]}),
        encoding="utf-8",
    )
    with pytest.raises(LexiconError, match="spoken form"):
        Lexicon.load(path)


def test_a_duplicate_term_is_refused() -> None:
    with pytest.raises(LexiconError, match="duplicate"):
        Lexicon(version="1.0", entries=[Entry("PPP", "one"), Entry("PPP", "two")])


def test_a_lexicon_needs_a_version() -> None:
    with pytest.raises(LexiconError, match="version"):
        Lexicon(version="  ", entries=[Entry("PPP", "purchasing power parity")])


def test_the_default_file_is_valid_json_with_pauses() -> None:
    payload = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    assert payload["pauses_ms"][","] > 0
    assert payload["pauses_ms"]["."] > payload["pauses_ms"][","]
