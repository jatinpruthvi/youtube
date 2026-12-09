"""AUD-01 — the CPU Piper engine, the resampler and the `narrate` verb."""

from __future__ import annotations

import array
import hashlib
import json
import shutil
import sys
import wave
from pathlib import Path

import pytest

from factory.audio.piper import DEFAULT_MODEL, VOICE_URL, PiperEngine, PiperError, resample
from factory.audio.tts import SAMPLE_RATE
from factory.interfaces.cli import narrate

TEXT = "Switzerland looks ordinary, but it reaches the top of the table."

FAKE_PIPER = '''#!{python}
import array, math, sys, wave

args = sys.argv[1:]
if "--version" in args:
    print("piper 9.9.9")
    raise SystemExit(0)
out = args[args.index("-f") + 1]
peak = {peak}
rate = 22050
text = sys.stdin.read()
seconds = max(0.2, len(text.split()) * 0.3)
frames = array.array(
    "h",
    (int(peak * math.sin(2 * math.pi * 180 * i / rate)) for i in range(int(rate * seconds))),
)
with wave.open(out, "wb") as handle:
    handle.setnchannels(1)
    handle.setsampwidth(2)
    handle.setframerate(rate)
    handle.writeframes(frames.tobytes())
'''


def fake_engine(tmp_path: Path, peak: int = 8000) -> tuple[PiperEngine, dict[str, object]]:
    """A model file, its config, and an executable that writes 22.05 kHz mono."""
    model = tmp_path / "voice.onnx"
    model.write_bytes(b"fake-model-bytes")
    (tmp_path / "voice.onnx.json").write_text(
        json.dumps({"audio": {"sample_rate": 22050}, "num_speakers": 2}), encoding="utf-8"
    )
    binary = tmp_path / "piper"
    binary.write_text(FAKE_PIPER.format(python=sys.executable, peak=peak), encoding="utf-8")
    binary.chmod(0o755)
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    engine = PiperEngine(model, binary=str(binary), speaker=1, expected_sha256=digest)
    return engine, {"model": model, "binary": binary, "sha256": digest}


def test_resample_raises_the_rate_and_keeps_the_shape() -> None:
    frames = array.array("h", [0, 1000, 2000, 3000, 4000] * 200)
    out = resample(frames, 22050, SAMPLE_RATE)
    assert len(out) == round(len(frames) * SAMPLE_RATE / 22050)
    assert max(abs(sample) for sample in out) == 4000


def test_resample_at_the_same_rate_is_a_copy() -> None:
    frames = array.array("h", [1, 2, 3])
    assert resample(frames, SAMPLE_RATE, SAMPLE_RATE) == frames


def test_the_engine_writes_a_48khz_wav(tmp_path: Path) -> None:
    engine, files = fake_engine(tmp_path)
    produced = engine.synthesize(TEXT, tmp_path / "s01.wav")
    assert produced.sample_rate == SAMPLE_RATE
    with wave.open(str(produced.path), "rb") as handle:
        assert handle.getframerate() == SAMPLE_RATE
        assert handle.getnchannels() == 1
        assert handle.getnframes() > 0
    assert produced.duration_s > 0.5
    assert produced.sha256 == hashlib.sha256(Path(produced.path).read_bytes()).hexdigest()
    assert produced.runtime_s > 0
    assert len(produced.words) == len(TEXT.split())


def test_the_intermediate_native_file_is_removed(tmp_path: Path) -> None:
    engine, _ = fake_engine(tmp_path)
    produced = engine.synthesize(TEXT, tmp_path / "s01.wav")
    leftovers = sorted(p.name for p in tmp_path.glob("*.native.wav"))
    assert leftovers == []
    assert Path(produced.path).name == "s01.wav"


def test_a_missing_model_names_the_download(tmp_path: Path) -> None:
    engine = PiperEngine(tmp_path / "absent.onnx", binary=sys.executable)
    with pytest.raises(PiperError, match="Piper voice is missing") as caught:
        engine.synthesize(TEXT, tmp_path / "s01.wav")
    assert VOICE_URL in str(caught.value)


def test_a_different_model_file_is_refused(tmp_path: Path) -> None:
    _, files = fake_engine(tmp_path)
    engine = PiperEngine(
        Path(str(files["model"])), binary=str(files["binary"]), expected_sha256="0" * 64
    )
    with pytest.raises(PiperError, match="different narrator"):
        engine.synthesize(TEXT, tmp_path / "s01.wav")


def test_a_missing_binary_names_the_install(tmp_path: Path) -> None:
    model = tmp_path / "voice.onnx"
    model.write_bytes(b"bytes")
    (tmp_path / "voice.onnx.json").write_text(
        json.dumps({"audio": {"sample_rate": 22050}, "num_speakers": 2}), encoding="utf-8"
    )
    engine = PiperEngine(model, binary=str(tmp_path / "no-such-piper"))
    with pytest.raises(PiperError, match="does not exist"):
        engine.synthesize(TEXT, tmp_path / "s01.wav")


def test_silence_is_a_failure(tmp_path: Path) -> None:
    engine, _ = fake_engine(tmp_path, peak=0)
    with pytest.raises(PiperError, match="silence"):
        engine.synthesize(TEXT, tmp_path / "s01.wav")


def test_the_engine_version_is_reported(tmp_path: Path) -> None:
    engine, _ = fake_engine(tmp_path)
    assert engine.engine_version == "piper 9.9.9"


def test_the_locked_voice_pins_the_piper_model() -> None:
    payload = json.loads(Path("config/audio/voices.json").read_text(encoding="utf-8"))
    locked = payload["locked_voice"]
    assert locked["engine"] == "piper"
    assert len(locked["asset_sha256"]) == 64
    assert "LibriTTS-R" in locked["attribution"]


def test_cli_narrate_writes_a_wav_and_a_report(tmp_path: Path) -> None:
    engine, files = fake_engine(tmp_path)
    voices = tmp_path / "voices.json"
    voices.write_text(
        json.dumps(
            {
                "locked_voice": {
                    "voice_id": "narrator-en-doc-01",
                    "engine": "piper",
                    "licensed": True,
                    "asset_sha256": files["sha256"],
                    "speaker": 1,
                    "attribution": "LibriTTS-R (CC BY 4.0)",
                }
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "narration"
    code, report = narrate(
        scene_id="s01",
        output_dir=str(out),
        model_path=str(files["model"]),
        piper_binary=str(files["binary"]),
        voices_path=str(voices),
    )
    assert code == 0, report
    assert report["ok"] is True
    audio = report["audio"]
    assert audio["sample_rate"] == SAMPLE_RATE  # type: ignore[index]
    assert Path(audio["path"]).is_file()  # type: ignore[index]
    report_file = out / "narration_report.json"
    assert report_file.is_file()
    assert json.loads(report_file.read_text(encoding="utf-8"))["scene_id"] == "s01"
    assert engine.engine_version == "piper 9.9.9"


def test_cli_narrate_reports_a_missing_scene(tmp_path: Path) -> None:
    code, report = narrate(scene_id="s99", output_dir=str(tmp_path), voices_path="config/audio/voices.json")
    assert code == 1
    assert "s99" in str(report["problems"])


@pytest.mark.skipif(
    shutil.which("piper") is None or not DEFAULT_MODEL.is_file(),
    reason="needs the piper command and the downloaded voice model",
)
def test_real_piper_produces_speech(tmp_path: Path) -> None:
    engine = PiperEngine(DEFAULT_MODEL, speaker=1)
    produced = engine.synthesize(TEXT, tmp_path / "real.wav")
    with wave.open(str(produced.path), "rb") as handle:
        assert handle.getframerate() == SAMPLE_RATE
        frames = array.array("h", handle.readframes(handle.getnframes()))
    assert max(abs(sample) for sample in frames) > 1000
