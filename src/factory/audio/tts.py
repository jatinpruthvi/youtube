"""AUD-01 — the narration engine seam, with a deterministic offline engine.

The real engines (MeloTTS, Kokoro-82M, Azure neural) need the GPU worker or a
paid key, so none of them runs here. What exists is the seam they plug into:

* :class:`NarrationEngine` — one method, ``synthesize(text, out_path)``, plus
  ``engine_id`` and ``production_ready``. A real engine is an adapter behind
  this protocol; the router does not know its name.
* :class:`StubTTSEngine` — a deterministic 48 kHz tone generator with even
  word timings. It exists so the chain after the voiceover (AudioSpec, mix,
  render) can be built and tested before a GPU exists. It is *not* a voice:
  ``production_ready`` is False, and the router records which engine spoke.
* :class:`TTSRouter` — tries the locked voice on the primary engine and falls
  back only to an engine that is explicitly priced. A missing licence, an
  unpinned asset hash, or a term with no verified pronunciation **blocks**;
  the router never swaps the narrator silently, because a different voice is a
  different product.

Word timings from the stub are even, not forced-aligned. AUD-03 replaces them
with WhisperX output; the contract (``AudioSpec``) is the same either way.
"""

from __future__ import annotations

import array
import hashlib
import json
import math
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, Sequence, runtime_checkable

from ..contracts.audio import SAMPLE_RATE, AudioSpec, Loudness, SceneAudio, WordTiming

DEFAULT_VOICES = Path(__file__).resolve().parents[3] / "config" / "audio" / "voices.json"
SECONDS_PER_WORD = 0.4  # the stub's only pacing rule: 150 words per minute
MIN_SECONDS = 0.3
TONE_HZ = 220.0
AMPLITUDE = 0.05


class TTSError(RuntimeError):
    """Narration could not be produced."""


class VoiceError(TTSError):
    """The locked voice is unusable: no licence, or no pinned asset hash."""


class PronunciationBlocked(TTSError):
    """A term has no verified pronunciation. This blocks; it never switches voice."""


@dataclass(frozen=True)
class Synthesis:
    """What one engine produced for one scene."""

    path: Path
    sha256: str
    sample_rate: int
    duration_s: float
    words: tuple[WordTiming, ...]
    runtime_s: float = 0.0


@runtime_checkable
class NarrationEngine(Protocol):
    engine_id: str
    production_ready: bool

    @property
    def engine_version(self) -> str: ...

    def synthesize(self, text: str, out_path: Path) -> Synthesis: ...


def write_tone(path: Path | str, seconds: float, frequency: float = TONE_HZ) -> None:
    """Write a mono 48 kHz 16-bit WAV. Same arguments, same bytes."""
    frames = max(1, int(round(SAMPLE_RATE * seconds)))
    samples = array.array(
        "h",
        (int(32767 * AMPLITUDE * math.sin(2.0 * math.pi * frequency * i / SAMPLE_RATE)) for i in range(frames)),
    )
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(samples.tobytes())


def even_word_timings(text: str, duration_s: float) -> tuple[WordTiming, ...]:
    """Spread words across the clip in proportion to their length.

    A placeholder for AUD-03. It is monotonic and non-overlapping, which is
    what ``AudioSpec`` checks, and it is honest about being an estimate.
    """
    words = text.split()
    if not words:
        return ()
    total_chars = sum(len(w) for w in words)
    span_ms = int(round(duration_s * 1000))
    cursor = 0
    timings: list[WordTiming] = []
    for index, word in enumerate(words):
        last = index == len(words) - 1
        share = span_ms - cursor if last else max(60, int(round(span_ms * len(word) / total_chars)))
        start = cursor
        end = start + max(1, share)
        timings.append(WordTiming(word=word, start_ms=start, end_ms=end))
        cursor = end
    return tuple(timings)


@dataclass(frozen=True)
class Voice:
    """The locked narrator. One voice per channel, by decision."""

    voice_id: str
    engine: str
    licensed: bool = False
    asset_sha256: str | None = None
    speaker: int = 1
    attribution: str = ""

    @classmethod
    def from_config(cls, path: Path | str | None = None) -> "Voice":
        source = Path(path) if path else DEFAULT_VOICES
        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
            locked = payload["locked_voice"]
        except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
            raise VoiceError(f"cannot read the locked voice from {source}: {exc}") from exc
        return cls(
            voice_id=str(locked["voice_id"]),
            engine=str(locked["engine"]),
            licensed=bool(locked.get("licensed", False)),
            asset_sha256=locked.get("asset_sha256"),
            speaker=int(locked.get("speaker", 1)),
            attribution=str(locked.get("attribution", "")),
        )

    def require(self, engine: NarrationEngine) -> None:
        """Raise rather than narrate in the wrong voice with the wrong rights."""
        if not self.voice_id.strip():
            raise VoiceError("the locked voice has no voice id")
        if not self.licensed:
            raise VoiceError(f"voice {self.voice_id!r} has no recorded commercial licence")
        if engine.production_ready and not self.asset_sha256:
            raise VoiceError(
                f"engine {engine.engine_id!r} is production-ready but voice {self.voice_id!r} "
                "has no pinned asset hash: pin the hash before a published episode"
            )


class StubTTSEngine:
    """Deterministic tones, not speech. For tests and pipeline wiring only."""

    engine_id = "stub-tone"
    engine_version = "stub-tone/1"
    production_ready = False

    def __init__(self, fail_terms: Sequence[str] = ()) -> None:
        self._fail_terms = tuple(fail_terms)

    def synthesize(self, text: str, out_path: Path) -> Synthesis:
        if not text.split():
            raise TTSError("empty narration")
        for term in self._fail_terms:
            if term in text:
                raise TTSError(f"stub engine was told to fail on {term!r}")
        seconds = max(MIN_SECONDS, len(text.split()) * SECONDS_PER_WORD)
        write_tone(out_path, seconds)
        data = Path(out_path).read_bytes()
        return Synthesis(
            path=Path(out_path),
            sha256=hashlib.sha256(data).hexdigest(),
            sample_rate=SAMPLE_RATE,
            duration_s=seconds,
            words=even_word_timings(text, seconds),
        )


@dataclass(frozen=True)
class Narration:
    """One scene of narration, with the engine that produced it on the record."""

    scene_id: str
    path: Path
    sha256: str
    sample_rate: int
    duration_s: float
    words: tuple[WordTiming, ...]
    engine_id: str
    fallback_from: str | None = None
    runtime_s: float = 0.0


class TTSRouter:
    """The locked voice, the engine order, and the fallback rules."""

    def __init__(
        self,
        engines: Sequence[NarrationEngine],
        voice: Voice,
        prices: Mapping[str, float] | None = None,
        allow_fallback: bool = True,
    ) -> None:
        if not engines:
            raise TTSError("no narration engine is configured")
        self._engines = list(engines)
        self._voice = voice
        self._prices = dict(prices or {})
        self._allow_fallback = allow_fallback

    def synthesize(
        self,
        scene_id: str,
        text: str,
        out_dir: Path | str,
        flagged: Sequence[str] = (),
    ) -> Narration:
        if not text.split():
            raise TTSError(f"scene {scene_id} has no narration")
        if flagged:
            raise PronunciationBlocked(
                f"scene {scene_id} uses {', '.join(sorted(flagged))}, which has no verified "
                "pronunciation: fix the lexicon instead of switching voice"
            )
        target = Path(out_dir) / f"{scene_id}.wav"
        failures: list[str] = []
        for index, engine in enumerate(self._engines):
            self._voice.require(engine)
            try:
                produced = engine.synthesize(text, target)
            except TTSError as exc:
                failures.append(f"{engine.engine_id}: {exc}")
                following = self._engines[index + 1] if index + 1 < len(self._engines) else None
                if not self._allow_fallback:
                    raise TTSError(
                        f"the primary engine {engine.engine_id!r} failed and fallback is off: {exc}"
                    ) from exc
                if following is None:
                    break
                if following.engine_id not in self._prices:
                    raise TTSError(
                        f"fallback engine {following.engine_id!r} has no recorded price: "
                        "an unpriced fallback is not allowed"
                    ) from exc
                continue
            return Narration(
                scene_id=scene_id,
                path=produced.path,
                sha256=produced.sha256,
                sample_rate=produced.sample_rate,
                duration_s=produced.duration_s,
                words=produced.words,
                engine_id=engine.engine_id,
                fallback_from=self._engines[0].engine_id if index > 0 else None,
                runtime_s=produced.runtime_s,
            )
        raise TTSError("every narration engine failed: " + "; ".join(failures))


def assemble_audio_spec(
    episode_id: str,
    voice: Voice,
    lexicon_version: str,
    narrations: Sequence[Narration],
) -> AudioSpec:
    """Build the boundary contract from the per-scene results."""
    if not narrations:
        raise TTSError("an episode needs at least one narrated scene")
    return AudioSpec(
        episode_id=episode_id,
        voice_id=voice.voice_id,
        lexicon_version=lexicon_version,
        loudness=Loudness(integrated_lufs=-14.0, true_peak_dbtp=-1.5),
        scenes=[
            SceneAudio(
                scene_id=n.scene_id,
                wav_sha256=n.sha256,
                sample_rate=n.sample_rate,
                words=list(n.words),
            )
            for n in narrations
        ],
    )


def wav_frames(path: Path | str) -> int:
    """How many frames a WAV holds. Used by the tests; cheap and explicit."""
    with wave.open(str(path), "rb") as handle:
        return int(handle.getnframes())


__all__ = [
    "Narration",
    "NarrationEngine",
    "PronunciationBlocked",
    "StubTTSEngine",
    "Synthesis",
    "TTSError",
    "TTSRouter",
    "Voice",
    "VoiceError",
    "assemble_audio_spec",
    "even_word_timings",
    "wav_frames",
    "write_tone",
]
