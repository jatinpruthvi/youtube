"""PublishReceipt — what the platform said, recorded once."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import Field, field_validator

from .base import HASH_PATTERN, Contract


class PublishReceipt(Contract):
    """Never a visibility change made after the fact: the model is frozen, so a
    receipt is a record of what happened, not a handle on the video."""

    contract_name = "PublishReceipt"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    platform: Literal["youtube", "facebook"]
    platform_id: str = Field(min_length=3)
    payload_hash: str = Field(pattern=HASH_PATTERN)
    visibility: Literal["private", "unlisted", "public"]
    published_at: datetime
    http_status: int = Field(ge=200, le=299)
    quota_units: int = Field(ge=0, description="general bucket units this call cost")

    @field_validator("published_at")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            raise ValueError("published_at must be timezone-aware")
        return v.astimezone(timezone.utc)
