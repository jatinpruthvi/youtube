"""AUD-03 — the word aligner and the `align` verb."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory.audio.align import (
    Alignment,
    AlignmentError,
    AsrWord,
    align_words,
    canonical,
    wav_duration_ms,
)
from factory.audio.tts import StubTTSEngine
from factory.contracts.audio import SceneAudio
from factory.interfaces.cli import align_narration, check_audio

TEXT = "Switzerland looks ordinary, but it reaches the top of the table."
RECORDED_TEXT = "Switzerland looks ordinary — but it reaches the top of the table."


def heard_like_real_asr() -> tuple[AsrWord, ...]:
    """The shape tiny.en really returned: the country split into three pieces."""
    rows = [
        ("Swit,", 0, 500),
        ("Sir", 620, 740),
        ("Land", 740, 940),
        ("looks", 940, 1200),
        ("ordinary,", 1200, 1540),
        ("but", 2020, 2100),
        ("it", 2100, 2220),
        ("reaches", 2220, 2380),
        ("the", 2380, 2660),
        ("top", 2660, 2780),
        ("of", 2780, 2980),
        ("the", 2980, 3120),
        ("table.", 3120, 3240),
    ]
    return tuple(AsrWord(text=t, start_ms=s, end_ms=e) for t, s, e in rows)


def test_numbers_compare_as_values() -> None:
    assert canonical("82,000") == canonical("82000")
    assert canonical("Switzerland,") == "switzerland"
    assert canonical("the") != canonical("top")


def test_alignment_covers_every_script_word() -> None:
    words, coverage = align_words(TEXT, heard_like_real_asr(), 3370)
    assert len(words) == len(TEXT.split())
    assert coverage >= 0.7
    previous_end = -1
    for word in words:
        assert word.end_ms > word.start_ms
        assert word.start_ms >= previous_end
        previous_end = word.end_ms
    assert words[-1].end_ms <= 3370


def test_the_split_country_gets_the_opening_gap() -> None:
    words, _ = align_words(TEXT, heard_like_real_asr(), 3370)
    assert words[0].word == "Switzerland"
    assert words[0].start_ms == 0
    assert words[0].end_ms <= words[1].start_ms


def test_a_number_spoken_as_words_still_matches() -> None:
    script = "The share is 82,000 dollars."
    heard = (
        AsrWord("The", 0, 100),
        AsrWord("share", 100, 300),
        AsrWord("is", 300, 400),
        AsrWord("eighty", 400, 600),
        AsrWord("two", 600, 700),
        AsrWord("thousand", 700, 900),
        AsrWord("dollars.", 900, 1100),
    )
    words, coverage = align_words(script, heard, 1200)
    assert coverage == 1.0
    number = words[3]
    assert number.word == "82,000"
    assert (number.start_ms, number.end_ms) == (400, 900)


def test_the_result_is_a_valid_scene_audio() -> None:
    words, _ = align_words(TEXT, heard_like_real_asr(), 3370)
    scene = SceneAudio(
        scene_id="s01",
        wav_sha256="0" * 64,
        words=list(words),
    )
    assert len(scene.words) == len(words)


def test_too_little_speech_is_refused() -> None:
    with pytest.raises(AlignmentError, match="would be a guess"):
        align_words(TEXT, (AsrWord("Switzerland", 0, 500),), 3370)


def test_silence_is_refused() -> None:
    with pytest.raises(AlignmentError, match="heard no words"):
        align_words(TEXT, (), 3370)


def test_empty_script_is_refused() -> None:
    with pytest.raises(AlignmentError, match="no narration"):
        align_words("   ", heard_like_real_asr(), 3370)


def test_a_missing_wav_names_the_file(tmp_path: Path) -> None:
    with pytest.raises(AlignmentError, match="cannot read"):
        wav_duration_ms(tmp_path / "absent.wav")


class StubAligner:
    """A fixed transcript, so the CLI path runs without a model."""

    engine_version = "stub-asr/1"

    def __init__(self, words: tuple[AsrWord, ...], transcript: str) -> None:
        self._words = words
        self._transcript = transcript

    def align(self, scene_id: str, wav_path: Path | str, script_text: str) -> Alignment:
        duration_ms = wav_duration_ms(wav_path)
        timings, coverage = align_words(script_text, self._words, duration_ms)
        return Alignment(
            scene_id=scene_id,
            words=timings,
            transcript=self._transcript,
            language="en",
            model="stub",
            coverage=coverage,
            duration_s=duration_ms / 1000,
            runtime_s=0.0,
        )


def narration_wav(tmp_path: Path) -> Path:
    produced = StubTTSEngine().synthesize(TEXT, tmp_path / "s01.wav")
    return Path(produced.path)


def test_cli_align_writes_the_scene_json(tmp_path: Path) -> None:
    wav = narration_wav(tmp_path)
    out = tmp_path / "alignment"
    code, report = align_narration(
        scene_id="s01",
        wav_path=str(wav),
        output_dir=str(out),
        aligner=StubAligner(heard_like_real_asr(), TEXT),
    )
    assert code == 0, report
    written = json.loads((out / "s01.json").read_text(encoding="utf-8"))
    assert written["scene_id"] == "s01"
    assert len(written["words"]) == len(RECORDED_TEXT.split())
    assert {"word", "start_ms", "end_ms"} <= set(written["words"][0])


def test_cli_check_audio_passes_a_clean_read(tmp_path: Path) -> None:
    wav = narration_wav(tmp_path)
    aligner = StubAligner(heard_like_real_asr(), TEXT)
    code, report = check_audio(
        scene_id="s01", wav_path=str(wav), output_dir=str(tmp_path / "check"), aligner=aligner
    )
    assert code == 0, report
    assert report["ok"] is True
    assert report["numbers"]["spoken"] == []  # type: ignore[index]
    assert (tmp_path / "check" / "s01.json").is_file()


def test_cli_align_reports_a_missing_wav(tmp_path: Path) -> None:
    code, report = align_narration(
        scene_id="s01", wav_path=str(tmp_path / "none.wav"), output_dir=str(tmp_path)
    )
    assert code == 1
    assert "missing" in str(report["problems"])
