"""CMP-02 — Anti-demonetization policy checklist & citation/license audit manifest."""

from __future__ import annotations

import json
import os
import tempfile
from types import SimpleNamespace

import pytest

from factory.compliance.policy_gate import GateReport, PolicyCheck, PolicyGate

ROOT_TMP = None  # set per test via tmp_path


def _gate(licenses_path) -> PolicyGate:
    return PolicyGate(licenses_path=licenses_path)


def _render_spec(source_footer="Source: World Bank · 2026 · CC-BY-4.0",
                 asset_versions=None) -> SimpleNamespace:
    return SimpleNamespace(
        source_footer=source_footer,
        asset_versions=asset_versions or {
            "flags": "2026.10",
            "fonts": "inter-4.0",
            "geo": "ne-50m",
            "bgm": "2026.11",
            "sfx": "2026.11",
        },
    )


def _scenes(narration: str) -> list[SimpleNamespace]:
    return [SimpleNamespace(narration=narration)]


def test_source_overlay_present_passes(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {}, "content_id": {"dispute_ready": true}}')
    gate = _gate(licenses)
    check = gate.check_source_overlays(_render_spec())
    assert check.check == "source_overlay"
    assert check.passed is True


def test_source_overlay_missing_fails(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {}}')
    gate = _gate(licenses)
    check = gate.check_source_overlays(_render_spec(source_footer=""))
    assert check.passed is False
    assert "missing source footer" in check.detail


def test_analytical_commentary_long_passes(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {}}')
    gate = _gate(licenses)
    check = gate.check_analytical_commentary(
        _scenes("But actually, the data tells a different story than the headline suggests.")
    )
    assert check.passed is True


def test_analytical_commentary_short_fails(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {}}')
    gate = _gate(licenses)
    check = gate.check_analytical_commentary(_scenes("Hi."))
    assert check.passed is False


def test_provenance_manifest_all_declared_passes(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text(
        json.dumps(
            {
                "packs": {
                    "flags": {"commercial_use": True},
                    "fonts": {"commercial_use": True},
                    "geo": {"commercial_use": True},
                    "bgm": {"commercial_use": True},
                    "sfx": {"commercial_use": True},
                }
            }
        )
    )
    gate = _gate(licenses)
    check = gate.check_provenance_license_manifest(_render_spec())
    assert check.passed is True


def test_provenance_manifest_undeclared_fails(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {"flags": {"commercial_use": true}}}')
    gate = _gate(licenses)
    check = gate.check_provenance_license_manifest(_render_spec())
    assert check.passed is False
    assert "undeclared" in check.detail


def test_no_unsupported_claims_audit_ok(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {}}')
    gate = _gate(licenses)
    assert gate.check_no_unsupported_claims(True).passed is True
    assert gate.check_no_unsupported_claims(False).passed is False


def test_no_unlicensed_commercial_assets_passes(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text(
        json.dumps(
            {"packs": {"bgm": {"commercial_use": True}, "sfx": {"commercial_use": True}}}
        )
    )
    gate = _gate(licenses)
    assert gate.check_no_unlicensed_commercial_assets().passed is True


def test_no_unlicensed_commercial_assets_fails(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text(
        json.dumps(
            {"packs": {"bgm": {"commercial_use": False}, "sfx": {"commercial_use": True}}}
        )
    )
    gate = _gate(licenses)
    check = gate.check_no_unlicensed_commercial_assets()
    assert check.passed is False
    assert "bgm" in check.detail


def test_check_episode_all_pass() -> None:
    import tempfile, os
    d = tempfile.mkdtemp()
    licenses = os.path.join(d, "licenses.json")
    with open(licenses, "w") as f:
        f.write(
            json.dumps(
                {
                    "packs": {
                        "flags": {"commercial_use": True},
                        "fonts": {"commercial_use": True},
                        "geo": {"commercial_use": True},
                        "bgm": {"commercial_use": True},
                        "sfx": {"commercial_use": True},
                    },
                    "content_id": {"dispute_ready": True},
                }
            )
        )
    gate = _gate(licenses)
    report = gate.check_episode(
        episode_id="ep-001",
        render_spec=_render_spec(),
        scenes=_scenes("But actually, the data tells a different story than the headline."),
        fact_audit_ok=True,
    )
    assert isinstance(report, GateReport)
    assert report.passed is True
    assert report.episode_id == "ep-001"
    assert len(report.failed_checks) == 0


def test_check_episode_one_fail() -> None:
    d = tempfile.mkdtemp()
    licenses = os.path.join(d, "licenses.json")
    with open(licenses, "w") as f:
        f.write(
            json.dumps(
                {
                    "packs": {
                        "flags": {"commercial_use": True},
                        "fonts": {"commercial_use": True},
                        "geo": {"commercial_use": True},
                        "bgm": {"commercial_use": True},
                        "sfx": {"commercial_use": True},
                    },
                    "content_id": {"dispute_ready": True},
                }
            )
        )
    gate = _gate(licenses)
    report = gate.check_episode(
        episode_id="ep-002",
        render_spec=_render_spec(source_footer=""),
        scenes=_scenes("But actually, the data tells a different story than the headline."),
        fact_audit_ok=True,
    )
    assert report.passed is False
    assert len(report.failed_checks) == 1
    assert report.failed_checks[0].check == "source_overlay"


def test_citation_license_manifest_structure(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text(
        json.dumps(
            {
                "packs": {
                    "flags": {
                        "license": "Public domain",
                        "commercial_use": True,
                        "attribution_required": False,
                    },
                    "bgm": {
                        "license": "CC-BY-4.0",
                        "commercial_use": True,
                        "attribution_required": True,
                    },
                },
                "content_id": {"dispute_ready": True},
            }
        )
    )
    gate = _gate(licenses)
    manifest = gate.citation_license_manifest(
        episode_id="ep-001",
        render_spec=_render_spec(asset_versions={"flags": "2026.10", "bgm": "2026.11"}),
    )
    assert manifest["episode_id"] == "ep-001"
    assert manifest["policy"] == "anti-demonetization checklist (CMP-02)"
    assert manifest["dispute_ready"] is True
    assert set(manifest["asset_versions"]) == {"flags", "bgm"}
    assert manifest["licenses"]["flags"]["license"] == "Public domain"
    assert manifest["licenses"]["bgm"]["attribution_required"] is True
    assert manifest["audio"] is None


def test_citation_license_manifest_includes_audio(tmp_path) -> None:
    licenses = tmp_path / "licenses.json"
    licenses.write_text('{"packs": {}, "content_id": {"dispute_ready": true}}')
    gate = _gate(licenses)
    audio = SimpleNamespace(voice_id="voice-00", sample_rate=48000)
    manifest = gate.citation_license_manifest(
        episode_id="ep-001",
        render_spec=_render_spec(),
        audio_spec=audio,
    )
    assert manifest["audio"]["voice_id"] == "voice-00"
    assert manifest["audio"]["sample_rate"] == 48000
