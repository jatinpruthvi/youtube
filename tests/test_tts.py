"""AUD-01 — the narration seam and the deterministic offline engine."""

from __future__ import annotations

import hashlib
import tempfile
import wave
from pathlib import Path

import pytest

from factory.audio.tts import (
    DEFAULT_VOICES,
    NarrationEngine,
    PronunciationBlocked,
    StubTTSEngine,
    TTSError,
    TTSRouter,
    Voice,
    VoiceError,
    assemble_audio_spec,
    even_word_timings,
)
from factory.contracts.audio import SAMPLE_RATE, AudioSpec

TEXT = "Liechtenstein has the highest gross domestic product per person in Europe."


class FakeEngine:
    """Records that it was called, so a "no fallback" test can prove it was not."""

    production_ready = False
    engine_version = "fake/1"

    def __init__(self, engine_id: str, fail: bool = False) -> None:
        self.engine_id = engine_id
        self.fail = fail
        self.calls = 0

    def synthesize(self, text: str, out_path: Path):
        self.calls += 1
        if self.fail:
            raise TTSError("engine unavailable")
        return StubTTSEngine().synthesize(text, out_path)


def locked_voice(**overrides: object) -> Voice:
    values: dict[str, object] = {"voice_id": "narrator-en-doc-01", "engine": "melotts", "licensed": True}
    values.update(overrides)
    return Voice(**values)  # type: ignore[arg-type]


def test_stub_writes_a_48khz_wav(tmp_path: Path) -> None:
    produced = StubTTSEngine().synthesize(TEXT, tmp_path / "s01.wav")
    assert produced.sample_rate == SAMPLE_RATE
    with wave.open(str(produced.path), "rb") as handle:
        assert handle.getframerate() == SAMPLE_RATE
        assert handle.getnchannels() == 1
        assert handle.getnframes() > 0
    assert produced.duration_s > 0


def test_stub_output_is_deterministic(tmp_path: Path) -> None:
    first = StubTTSEngine().synthesize(TEXT, tmp_path / "a.wav")
    second = StubTTSEngine().synthesize(TEXT, tmp_path / "b.wav")
    assert first.sha256 == second.sha256
    assert first.sha256 == hashlib.sha256(Path(first.path).read_bytes()).hexdigest()


def test_word_timings_are_ordered_and_do_not_overlap() -> None:
    timings = even_word_timings(TEXT, 4.0)
    assert len(timings) == len(TEXT.split())
    previous_end = -1
    for timing in timings:
        assert timing.start_ms >= previous_end
        assert timing.end_ms > timing.start_ms
        previous_end = timing.end_ms


def test_even_timings_of_empty_text_are_empty() -> None:
    assert even_word_timings("   ", 2.0) == ()


def test_router_assembles_a_valid_audio_spec(tmp_path: Path) -> None:
    voice = locked_voice()
    router = TTSRouter([StubTTSEngine()], voice)
    narration = router.synthesize("s01", TEXT, tmp_path)
    spec = assemble_audio_spec("episode-001", voice, "1.0", [narration])
    assert isinstance(spec, AudioSpec)
    assert spec.voice_id == voice.voice_id
    assert spec.scenes[0].wav_sha256 == narration.sha256
    assert spec.lexicon_version == "1.0"


def test_an_unlicensed_voice_blocks(tmp_path: Path) -> None:
    router = TTSRouter([StubTTSEngine()], locked_voice(licensed=False))
    with pytest.raises(VoiceError, match="licence"):
        router.synthesize("s01", TEXT, tmp_path)


def test_a_production_engine_needs_a_pinned_asset_hash(tmp_path: Path) -> None:
    engine = FakeEngine("azure-neural")
    engine.production_ready = True  # type: ignore[misc]
    router = TTSRouter([engine], locked_voice())
    with pytest.raises(VoiceError, match="pinned asset hash"):
        router.synthesize("s01", TEXT, tmp_path)
    assert engine.calls == 0


def test_a_flagged_term_blocks_before_any_engine_runs(tmp_path: Path) -> None:
    engine = FakeEngine("melotts")
    router = TTSRouter([engine], locked_voice())
    with pytest.raises(PronunciationBlocked, match="CZK"):
        router.synthesize("s01", TEXT, tmp_path, flagged=["CZK"])
    assert engine.calls == 0


def test_a_failed_primary_falls_back_to_a_priced_engine(tmp_path: Path) -> None:
    primary = FakeEngine("melotts", fail=True)
    alternate = FakeEngine("kokoro")
    router = TTSRouter([primary, alternate], locked_voice(), prices={"kokoro": 0.0})
    narration = router.synthesize("s01", TEXT, tmp_path)
    assert narration.engine_id == "kokoro"
    assert narration.fallback_from == "melotts"
    assert primary.calls == 1 and alternate.calls == 1


def test_fallback_off_raises_instead_of_switching_voice(tmp_path: Path) -> None:
    router = TTSRouter(
        [FakeEngine("melotts", fail=True), FakeEngine("kokoro")],
        locked_voice(),
        prices={"kokoro": 0.0},
        allow_fallback=False,
    )
    with pytest.raises(TTSError, match="fallback is off"):
        router.synthesize("s01", TEXT, tmp_path)


def test_an_unpriced_fallback_is_refused(tmp_path: Path) -> None:
    router = TTSRouter(
        [FakeEngine("melotts", fail=True), FakeEngine("kokoro")],
        locked_voice(),
    )
    with pytest.raises(TTSError, match="no recorded price"):
        router.synthesize("s01", TEXT, tmp_path)


def test_every_engine_failing_reports_each_one(tmp_path: Path) -> None:
    router = TTSRouter(
        [FakeEngine("melotts", fail=True), FakeEngine("kokoro", fail=True)],
        locked_voice(),
        prices={"kokoro": 0.0},
    )
    with pytest.raises(TTSError) as caught:
        router.synthesize("s01", TEXT, tmp_path)
    message = str(caught.value)
    assert "melotts" in message and "kokoro" in message


def test_empty_narration_is_refused(tmp_path: Path) -> None:
    router = TTSRouter([StubTTSEngine()], locked_voice())
    with pytest.raises(TTSError, match="no narration"):
        router.synthesize("s01", "   ", tmp_path)


def test_no_engine_is_refused() -> None:
    with pytest.raises(TTSError, match="no narration engine"):
        TTSRouter([], locked_voice())


def test_the_locked_voice_config_loads() -> None:
    voice = Voice.from_config(DEFAULT_VOICES)
    assert voice.voice_id
    assert voice.engine
    assert voice.licensed is True


def test_the_stub_is_not_a_production_engine() -> None:
    assert StubTTSEngine.production_ready is False
    assert isinstance(StubTTSEngine(), NarrationEngine)


def test_a_missing_voices_file_names_the_path(tmp_path: Path) -> None:
    with pytest.raises(VoiceError, match="cannot read"):
        Voice.from_config(tmp_path / "missing.json")


def test_assembly_needs_at_least_one_scene() -> None:
    with pytest.raises(TTSError, match="at least one"):
        assemble_audio_spec("episode-001", locked_voice(), "1.0", [])


def test_temporary_directory_is_usable() -> None:
    with tempfile.TemporaryDirectory() as folder:
        produced = StubTTSEngine().synthesize("One short line.", Path(folder) / "s01.wav")
        assert Path(produced.path).is_file()
