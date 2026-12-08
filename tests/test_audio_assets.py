"""AUD-04 — Royalty-free BGM + micro-SFX library with license manifest.

At least 6 loopable BGM tracks + 15 crisp SFX stored in assets/ with
documented commercial licenses in assets/licenses.json.
"""

from __future__ import annotations

import json
import wave
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
BGM_DIR = ASSETS / "audio" / "bgm"
SFX_DIR = ASSETS / "audio" / "sfx"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_bgm_track_count_at_least_6() -> None:
    manifest = _load(BGM_DIR / "manifest.json")
    tracks = manifest["tracks"]
    assert len(tracks) >= 6, f"expected >=6 BGM tracks, got {len(tracks)}"


def test_sfx_count_at_least_15() -> None:
    manifest = _load(SFX_DIR / "manifest.json")
    sfx = manifest["sfx"]
    assert len(sfx) >= 15, f"expected >=15 SFX, got {len(sfx)}"


def test_bgm_files_exist_and_are_valid_wav() -> None:
    manifest = _load(BGM_DIR / "manifest.json")
    for track in manifest["tracks"]:
        wav = BGM_DIR / track["file"]
        assert wav.is_file(), f"missing BGM {track['file']}"
        with wave.open(str(wav), "rb") as w:
            assert w.getframerate() > 0
            assert w.getsampwidth() in (1, 2, 4)
            assert w.getnframes() > 0


def test_sfx_files_exist_and_are_valid_wav() -> None:
    manifest = _load(SFX_DIR / "manifest.json")
    for entry in manifest["sfx"]:
        wav = SFX_DIR / entry["file"]
        assert wav.is_file(), f"missing SFX {entry['file']}"
        with wave.open(str(wav), "rb") as w:
            assert w.getframerate() > 0
            assert w.getnframes() > 0


def test_bgm_tracks_document_loop_points() -> None:
    manifest = _load(BGM_DIR / "manifest.json")
    for track in manifest["tracks"]:
        assert "loop_start_s" in track and "loop_end_s" in track
        assert track["loop_end_s"] > track["loop_start_s"]
        assert track["license"]


def test_sfx_entries_document_type_and_license() -> None:
    manifest = _load(SFX_DIR / "manifest.json")
    for entry in manifest["sfx"]:
        assert entry["id"]
        assert entry["type"]
        assert entry["license"]


def test_license_manifest_documents_audio_packs_commercial_use() -> None:
    licenses = _load(ASSETS / "licenses.json")
    assert licenses["version"] == "1.0"
    packs = licenses["packs"]
    assert "bgm" in packs and "sfx" in packs
    assert packs["bgm"]["commercial_use"] is True
    assert packs["sfx"]["commercial_use"] is True
    assert packs["bgm"]["track_count"] >= 6
    assert packs["sfx"]["sfx_count"] >= 15
    assert licenses["content_id"]["dispute_ready"] is True
