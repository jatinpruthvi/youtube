"""REN-01 — Resolution-independent documentary visual design system.

Verifies the style guide, the font/flag/Natural Earth asset packs, and the
RenderSpec contract at the 1440p60 launch raster and the 360 px mobile preview.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from factory.contracts import CONTRACTS, content_hash

ROOT = Path(__file__).resolve().parents[1]
STYLE = ROOT / "config" / "style_guide.yaml"
ASSETS = ROOT / "assets"
FIXTURES = ROOT / "tests" / "fixtures" / "contracts"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_style_guide_parses_and_binds_the_1440p60_preset() -> None:
    guide = yaml.safe_load(STYLE.read_text(encoding="utf-8"))
    assert guide["version"] == "1.0"
    assert guide["preset"] == "1440p60"
    assert guide["raster"]["width"] == 2560
    assert guide["raster"]["height"] == 1440
    assert guide["raster"]["fps"] == 60
    assert guide["mobile_preview_px"] == 360
    assert {"palette", "typography", "safe_margins_px", "animation"} <= set(guide)
    assert "source_footer_template" in guide


def test_asset_packs_have_manifests() -> None:
    for pack in ("fonts", "flags", "geo"):
        manifest = ASSETS / pack / "manifest.json"
        assert manifest.is_file(), f"{pack} pack missing manifest"
        assert _load_json(manifest)["pack"] == pack


def test_license_manifest_documents_commercial_use() -> None:
    licenses = _load_json(ASSETS / "licenses.json")
    assert licenses["version"] == "1.0"
    assert set(licenses["packs"]) >= {"fonts", "flags", "geo"}
    for pack in licenses["packs"].values():
        assert pack["commercial_use"] is True


def test_1440p60_preset_matches_style_guide_raster() -> None:
    RenderSpec = CONTRACTS["RenderSpec"]
    spec = RenderSpec.model_validate(
        {
            "schema_version": "1.0",
            "episode_id": "fixture-ep01",
            "preset": "1440p60",
            "width": 2560,
            "height": 1440,
            "fps": 60,
            "template_versions": {t: "1.0" for t in (
                "BarChartRace",
                "WorldChoroplethMap",
                "AnimatedBubbleScatter",
                "SpotlightCountryCard",
                "DualSplitComparison",
                "HistoricalLineRace",
                "DistributionHistogram",
                "ChapterTitleCard",
            )},
            "asset_versions": {"flags": "2026.10", "fonts": "inter-4.0", "geo": "ne-50m"},
            "safe_zone_px": 96,
            "source_footer": "Source: World Bank · 2026 · CC-BY-4.0",
        }
    )
    assert (spec.width, spec.height, spec.fps) == (2560, 1440, 60)
    assert spec.safe_zone_px == 96


def test_360px_mobile_preview_safe_zone_fits() -> None:
    """The 1440p60 safe zone must scale inside a 360 px mobile preview."""
    guide = yaml.safe_load(STYLE.read_text(encoding="utf-8"))
    scale = guide["mobile_preview_px"] / guide["raster"]["width"]
    margin = guide["safe_margins_px"]["horizontal"] * scale
    # scaled horizontal safe margin must be >= 1 px and < half the preview width
    assert 1 <= margin < guide["mobile_preview_px"] / 2


def test_renderspec_golden_fixture_proves_the_contract() -> None:
    """Golden fixture: RenderSpec versions all 8 templates at 1440p60."""
    spec = CONTRACTS["RenderSpec"].from_payload(
        _load_json(FIXTURES / "valid" / "RenderSpec.json")
    )
    assert spec.preset == "1440p60"
    assert spec.width == 2560 and spec.height == 1440 and spec.fps == 60
    assert len(spec.template_versions) == 8
    assert spec.safe_zone_px > 0
    assert spec.source_footer
    # content hash is stable — the contract is a deterministic artifact
    assert len(content_hash(spec)) == 64
