"""AUD-03 — forced word alignment, on the CPU.

``AudioSpec`` requires per-scene word timings that are ordered and do not
overlap. The engine estimate in ``tts.even_word_timings`` spreads words by
character count; it is a placeholder. This module replaces it with times read
off the waveform.

Two steps, deliberately separate:

1. **transcribe.** a small Whisper model (``faster-whisper``) returns the words
   it heard with start and end times. It is not trusted as text — it is trusted
   only as a clock. The audio is decoded here, not by the library's PyAV path,
   so a WAV and a pinned model are the only inputs.
2. **map.** the heard words are matched to the *script* words with a longest
   common subsequence on normalised tokens. ASR does not reproduce the script
   ("Switzerland" arrives as "Swit / Sir / Land", "82,000" as "eighty-two
   thousand"), so a plain zip would drift. Numbers are compared as values, not
   as strings, by reusing :mod:`factory.audio.numbers`.

An unmatched script word takes its time from the gap between its matched
neighbours, split by character length. When too few words match, the timings
are not usable and the aligner raises instead of returning a plausible lie.
"""

from __future__ import annotations

import re
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from ..contracts.audio import WordTiming
from .numbers import is_number_token, parse_token, parse_word_run

ASR_SAMPLE_RATE = 16_000
DEFAULT_MODEL = "tiny.en"
MIN_COVERAGE = 0.55
MIN_WORD_MS = 20
_STRIP = re.compile(r"^[^\w$%.-]+|[^\w$%.-]+$")


class AlignmentError(RuntimeError):
    """Alignment could not run, or its output is not trustworthy."""


@dataclass(frozen=True)
class AsrWord:
    """One word as the ASR heard it, in milliseconds."""

    text: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class Alignment:
    """The aligned scene, with the evidence used to produce it."""

    scene_id: str
    words: tuple[WordTiming, ...]
    transcript: str
    language: str
    model: str
    coverage: float
    duration_s: float
    runtime_s: float

    def to_json(self) -> dict[str, object]:
        return {
            "scene_id": self.scene_id,
            "model": self.model,
            "language": self.language,
            "coverage": round(self.coverage, 4),
            "duration_s": round(self.duration_s, 3),
            "runtime_s": round(self.runtime_s, 3),
            "transcript": self.transcript,
            "words": [w.model_dump() for w in self.words],
        }


def canonical(token: str) -> str:
    """A stable comparison key: lower case, no punctuation, numbers as values."""
    value = parse_token(token)
    if value is not None:
        return f"num:{value:g}"
    cleaned = _STRIP.sub("", token).lower()
    return cleaned or token.lower()


def _canonical_units(tokens: Sequence[str]) -> list[tuple[str, list[int]]]:
    """Group script tokens into comparison units, merging number runs."""
    units: list[tuple[str, list[int]]] = []
    index = 0
    while index < len(tokens):
        if is_number_token(tokens[index]):
            end = index
            run: list[str] = []
            while end < len(tokens) and is_number_token(tokens[end]):
                run.append(tokens[end])
                end += 1
            value = parse_word_run(run)
            if value is not None:
                units.append((f"num:{value:g}", list(range(index, end))))
                index = end
                continue
        units.append((canonical(tokens[index]), [index]))
        index += 1
    return units


def _canonical_asr(words: Sequence[AsrWord]) -> list[tuple[str, int, int]]:
    """The same grouping for ASR output, keeping the heard time span."""
    units: list[tuple[str, int, int]] = []
    index = 0
    while index < len(words):
        if is_number_token(words[index].text):
            end = index
            run: list[str] = []
            while end < len(words) and is_number_token(words[end].text):
                run.append(words[end].text)
                end += 1
            value = parse_word_run(run)
            if value is not None:
                start = min(w.start_ms for w in words[index:end])
                finish = max(w.end_ms for w in words[index:end])
                units.append((f"num:{value:g}", start, finish))
                index = end
                continue
        units.append((canonical(words[index].text), words[index].start_ms, words[index].end_ms))
        index += 1
    return units


def _lcs_pairs(left: Sequence[str], right: Sequence[str]) -> list[tuple[int, int]]:
    """Matched index pairs of a longest common subsequence. Deterministic."""
    rows, cols = len(left), len(right)
    table = [[0] * (cols + 1) for _ in range(rows + 1)]
    for i in range(rows):
        for j in range(cols):
            table[i + 1][j + 1] = (
                table[i][j] + 1
                if left[i] == right[j]
                else max(table[i][j + 1], table[i + 1][j])
            )
    pairs: list[tuple[int, int]] = []
    i, j = rows, cols
    while i > 0 and j > 0:
        if left[i - 1] == right[j - 1] and table[i][j] == table[i - 1][j - 1] + 1:
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif table[i - 1][j] >= table[i][j - 1]:
            i -= 1
        else:
            j -= 1
    pairs.reverse()
    return pairs


def align_words(
    script_text: str,
    heard: Sequence[AsrWord],
    duration_ms: int,
) -> tuple[tuple[WordTiming, ...], float]:
    """Map heard word times onto the script words. Returns timings and coverage."""
    script_words = script_text.split()
    if not script_words:
        raise AlignmentError("the scene has no narration to align")
    if duration_ms <= 0:
        raise AlignmentError("the WAV has no duration")
    if not heard:
        raise AlignmentError("the ASR heard no words in the scene audio")

    script_units = _canonical_units(script_words)
    heard_units = _canonical_asr(heard)
    pairs = _lcs_pairs([u[0] for u in script_units], [u[0] for u in heard_units])

    # Known times for the words whose unit matched.
    starts: list[int | None] = [None] * len(script_words)
    ends: list[int | None] = [None] * len(script_words)
    for script_index, heard_index in pairs:
        _, word_indexes = script_units[script_index]
        _, start_ms, end_ms = heard_units[heard_index]
        span = max(MIN_WORD_MS, end_ms - start_ms)
        share = max(MIN_WORD_MS, span // max(1, len(word_indexes)))
        cursor = start_ms
        for position, word_index in enumerate(word_indexes):
            last = position == len(word_indexes) - 1
            finish = end_ms if last else min(end_ms, cursor + share)
            next_end = max(cursor + MIN_WORD_MS, finish)
            starts[word_index] = cursor
            ends[word_index] = next_end
            cursor = next_end

    matched = sum(1 for value in starts if value is not None)
    coverage = matched / len(script_words)
    if coverage < MIN_COVERAGE:
        transcript = " ".join(w.text for w in heard)
        raise AlignmentError(
            f"only {matched} of {len(script_words)} script words were heard "
            f"({coverage:.0%}, need {MIN_COVERAGE:.0%}); the timings would be a guess. "
            f"Transcript: {transcript[:300]!r}"
        )

    _fill_gaps(script_words, starts, ends, duration_ms)
    _repair_order(starts, ends, duration_ms)
    timings = [
        WordTiming(word=word, start_ms=_value_or(starts[i], 0), end_ms=_value_or(ends[i], MIN_WORD_MS))
        for i, word in enumerate(script_words)
    ]
    return tuple(timings), coverage


def _fill_gaps(
    words: Sequence[str],
    starts: list[int | None],
    ends: list[int | None],
    duration_ms: int,
) -> None:
    """Give unmatched words the gap between their matched neighbours."""
    index = 0
    while index < len(words):
        if starts[index] is not None:
            index += 1
            continue
        run_end = index
        while run_end < len(words) and starts[run_end] is None:
            run_end += 1
        previous = _value_or(ends[index - 1], 0) if index > 0 else 0
        following = _value_or(starts[run_end], duration_ms) if run_end < len(words) else duration_ms
        span = max(len(words) * MIN_WORD_MS, following - previous)
        total_chars = sum(len(w) for w in words[index:run_end])
        cursor = previous
        for position in range(index, run_end):
            last = position == run_end - 1
            share = span - (cursor - previous) if last else max(
                MIN_WORD_MS, int(round(span * len(words[position]) / max(1, total_chars)))
            )
            next_end = min(following, cursor + max(MIN_WORD_MS, share))
            if next_end <= cursor:
                next_end = cursor + MIN_WORD_MS
            starts[position] = cursor
            ends[position] = next_end
            cursor = next_end
        index = run_end


def _value_or(value: int | None, default: int) -> int:
    return default if value is None else value


def _repair_order(starts: list[int | None], ends: list[int | None], duration_ms: int) -> None:
    """Clamp to the clip, remove overlaps, and make every word non-empty."""
    cursor = 0
    for index in range(len(starts)):
        start = _value_or(starts[index], cursor)
        end = _value_or(ends[index], start + MIN_WORD_MS)
        start = max(cursor, min(start, duration_ms - MIN_WORD_MS))
        end = max(start + MIN_WORD_MS, min(end, duration_ms))
        starts[index] = start
        ends[index] = end
        cursor = end


def wav_duration_ms(path: Path | str) -> int:
    try:
        with wave.open(str(path), "rb") as handle:
            rate = handle.getframerate()
            frames = handle.getnframes()
    except (OSError, wave.Error) as exc:
        raise AlignmentError(f"cannot read the WAV at {path}: {exc}") from exc
    if rate <= 0:
        raise AlignmentError(f"the WAV at {path} has no sample rate")
    return int(round(frames / rate * 1000))


def load_audio(path: Path | str) -> object:
    """Read a mono 16-bit WAV as float32 at the ASR rate, without PyAV."""
    try:
        import numpy as np
    except ImportError as exc:  # pragma: no cover - the venv ships numpy
        raise AlignmentError("alignment needs numpy: run `pip install numpy`") from exc
    try:
        with wave.open(str(path), "rb") as handle:
            rate = handle.getframerate()
            width = handle.getsampwidth()
            channels = handle.getnchannels()
            raw = handle.readframes(handle.getnframes())
    except (OSError, wave.Error) as exc:
        raise AlignmentError(f"cannot read the WAV at {path}: {exc}") from exc
    if width != 2:
        raise AlignmentError(f"expected 16-bit PCM, got {width * 8}-bit")
    samples = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    if rate != ASR_SAMPLE_RATE and len(samples) > 1:
        count = int(round(len(samples) * ASR_SAMPLE_RATE / rate))
        positions = np.linspace(0, len(samples) - 1, count)
        samples = np.interp(positions, np.arange(len(samples)), samples).astype("float32")
    return samples


class FasterWhisperAligner:
    """Whisper word timestamps on the CPU, behind one method."""

    def __init__(
        self,
        model_size: str = DEFAULT_MODEL,
        download_root: Path | str | None = None,
        device: str = "cpu",
        compute_type: str = "int8",
        language: str = "en",
    ) -> None:
        self.model_size = model_size
        self.download_root = str(download_root) if download_root else None
        self.device = device
        self.compute_type = compute_type
        self.language = language
        self._model: object | None = None

    @property
    def engine_version(self) -> str:
        try:
            import faster_whisper  # type: ignore[import-untyped]
        except ImportError:  # pragma: no cover - only when the extra is absent
            return "faster-whisper (not installed)"
        return f"faster-whisper {getattr(faster_whisper, '__version__', 'unknown')} / {self.model_size}"

    def _load(self) -> object:
        if self._model is not None:
            return self._model
        try:
            from faster_whisper import WhisperModel  # type: ignore[import-untyped]
        except ImportError as exc:
            raise AlignmentError(
                "alignment needs faster-whisper: run `pip install faster-whisper`"
            ) from exc
        try:
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                download_root=self.download_root,
            )
        except Exception as exc:  # noqa: BLE001 - the library raises many types
            raise AlignmentError(f"cannot load the ASR model {self.model_size!r}: {exc}") from exc
        return self._model

    def transcribe(self, wav_path: Path | str) -> tuple[tuple[AsrWord, ...], str]:
        audio = load_audio(wav_path)
        model = self._load()
        try:
            segments, _info = model.transcribe(  # type: ignore[attr-defined]
                audio, word_timestamps=True, language=self.language, vad_filter=False
            )
            words: list[AsrWord] = []
            texts: list[str] = []
            for segment in segments:
                texts.append(segment.text)
                for word in segment.words or ():
                    text = str(word.word).strip()
                    if not text:
                        continue
                    words.append(
                        AsrWord(
                            text=text,
                            start_ms=int(round(float(word.start) * 1000)),
                            end_ms=max(
                                int(round(float(word.start) * 1000)) + MIN_WORD_MS,
                                int(round(float(word.end) * 1000)),
                            ),
                        )
                    )
        except AlignmentError:
            raise
        except Exception as exc:  # noqa: BLE001 - the library raises many types
            raise AlignmentError(f"the ASR model failed on {wav_path}: {exc}") from exc
        return tuple(words), " ".join(texts).strip()

    def align(self, scene_id: str, wav_path: Path | str, script_text: str) -> Alignment:
        started = time.monotonic()
        words, transcript = self.transcribe(wav_path)
        duration_ms = wav_duration_ms(wav_path)
        timings, coverage = align_words(script_text, words, duration_ms)
        return Alignment(
            scene_id=scene_id,
            words=timings,
            transcript=transcript,
            language=self.language,
            model=self.model_size,
            coverage=coverage,
            duration_s=duration_ms / 1000,
            runtime_s=time.monotonic() - started,
        )


__all__ = [
    "Alignment",
    "AlignmentError",
    "AsrWord",
    "DEFAULT_MODEL",
    "FasterWhisperAligner",
    "MIN_COVERAGE",
    "align_words",
    "canonical",
    "load_audio",
    "wav_duration_ms",
]
