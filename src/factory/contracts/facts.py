"""FactRecord and DataBrief — the grounding layer's output."""

from __future__ import annotations

from pydantic import Field, model_validator

from .base import HASH_PATTERN, Contract

SOURCES = ("worldbank", "fred", "oecd", "imf", "owid", "dbnomics", "undata")


class FactRecord(Contract):
    """One observation, frozen.

    Never carries a value without a unit or a period: both are required, so the
    "never" is structural rather than a convention.
    """

    contract_name = "FactRecord"

    fact_id: str = Field(pattern=r"^F\d{3}$")
    indicator: str = Field(min_length=3)
    iso3: str = Field(pattern=r"^[A-Z]{3}$")
    value: float
    unit: str = Field(min_length=1, max_length=24)
    period: str = Field(pattern=r"^\d{4}(-Q[1-4]|-\d{2})?$")
    source: str = Field(pattern=r"^(" + "|".join(SOURCES) + r")$")
    license: str = Field(min_length=3, description="licence token, never 'unknown'")
    snapshot_hash: str = Field(pattern=HASH_PATTERN)
    is_ppp: bool = False
    is_inflation_adjusted: bool = False


class Statistic(Contract):
    """A derived number, always traceable to the facts it came from."""

    contract_name = "Statistic"

    name: str = Field(min_length=3, max_length=80)
    value: float
    unit: str = Field(min_length=1, max_length=24)
    fact_ids: list[str] = Field(min_length=1)


class DataBrief(Contract):
    """The frozen row-set and its statistics.

    Never carries prose the model wrote: unknown fields are rejected, names are
    length-capped, and every statistic must point at a fact that exists.
    """

    contract_name = "DataBrief"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    facts: list[FactRecord] = Field(min_length=1)
    statistics: list[Statistic] = Field(min_length=1)

    @model_validator(mode="after")
    def _references_resolve(self) -> "DataBrief":
        ids = [f.fact_id for f in self.facts]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate fact_id in DataBrief")
        known = set(ids)
        for stat in self.statistics:
            missing = [f for f in stat.fact_ids if f not in known]
            if missing:
                raise ValueError(f"statistic {stat.name!r} cites unknown facts {missing}")
        return self

    def fact_ids(self) -> set[str]:
        return {f.fact_id for f in self.facts}
