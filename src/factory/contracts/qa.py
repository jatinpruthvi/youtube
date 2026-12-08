"""QCReport and ApprovalRecord — the two gates before publish."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .base import HASH_PATTERN, Contract
from .render import PRESETS

Verdict = Literal["pass", "fail"]


class QCCheck(Contract):
    contract_name = "QCCheck"

    name: str = Field(min_length=3, max_length=40)
    measured: float | int | str = Field(description="the number, never a claim")
    threshold: str = Field(min_length=1)
    verdict: Verdict

    @field_validator("measured")
    @classmethod
    def _measured_is_present(cls, v: float | int | str) -> float | int | str:
        if isinstance(v, str) and not v.strip():
            raise ValueError("a check without a measured value is not a check")
        return v


class QCReport(Contract):
    """Never carries a pass without the measured number, and never checks a
    raster the preset does not produce (the round-11 finding)."""

    contract_name = "QCReport"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    preset: str = Field(pattern=r"^(1440p60|1080p30|4k60)$")
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    checks: list[QCCheck] = Field(min_length=1)
    verdict: Verdict

    @model_validator(mode="after")
    def _verdict_follows_the_checks(self) -> "QCReport":
        w, h, _ = PRESETS[self.preset]
        if (self.width, self.height) != (w, h):
            raise ValueError(f"preset {self.preset} renders {w}x{h}, QC inspected {self.width}x{self.height}")
        expected = "fail" if any(c.verdict == "fail" for c in self.checks) else "pass"
        if self.verdict != expected:
            raise ValueError(f"verdict {self.verdict!r} contradicts its checks ({expected})")
        return self


class ApprovalRecord(Contract):
    """One episode, one decision, one reviewer.

    Never a blanket approval for future episodes: the episode id is required,
    it cannot be a wildcard, and the model is frozen so a recorded decision
    cannot be edited into a different one.
    """

    contract_name = "ApprovalRecord"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    reviewer: str = Field(min_length=2)
    decided_at: datetime
    artifact_hash: str = Field(pattern=HASH_PATTERN)
    decision: Literal["approve", "regen_thumb", "fix_scene", "discard"]
    scene: str | None = Field(default=None, pattern=r"^s\d{2,3}$")

    @field_validator("episode_id", mode="before")
    @classmethod
    def _not_a_wildcard(cls, v: str) -> str:
        if v.strip("*") != v:
            raise ValueError("an approval covers exactly one episode")
        return v

    @field_validator("decided_at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("decided_at must be timezone-aware (A9 pins TZ=UTC)")
        return v.astimezone(timezone.utc)

    @model_validator(mode="after")
    def _scene_only_when_fixing(self) -> "ApprovalRecord":
        if self.decision == "fix_scene" and self.scene is None:
            raise ValueError("decision fix_scene needs the scene id")
        if self.decision != "fix_scene" and self.scene is not None:
            raise ValueError(f"decision {self.decision} does not take a scene")
        return self
