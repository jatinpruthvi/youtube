"""AUD-01 — the CPU narration engine, hidden behind :class:`NarrationEngine`.

Piper is a small VITS voice that runs on one CPU core, so the audio path has a
real voice without the GPU worker (INF-01). The engine shells out to the
``piper`` command, reads its 22.05 kHz WAV, resamples to the 48 kHz the
``AudioSpec`` contract requires, and reports the model hash, the engine version
and the runtime. Audio is written once, to the target path.

Two guards matter:

* **the model hash is pinned.** ``config/audio/voices.json`` carries the
  ``asset_sha256`` of the locked voice. A different file is a different
  narrator, so the engine refuses it instead of drifting.
* **silence is a failure.** A speaker id can map to a quiet cluster; an output
  whose peak is near zero raises rather than passing a silent scene downstream.
"""

from __future__ import annotations

import array
import hashlib
import json
import shutil
import subprocess
import time
import wave
from dataclasses import dataclass
from pathlib import Path

from ..contracts.audio import SAMPLE_RATE
from .tts import Synthesis, TTSError, even_word_timings

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL = REPO_ROOT / "data" / "models" / "piper" / "en_US-libritts_r-medium.onnx"
VOICE_URL = (
    "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/libritts_r/medium/"
    "en_US-libritts_r-medium.onnx"
)
SYNTH_TIMEOUT_S = 180
VERSION_TIMEOUT_S = 15
HEADROOM_VOLUME = 0.85  # the model normalizes to full scale; leave ~1.5 dB
SILENCE_PEAK = 200  # ~ -44 dBFS; a quieter scene is not narration


class PiperError(TTSError):
    """The Piper engine is missing, the model is wrong, or it produced no speech."""


@dataclass(frozen=True)
class PiperModel:
    """The voice file as it sits on disk, with the facts the report needs."""

    path: Path
    config: Path
    sha256: str
    sample_rate: int
    speakers: int

    def to_json(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "sha256": self.sha256,
            "sample_rate": self.sample_rate,
            "speakers": self.speakers,
        }


def resample(frames: array.array, source_rate: int, target_rate: int) -> array.array:
    """Linear-interpolation resample of 16-bit mono frames. Stdlib only."""
    if source_rate == target_rate or not frames:
        return frames
    if source_rate <= 0 or target_rate <= 0:
        raise PiperError("sample rates must be positive")
    ratio = target_rate / source_rate
    out_len = int(round(len(frames) * ratio))
    out = array.array("h", bytes(2 * out_len))
    last = len(frames) - 1
    for index in range(out_len):
        position = index / ratio
        left = int(position)
        if left >= last:
            out[index] = frames[last]
            continue
        fraction = position - left
        value = frames[left] * (1.0 - fraction) + frames[left + 1] * fraction
        out[index] = int(round(value))
    return out


def peak_of(frames: array.array) -> int:
    return max((abs(sample) for sample in frames), default=0)


class PiperEngine:
    """Real speech on the CPU, behind the same seam as the GPU engines."""

    engine_id = "piper"
    production_ready = True

    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL,
        binary: str | None = None,
        speaker: int = 1,
        expected_sha256: str | None = None,
        volume: float = HEADROOM_VOLUME,
    ) -> None:
        self._model_path = Path(model_path)
        self._binary = binary
        self._speaker = speaker
        self._expected_sha256 = expected_sha256
        self._volume = volume
        self._model: PiperModel | None = None
        self._version: str | None = None

    # ---- discovery -----------------------------------------------------
    def _executable(self) -> str:
        candidate = self._binary or shutil.which("piper")
        if not candidate:
            raise PiperError(
                "the piper command was not found: install it with `pip install piper-tts`, "
                "or pass --piper <path to the piper executable>"
            )
        resolved = shutil.which(candidate) if not Path(candidate).is_absolute() else candidate
        if not resolved or not Path(resolved).exists():
            raise PiperError(f"the piper executable does not exist: {candidate}")
        return str(resolved)

    @property
    def model(self) -> PiperModel:
        if self._model is None:
            self._model = self._load_model()
        return self._model

    @property
    def engine_version(self) -> str:
        if self._version is None:
            result = subprocess.run(
                [self._executable(), "--version"],
                capture_output=True,
                text=True,
                timeout=VERSION_TIMEOUT_S,
                check=False,
            )
            text = (result.stdout or result.stderr).strip().splitlines()
            self._version = text[0] if text else "piper (version unknown)"
        return self._version

    def _load_model(self) -> PiperModel:
        path = self._model_path
        if not path.is_file():
            raise PiperError(
                f"the Piper voice is missing at {path}: download it from {VOICE_URL} "
                "and put the .onnx.json next to it"
            )
        config = path.with_suffix(path.suffix + ".json")
        try:
            payload = json.loads(config.read_text(encoding="utf-8"))
            sample_rate = int(payload["audio"]["sample_rate"])
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise PiperError(f"cannot read the Piper model config at {config}: {exc}") from exc
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if self._expected_sha256 and digest != self._expected_sha256:
            raise PiperError(
                f"the Piper voice at {path} has hash {digest}, but the locked voice pins "
                f"{self._expected_sha256}: a different file is a different narrator"
            )
        speakers = int(payload.get("num_speakers", 1))
        if not 0 <= self._speaker < max(1, speakers):
            raise PiperError(f"speaker {self._speaker} is outside the model's {speakers} speakers")
        return PiperModel(
            path=path,
            config=config,
            sha256=digest,
            sample_rate=sample_rate,
            speakers=speakers,
        )

    # ---- synthesis -----------------------------------------------------
    def synthesize(self, text: str, out_path: Path) -> Synthesis:
        if not text.split():
            raise PiperError("empty narration")
        model = self.model
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        native = target.with_name(target.stem + ".native.wav")
        started = time.monotonic()
        command = [
            self._executable(),
            "-m",
            str(model.path),
            "-c",
            str(model.config),
            "-s",
            str(self._speaker),
            "--volume",
            f"{self._volume}",
            "-f",
            str(native),
        ]
        try:
            result = subprocess.run(
                command,
                input=text,
                capture_output=True,
                text=True,
                timeout=SYNTH_TIMEOUT_S,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise PiperError(f"piper did not finish within {SYNTH_TIMEOUT_S}s") from exc
        finally:
            pass
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip().splitlines()
            raise PiperError(
                f"piper exited {result.returncode}: {detail[-1] if detail else 'no message'}"
            )
        if not native.is_file():
            raise PiperError(f"piper exited 0 but wrote no file at {native}")

        try:
            frames, source_rate = _read_mono(native)
            if not frames:
                raise PiperError("piper wrote an empty waveform")
            if peak_of(frames) < SILENCE_PEAK:
                raise PiperError(
                    f"piper produced silence for speaker {self._speaker}: "
                    "choose a speaker id that maps to a voice"
                )
            final = resample(frames, source_rate, SAMPLE_RATE)
            _write_mono(target, final, SAMPLE_RATE)
        finally:
            native.unlink(missing_ok=True)

        runtime_s = time.monotonic() - started
        data = target.read_bytes()
        seconds = len(final) / SAMPLE_RATE
        return Synthesis(
            path=target,
            sha256=hashlib.sha256(data).hexdigest(),
            sample_rate=SAMPLE_RATE,
            duration_s=seconds,
            words=even_word_timings(text, seconds),
            runtime_s=runtime_s,
        )


def _read_mono(path: Path) -> tuple[array.array, int]:
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        width = handle.getsampwidth()
        rate = handle.getframerate()
        raw = handle.readframes(handle.getnframes())
    if width != 2:
        raise PiperError(f"expected 16-bit audio, got {width * 8}-bit")
    frames = array.array("h", raw)
    if channels > 1:
        mono = array.array("h", (sum(frames[i : i + channels]) // channels for i in range(0, len(frames), channels)))
        return mono, rate
    return frames, rate


def _write_mono(path: Path, frames: array.array, rate: int) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(frames.tobytes())


__all__ = [
    "DEFAULT_MODEL",
    "PiperEngine",
    "PiperError",
    "PiperModel",
    "resample",
    "VOICE_URL",
]
