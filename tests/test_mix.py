"""AUD-05 — the mixer, the ducking and the -14 LUFS master."""

from __future__ import annotations

import wave
from pathlib import Path

import pytest

from factory.audio.mix import (
    MixError,
    SfxCue,
    ffmpeg_binary,
    measure_loudness,
    mix_episode,
)
from factory.audio.tts import write_tone
from factory.contracts.audio import SAMPLE_RATE


def _ffmpeg_or_skip() -> str:
    try:
        return ffmpeg_binary()
    except MixError as exc:  # pragma: no cover - depends on the machine
        pytest.skip(str(exc))
        raise


def test_missing_narration_is_refused(tmp_path: Path) -> None:
    with pytest.raises(MixError, match="missing"):
        mix_episode([tmp_path / "none.wav"], tmp_path / "master.wav")


def test_no_scenes_is_refused(tmp_path: Path) -> None:
    with pytest.raises(MixError, match="at least one"):
        mix_episode([], tmp_path / "master.wav")


def test_a_missing_bgm_names_the_file(tmp_path: Path) -> None:
    _ffmpeg_or_skip()
    voice = tmp_path / "s01.wav"
    write_tone(voice, 1.0)
    with pytest.raises(MixError, match="BGM file is missing"):
        mix_episode([voice], tmp_path / "master.wav", bgm=tmp_path / "no-bgm.wav")


def test_the_master_hits_minus_fourteen_lufs(tmp_path: Path) -> None:
    _ffmpeg_or_skip()
    voice = tmp_path / "s01.wav"
    write_tone(voice, 3.0, 220.0)
    music = tmp_path / "bgm.wav"
    write_tone(music, 1.0, 110.0)
    effect = tmp_path / "sfx.wav"
    write_tone(effect, 0.4, 880.0)

    result = mix_episode(
        [voice],
        tmp_path / "master.wav",
        bgm=music,
        sfx=[SfxCue(path=effect, at_ms=800)],
    )

    assert result.path.is_file()
    assert result.sha256
    assert result.bgm is True
    assert result.sfx_count == 1
    assert abs(result.loudness.integrated_lufs - (-14.0)) <= 0.5
    assert result.loudness.true_peak_dbtp <= -1.0
    assert result.duration_s == pytest.approx(3.0, abs=0.05)
    with wave.open(str(result.path), "rb") as handle:
        assert handle.getframerate() == SAMPLE_RATE
        assert handle.getnchannels() == 1
        assert handle.getsampwidth() == 2


def test_several_scenes_are_concatenated(tmp_path: Path) -> None:
    _ffmpeg_or_skip()
    first = tmp_path / "s01.wav"
    second = tmp_path / "s02.wav"
    write_tone(first, 1.0, 200.0)
    write_tone(second, 1.0, 300.0)
    result = mix_episode([first, second], tmp_path / "master.wav")
    assert result.duration_s == pytest.approx(2.0, abs=0.05)
    assert result.bgm is False


def test_measure_loudness_reads_a_tone(tmp_path: Path) -> None:
    _ffmpeg_or_skip()
    tone = tmp_path / "tone.wav"
    write_tone(tone, 2.0)
    measured = measure_loudness(tone)
    assert measured.integrated_lufs < 0
    assert measured.true_peak_dbtp <= 0
