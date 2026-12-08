"""Shared machinery for the eleven boundary contracts.

Every contract is frozen, forbids unknown fields, and carries a
``schema_version``. The version check happens *before* field validation so that a
fixture written against a future schema fails with one clear error instead of a
hundred field errors (``ARCHITECTURE_FREEZE.md`` §4).
"""

from __future__ import annotations

import hashlib
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict

SUPPORTED_SCHEMA_VERSION = "1.0"
HASH_PATTERN = r"^[0-9a-f]{64}$"
EPISODE_PATTERN = r"^[a-z0-9][a-z0-9-]{2,63}$"


class ContractVersionMismatch(ValueError):
    """A payload's ``schema_version`` is not one this package can read."""


class Contract(BaseModel):
    """Base class: immutable, closed, versioned."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = SUPPORTED_SCHEMA_VERSION

    contract_name: ClassVar[str] = "Contract"

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "Contract":
        """Validate a stored payload, refusing a foreign schema first."""
        version = payload.get("schema_version", SUPPORTED_SCHEMA_VERSION)
        if version != SUPPORTED_SCHEMA_VERSION:
            raise ContractVersionMismatch(
                f"{cls.contract_name}: schema_version {version!r} is not readable by "
                f"this package (supports {SUPPORTED_SCHEMA_VERSION!r}); migrate the "
                "artifact before replay (ARCHITECTURE_FREEZE.md §4)"
            )
        return cls.model_validate(payload)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def content_hash(model: BaseModel) -> str:
    """Stable hash of a contract, used as an idempotency key."""
    return sha256_hex(model.model_dump_json(exclude={"schema_version"}).encode("utf-8"))
