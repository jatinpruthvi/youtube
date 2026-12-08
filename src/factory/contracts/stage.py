"""StageResult — the orchestrator's record of one stage run."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .base import HASH_PATTERN, Contract
from .cost import STAGES

VERDICTS = ("ok", "failed", "quarantined")


class StageResult(Contract):
    """Never a success with no artifact: a verdict of ``ok`` requires output
    hashes, which are also the idempotency keys the next run claims on."""

    contract_name = "StageResult"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    run_id: str = Field(min_length=4)
    stage: str = Field(pattern=r"^(" + "|".join(STAGES) + r")$")
    stage_version: str = Field(min_length=1)
    input_hash: str = Field(pattern=HASH_PATTERN)
    output_hashes: list[str] = Field(default_factory=list)
    verdict: Literal["ok", "failed", "quarantined"]
    replay_ref: str = Field(min_length=1)
    started_at: datetime
    ended_at: datetime

    @field_validator("output_hashes")
    @classmethod
    def _hashes_are_hashes(cls, v: list[str]) -> list[str]:
        for h in v:
            if len(h) != 64 or any(c not in "0123456789abcdef" for c in h):
                raise ValueError(f"output hash {h!r} is not a sha256 hex digest")
        return v

    @model_validator(mode="after")
    def _verdict_matches_artifacts(self) -> "StageResult":
        if self.verdict == "ok" and not self.output_hashes:
            raise ValueError("verdict 'ok' with no output artifact")
        if self.ended_at < self.started_at:
            raise ValueError("ended_at precedes started_at")
        return self
