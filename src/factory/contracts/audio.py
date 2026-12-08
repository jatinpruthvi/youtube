"""AudioSpec — the voiceover and its forced alignment."""

from __future__ import annotations

from pydantic import Field, model_validator

from .base import HASH_PATTERN, Contract

SAMPLE_RATE = 48_000
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 0.1
TRUE_PEAK_CEILING = -1.0


class Loudness(Contract):
    contract_name = "Loudness"

    integrated_lufs: float = Field(ge=-24, le=-8)
    true_peak_dbtp: float = Field(le=0)

    @model_validator(mode="after")
    def _broadcast_target(self) -> "Loudness":
        if abs(self.integrated_lufs - TARGET_LUFS) > LUFS_TOLERANCE:
            raise ValueError(f"-14 LUFS ± {LUFS_TOLERANCE} is the target, got {self.integrated_lufs}")
        if self.true_peak_dbtp > TRUE_PEAK_CEILING:
            raise ValueError(f"true peak must be ≤ {TRUE_PEAK_CEILING} dBTP, got {self.true_peak_dbtp}")
        return self


class WordTiming(Contract):
    contract_name = "WordTiming"

    word: str = Field(min_length=1)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)


class SceneAudio(Contract):
    contract_name = "SceneAudio"

    scene_id: str = Field(pattern=r"^s\d{2,3}$")
    wav_sha256: str = Field(pattern=HASH_PATTERN)
    sample_rate: int = SAMPLE_RATE
    words: list[WordTiming] = Field(min_length=1)

    @model_validator(mode="after")
    def _aligned(self) -> "SceneAudio":
        if self.sample_rate != SAMPLE_RATE:
            raise ValueError(f"sample rate must be {SAMPLE_RATE}, got {self.sample_rate}")
        last_end = -1
        for w in self.words:
            if w.end_ms <= w.start_ms:
                raise ValueError(f"word {w.word!r} ends before it starts")
            if w.start_ms < last_end:
                raise ValueError(f"word {w.word!r} overlaps the previous one")
            last_end = w.end_ms
        return self


class AudioSpec(Contract):
    """Never carries an unaligned waveform: every scene has word timings."""

    contract_name = "AudioSpec"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    voice_id: str = Field(min_length=2)
    lexicon_version: str = Field(min_length=1)
    loudness: Loudness
    scenes: list[SceneAudio] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_scenes(self) -> "AudioSpec":
        ids = [s.scene_id for s in self.scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate scene audio")
        return self
