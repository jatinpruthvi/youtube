"""CostEvent — the invoice, including the attempts that failed."""

from __future__ import annotations

from pydantic import Field, model_validator

from .base import Contract

STAGES = ("topic", "data", "script", "audio", "render", "qa", "publish")


class Charge(Contract):
    contract_name = "Charge"

    attempt_no: int = Field(ge=1)
    succeeded: bool
    usd: float = Field(ge=0)
    resource_minutes: float = Field(ge=0)


class CostEvent(Contract):
    """Never a cost that excludes failed attempts.

    ``actual_usd`` is not an input: it is the sum of every charge, successful or
    not, and attempt numbers must be contiguous from 1 — so a retry that cost
    money cannot be dropped from the total by omitting it.
    """

    contract_name = "CostEvent"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    stage: str = Field(pattern=r"^(" + "|".join(STAGES) + r")$")
    provider: str = Field(min_length=2)
    estimated_usd: float = Field(ge=0)
    charges: list[Charge] = Field(min_length=1)

    @model_validator(mode="after")
    def _attempts_are_contiguous(self) -> "CostEvent":
        numbers = [c.attempt_no for c in self.charges]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError(
                f"charges must be attempts 1..n in order, got {numbers}: a dropped failed "
                "attempt is a cost that excludes retries"
            )
        return self

    @property
    def actual_usd(self) -> float:
        return round(sum(c.usd for c in self.charges), 6)

    @property
    def resource_minutes(self) -> float:
        return round(sum(c.resource_minutes for c in self.charges), 3)

    @property
    def failed_attempts(self) -> int:
        return sum(1 for c in self.charges if not c.succeeded)
