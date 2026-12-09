"""AUD-05 — the FFmpeg mixer and the -14 LUFS master.

The narration is the master clock. The music ducks under it, the SFX land on
frame times taken from the alignment, and the result is mastered to the
broadcast target that ``AudioSpec`` already requires: -14 LUFS integrated and
no true peak above -1 dBTP.

The loudness work is a measured gain, not a guess. Pass one measures the mix
with ``loudnorm``. Pass two applies the gain with a peak limiter at -2 dBFS and
measures the written file. If the result is more than 0.1 LU from -14, the gain
is corrected and applied again, up to six passes. A master that still misses
the target raises; it is never written with a pass label it does not have.

The limiter is there because narration is already close to full scale. A pure
gain that respected -1 dBTP would stop at about -14.6 LUFS; the limiter buys
the last half LU.

FFmpeg is found on ``PATH``, through ``FACTORY_FFMPEG``, or from the static
binary that ``imageio-ffmpeg`` ships. That last path is what makes this run on
a CPU-only machine.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from ..contracts.audio import SAMPLE_RATE, TARGET_LUFS, TRUE_PEAK_CEILING

DEFAULT_TIMEOUT_S = 600
ACCEPT_LU = 0.5
CONTRACT_LU = 0.1
LIMITER_LIMIT = 0.794  # -2 dBFS sample peak, so the true peak stays under -1
MAX_MASTER_PASSES = 6
_JSON_BLOCK = re.compile(r"\{[^{}]*\"input_i\"[^{}]*\}", re.DOTALL)
_AUDIO_FORMAT = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=mono"


class MixError(RuntimeError):
    """The mix or the mastering failed, or the master missed the target."""


@dataclass(frozen=True)
class SfxCue:
    """One sound effect, placed at a time in the scene."""

    path: Path
    at_ms: int
    gain_db: float = -8.0


@dataclass(frozen=True)
class LoudnessMeasurement:
    integrated_lufs: float
    true_peak_dbtp: float
    lra: float
    threshold: float

    def to_json(self) -> dict[str, float]:
        return {
            "integrated_lufs": round(self.integrated_lufs, 2),
            "true_peak_dbtp": round(self.true_peak_dbtp, 2),
            "lra": round(self.lra, 2),
            "threshold": round(self.threshold, 2),
        }


@dataclass(frozen=True)
class MixResult:
    path: Path
    sha256: str
    duration_s: float
    loudness: LoudnessMeasurement
    bgm: bool
    sfx_count: int
    runtime_s: float
    passes: int

    def to_json(self) -> dict[str, object]:
        return {
            "path": str(self.path),
            "sha256": self.sha256,
            "duration_s": round(self.duration_s, 3),
            "loudness": self.loudness.to_json(),
            "bgm": self.bgm,
            "sfx_count": self.sfx_count,
            "runtime_s": round(self.runtime_s, 3),
            "passes": self.passes,
        }


def ffmpeg_binary() -> str:
    """The first usable FFmpeg: the env var, PATH, then the static wheel."""
    configured = os.environ.get("FACTORY_FFMPEG")
    if configured:
        if not Path(configured).is_file():
            raise MixError(f"FACTORY_FFMPEG points at a missing file: {configured}")
        return configured
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg  # type: ignore[import-untyped]

        bundled = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # noqa: BLE001 - the wheel is optional
        raise MixError(
            "ffmpeg was not found: install it (`apt install ffmpeg`), set FACTORY_FFMPEG, "
            "or `pip install imageio-ffmpeg`"
        ) from exc
    if not Path(bundled).is_file():
        raise MixError(f"the bundled ffmpeg is missing: {bundled}")
    return bundled


def _run(binary: str, args: Sequence[str], timeout: int = DEFAULT_TIMEOUT_S) -> str:
    try:
        result = subprocess.run(
            [binary, "-hide_banner", "-nostdin", "-y", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise MixError(f"ffmpeg did not finish within {timeout}s") from exc
    if result.returncode != 0:
        tail = (result.stderr or result.stdout or "").strip().splitlines()
        raise MixError(f"ffmpeg exited {result.returncode}: {tail[-1] if tail else 'no message'}")
    return result.stderr or ""


def measure_loudness(path: Path | str, binary: str | None = None) -> LoudnessMeasurement:
    """EBU R128 measurement of a file, through ffmpeg's loudnorm meter."""
    tool = binary or ffmpeg_binary()
    stderr = _run(
        tool,
        [
            "-i",
            str(path),
            "-af",
            f"loudnorm=I={TARGET_LUFS}:TP={TRUE_PEAK_CEILING}:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
    )
    matches = _JSON_BLOCK.findall(stderr)
    if not matches:
        raise MixError(f"ffmpeg printed no loudness measurement for {path}")
    payload = json.loads(matches[-1])
    try:
        return LoudnessMeasurement(
            integrated_lufs=float(payload["input_i"]),
            true_peak_dbtp=float(payload["input_tp"]),
            lra=float(payload["input_lra"]),
            threshold=float(payload["input_thresh"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise MixError(f"the loudness measurement for {path} is incomplete: {exc}") from exc


def wav_seconds(path: Path | str) -> float:
    try:
        with wave.open(str(path), "rb") as handle:
            rate = handle.getframerate()
            frames = handle.getnframes()
    except (OSError, wave.Error) as exc:
        raise MixError(f"cannot read the WAV at {path}: {exc}") from exc
    if rate <= 0:
        raise MixError(f"the WAV at {path} has no sample rate")
    return frames / rate


def _concat_list(scenes: Sequence[Path], folder: Path) -> Path:
    listing = folder / "scenes.txt"
    lines = [f"file '{path.resolve().as_posix()}'" for path in scenes]
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return listing


def _filter_graph(scene_count: int, sfx: Sequence[SfxCue], bgm: bool) -> tuple[list[str], str]:
    """Inputs: narration (0), BGM (1 if present), then one input per SFX."""
    filters = [f"[0:a]{_AUDIO_FORMAT}[voice]"]
    index = 1
    if bgm:
        filters.append(f"[{index}:a]{_AUDIO_FORMAT}[bgm]")
        filters.append(
            "[bgm][voice]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=400[ducked]"
        )
        filters.append("[voice][ducked]amix=inputs=2:normalize=0:duration=first[base0]")
        index += 1
    else:
        filters.append("[voice]anull[base0]")

    current = "base0"
    for number, cue in enumerate(sfx):
        filters.append(
            f"[{index}:a]{_AUDIO_FORMAT},volume={cue.gain_db}dB,"
            f"adelay={max(0, cue.at_ms)}|{max(0, cue.at_ms)}[sfx{number}]"
        )
        filters.append(
            f"[{current}][sfx{number}]amix=inputs=2:normalize=0:duration=first[base{number + 1}]"
        )
        current = f"base{number + 1}"
        index += 1
    return filters, current


def _encode_args(filters: Sequence[str], label: str, out_path: Path) -> list[str]:
    return [
        "-filter_complex",
        ";".join([*filters, f"[{label}]anull[out]"]),
        "-map",
        "[out]",
        "-ar",
        str(SAMPLE_RATE),
        "-ac",
        "1",
        "-c:a",
        "pcm_s16le",
        str(out_path),
    ]


def mix_episode(
    scenes: Sequence[Path | str],
    out_path: Path | str,
    bgm: Path | str | None = None,
    sfx: Sequence[SfxCue] = (),
    bgm_gain_db: float = -22.0,
    binary: str | None = None,
    timeout: int = DEFAULT_TIMEOUT_S,
) -> MixResult:
    """Mix the narration, duck the music, place the SFX, and master to -14 LUFS."""
    if not scenes:
        raise MixError("an episode needs at least one narration scene")
    paths = [Path(p) for p in scenes]
    for path in paths:
        if not path.is_file():
            raise MixError(f"narration file is missing: {path}")
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tool = binary or ffmpeg_binary()
    started = time.monotonic()
    passes = 0

    with tempfile.TemporaryDirectory(prefix="factory-mix-") as folder:
        temp = Path(folder)
        inputs: list[str] = []
        if len(paths) == 1:
            inputs += ["-i", str(paths[0])]
        else:
            inputs += ["-f", "concat", "-safe", "0", "-i", str(_concat_list(paths, temp))]
        if bgm:
            music = Path(bgm)
            if not music.is_file():
                raise MixError(f"the BGM file is missing: {music}")
            inputs += ["-stream_loop", "-1", "-i", str(music)]
        for cue in sfx:
            if not cue.path.is_file():
                raise MixError(f"the SFX file is missing: {cue.path}")
            inputs += ["-i", str(cue.path)]

        mix_filters, label = _filter_graph(len(paths), sfx, bool(bgm))
        premaster = temp / "premaster.wav"
        _run(tool, [*inputs, *_encode_args(mix_filters, label, premaster)], timeout=timeout)
        passes += 1
        measured = measure_loudness(premaster, tool)

        loudness = measured.integrated_lufs
        gain_db = 0.0
        final = measured
        for _attempt in range(MAX_MASTER_PASSES):
            gain_db += TARGET_LUFS - loudness
            _run(
                tool,
                [
                    "-i",
                    str(premaster),
                    "-af",
                    f"volume={gain_db:.3f}dB,"
                    f"alimiter=limit={LIMITER_LIMIT}:level=false:attack=5:release=50",
                    "-ar",
                    str(SAMPLE_RATE),
                    "-ac",
                    "1",
                    "-c:a",
                    "pcm_s16le",
                    str(target),
                ],
                timeout=timeout,
            )
            passes += 1
            final = measure_loudness(target, tool)
            loudness = final.integrated_lufs
            if abs(loudness - TARGET_LUFS) <= CONTRACT_LU and final.true_peak_dbtp <= TRUE_PEAK_CEILING:
                break

    duration = wav_seconds(target)
    if abs(final.integrated_lufs - TARGET_LUFS) > ACCEPT_LU:
        raise MixError(
            f"the master is {final.integrated_lufs:.2f} LUFS, outside the "
            f"{ACCEPT_LU} LU acceptance band around {TARGET_LUFS}"
        )
    if final.true_peak_dbtp > TRUE_PEAK_CEILING:
        raise MixError(
            f"the master peaks at {final.true_peak_dbtp:.2f} dBTP, above the "
            f"{TRUE_PEAK_CEILING} dBTP ceiling"
        )
    if abs(final.integrated_lufs - TARGET_LUFS) > CONTRACT_LU:
        raise MixError(
            f"the master is {final.integrated_lufs:.2f} LUFS; AudioSpec needs "
            f"{TARGET_LUFS} ± {CONTRACT_LU} and no peak above {TRUE_PEAK_CEILING} dBTP"
        )
    data = target.read_bytes()
    return MixResult(
        path=target,
        sha256=hashlib.sha256(data).hexdigest(),
        duration_s=duration,
        loudness=final,
        bgm=bool(bgm),
        sfx_count=len(sfx),
        runtime_s=time.monotonic() - started,
        passes=passes,
    )


__all__ = [
    "ACCEPT_LU",
    "CONTRACT_LU",
    "LoudnessMeasurement",
    "MixError",
    "MixResult",
    "SfxCue",
    "ffmpeg_binary",
    "measure_loudness",
    "mix_episode",
    "wav_seconds",
]
