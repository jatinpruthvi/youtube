#!/usr/bin/env python3
"""Generate the placeholder BGM and SFX WAVs named in the audio manifests.

    python3 scripts/gen_audio_assets.py [--force]

``assets/audio/bgm/manifest.json`` and ``assets/audio/sfx/manifest.json`` name
the files the mixer expects, but ``*.wav`` is gitignored, so a fresh clone has
no audio and ``tests/test_audio_assets.py`` fails. This script writes one valid,
deterministic WAV per manifest entry before the tests run; the tests stay strict
about what is on disk.

The stems are placeholders (sine tones, not music). The manifests say so, and
the license packs stay "replace before launch" until a human pins real audio.

Stdlib only. Identical manifests always produce identical bytes.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import struct
import sys
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_RATE = 22_050
BGM_SECONDS = 6.0   # loop_end_s is 5.5 in the manifest, so 6s always holds it
SFX_SECONDS = 0.30


def _frequency(seed: str) -> float:
    """Stable tone frequency per asset id: 220-660 Hz."""
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    return 220.0 + (int(digest[:6], 16) % 440)


def _samples(frequency: float, seconds: float, fade: bool) -> list[int]:
    count = int(SAMPLE_RATE * seconds)
    out: list[int] = []
    for i in range(count):
        envelope = 1.0
        if fade:
            edge = min(i, count - 1 - i) / max(1.0, count * 0.1)
            envelope = min(1.0, edge)
        value = math.sin(2.0 * math.pi * frequency * i / SAMPLE_RATE) * 0.2 * envelope
        out.append(int(value * 32767))
    return out


def _write_wav(path: str, frequency: float, seconds: float, fade: bool) -> None:
    samples = _samples(frequency, seconds, fade)
    frames = struct.pack(f"<{len(samples)}h", *samples)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(frames)


def _manifest(path: str) -> dict:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    force = "--force" in args

    jobs: list[tuple[str, dict, float, bool]] = []
    bgm_dir = os.path.join(ROOT, "assets", "audio", "bgm")
    sfx_dir = os.path.join(ROOT, "assets", "audio", "sfx")
    for entry in _manifest(os.path.join(bgm_dir, "manifest.json"))["tracks"]:
        jobs.append((os.path.join(bgm_dir, entry["file"]), entry, BGM_SECONDS, False))
    for entry in _manifest(os.path.join(sfx_dir, "manifest.json"))["sfx"]:
        jobs.append((os.path.join(sfx_dir, entry["file"]), entry, SFX_SECONDS, True))

    written = kept = 0
    for path, entry, seconds, fade in jobs:
        if os.path.isfile(path) and not force:
            kept += 1
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        _write_wav(path, _frequency(entry["id"]), seconds, fade)
        written += 1

    print(f"audio assets: wrote {written}, kept {kept} under assets/audio/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
