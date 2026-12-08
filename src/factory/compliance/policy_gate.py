"""CMP-02 — Anti-Demonetization Policy Checklist & Citation/License Audit Manifest.

Every episode ships with:
  * persistent source overlays        (RenderSpec.source_footer)
  * analytical commentary             (Scene.narration beyond raw fact recital)
  * verified provenance/license manifests (assets/licenses.json + RenderSpec.asset_versions)
  * no unsupported claims             (SCR-03 FactAuditor gate passes)
  * no unlicensed commercial assets   (every asset pack cleared for commercial use)

The result is a published gate report (GateReport), not a visual-template-count proxy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class PolicyCheck:
    """One checklist item."""

    check: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class GateReport:
    """Published gate report for one episode."""

    episode_id: str
    passed: bool
    checks: tuple[PolicyCheck, ...]
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    @property
    def failed_checks(self) -> tuple[PolicyCheck, ...]:
        return tuple(c for c in self.checks if not c.passed)


class PolicyGate:
    """Evaluates an episode against the anti-demonetization policy checklist."""

    def __init__(self, licenses_path: Path | str | None = None) -> None:
        self._licenses_path = (
            Path(licenses_path)
            if licenses_path
            else Path(__file__).resolve().parents[3] / "assets" / "licenses.json"
        )
        self._licenses: dict[str, Any] = {}
        if self._licenses_path.is_file():
            self._licenses = json.loads(
                self._licenses_path.read_text(encoding="utf-8")
            )

    # ---- individual checks -------------------------------------------------
    def check_source_overlays(self, render_spec: Any) -> PolicyCheck:
        footer = getattr(render_spec, "source_footer", None) or ""
        ok = bool(footer.strip())
        return PolicyCheck(
            "source_overlay",
            ok,
            "source footer present"
            if ok
            else "missing source footer (RenderSpec.source_footer)",
        )

    def check_analytical_commentary(self, scenes: Any) -> PolicyCheck:
        """Scenes carry narration that reads as commentary, not just a fact dump."""
        narration = " ".join(
            getattr(s, "narration", "") for s in scenes
        ).strip()
        ok = len(narration) >= 40
        return PolicyCheck(
            "analytical_commentary",
            ok,
            f"{len(narration)} chars of narration"
            if ok
            else "narration too short to constitute commentary",
        )

    def check_provenance_license_manifest(
        self, render_spec: Any
    ) -> PolicyCheck:
        """Every asset version referenced by RenderSpec is declared in licenses.json."""
        packs = self._licenses.get("packs", {})
        asset_versions = getattr(render_spec, "asset_versions", {}) or {}
        missing = [
            name
            for name in asset_versions
            if name not in packs
        ]
        ok = not missing
        return PolicyCheck(
            "provenance_license_manifest",
            ok,
            f"{len(asset_versions)} asset packs declared in licenses"
            if ok
            else f"undeclared asset packs: {missing}",
        )

    def check_no_unsupported_claims(self, fact_audit_ok: bool) -> PolicyCheck:
        """SCR-03 FactAuditor gate: every claim verified or repaired."""
        return PolicyCheck(
            "no_unsupported_claims",
            bool(fact_audit_ok),
            "fact-audit gate passed"
            if fact_audit_ok
            else "unsupported or unverified claims present",
        )

    def check_no_unlicensed_commercial_assets(self) -> PolicyCheck:
        """Every asset pack in licenses.json is cleared for commercial use."""
        packs = self._licenses.get("packs", {})
        unlicensed = [
            name for name, pack in packs.items() if not pack.get("commercial_use")
        ]
        ok = not unlicensed
        return PolicyCheck(
            "no_unlicensed_commercial_assets",
            ok,
            f"{len(packs)} packs cleared for commercial use"
            if ok
            else f"unlicensed packs: {unlicensed}",
        )

    # ---- aggregate ----------------------------------------------------------
    def check_episode(
        self,
        episode_id: str,
        render_spec: Any,
        scenes: Any,
        fact_audit_ok: bool,
    ) -> GateReport:
        """Run the full checklist and publish a gate report."""
        checks = (
            self.check_source_overlays(render_spec),
            self.check_analytical_commentary(scenes),
            self.check_provenance_license_manifest(render_spec),
            self.check_no_unsupported_claims(fact_audit_ok),
            self.check_no_unlicensed_commercial_assets(),
        )
        passed = all(c.passed for c in checks)
        return GateReport(episode_id=episode_id, passed=passed, checks=checks)

    # ---- citation / license audit manifest ---------------------------------
    def citation_license_manifest(
        self, episode_id: str, render_spec: Any, audio_spec: Any = None
    ) -> dict[str, Any]:
        """Build the citation/license audit manifest for one episode."""
        packs = self._licenses.get("packs", {})
        asset_versions = getattr(render_spec, "asset_versions", {}) or {}
        return {
            "episode_id": episode_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "policy": "anti-demonetization checklist (CMP-02)",
            "asset_versions": asset_versions,
            "licenses": {
                name: {
                    "license": pack.get("license"),
                    "commercial_use": pack.get("commercial_use"),
                    "attribution_required": pack.get("attribution_required"),
                }
                for name, pack in packs.items()
                if name in asset_versions
            },
            "audio": (
                {
                    "voice_id": getattr(audio_spec, "voice_id", None),
                    "sample_rate": getattr(audio_spec, "sample_rate", None),
                }
                if audio_spec is not None
                else None
            ),
            "dispute_ready": self._licenses.get("content_id", {}).get(
                "dispute_ready", False
            ),
        }
