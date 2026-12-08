"""TopicBrief — what the packaging stage hands to the data stage."""

from __future__ import annotations

from datetime import date

from pydantic import Field, model_validator

from .base import Contract

WEIGHTS = {"search_demand": 0.50, "niche_cpm": 0.25, "angle_novelty": 0.25}


class DemandEvidence(Contract):
    """Competitor demand, measured rather than assumed (`TOP-02`)."""

    contract_name = "DemandEvidence"

    metric: str = Field(pattern=r"^(views_per_day|subs_per_day)$")
    value: float = Field(gt=0)
    source: str = Field(min_length=3, description="where the reading came from")
    measured_at: date


class ScoreComponents(Contract):
    """The three weighted inputs to the 0–100 topic score (`D-03`, `D-10`)."""

    contract_name = "ScoreComponents"

    search_demand: float = Field(ge=0, le=1)
    niche_cpm: float = Field(ge=0, le=1)
    angle_novelty: float = Field(ge=0, le=1)


class TopicBrief(Contract):
    """A queued topic with its evidence.

    Never carries an unverified claim about competitors: demand is a measured
    number with a source and a date, and the score is *derived* from it.
    """

    contract_name = "TopicBrief"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    query: str = Field(min_length=8, max_length=120)
    evidence: DemandEvidence
    components: ScoreComponents
    score: float = Field(ge=0, le=100)
    slate_position: int = Field(ge=1, le=30)
    cluster: str = Field(min_length=3, max_length=40)

    @model_validator(mode="after")
    def _score_is_derived(self) -> "TopicBrief":
        expected = round(100 * sum(WEIGHTS[k] * getattr(self.components, k) for k in WEIGHTS), 2)
        if abs(self.score - expected) > 0.5:
            raise ValueError(
                f"score {self.score} does not follow from its components ({expected}); "
                "a score that is not derived is a guess (D-03)"
            )
        return self
