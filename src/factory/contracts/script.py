"""SceneGraph — the storyboard, and the numbers it is allowed to say."""

from __future__ import annotations

from pydantic import Field, model_validator

from .base import Contract
from .facts import DataBrief

TEMPLATES = (
    "BarChartRace",
    "WorldChoroplethMap",
    "AnimatedBubbleScatter",
    "SpotlightCountryCard",
    "DualSplitComparison",
    "HistoricalLineRace",
    "DistributionHistogram",
    "ChapterTitleCard",
)

MIN_TOTAL_S, MAX_TOTAL_S = 600, 1080  # 10–18 minutes (SCR-01)


class Scene(Contract):
    contract_name = "Scene"

    scene_id: str = Field(pattern=r"^s\d{2,3}$")
    template: str = Field(pattern=r"^(" + "|".join(TEMPLATES) + r")$")
    narration: str = Field(min_length=20)
    facts: list[str] = Field(min_length=1, description="every scene is grounded")
    duration_s: float = Field(ge=15, le=35)
    sfx_cues: list[str] = Field(
        default_factory=list,
        description="sound-effect cues (whoosh, pop, tick, counter_roll, bass_drop)",
    )


class Act(Contract):
    contract_name = "Act"

    index: int = Field(ge=1, le=6)
    title: str = Field(min_length=3, max_length=60)
    scenes: list[Scene] = Field(min_length=1)


class SceneGraph(Contract):
    """The script, as data.

    Never carries a number absent from the DataBrief: each scene names the fact
    IDs it renders and :meth:`validate_against` refuses a reference that the
    brief does not contain.
    """

    contract_name = "SceneGraph"

    episode_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{2,63}$")
    prompt_version: str = Field(min_length=1)
    acts: list[Act] = Field(min_length=1)

    @model_validator(mode="after")
    def _structural_rules(self) -> "SceneGraph":
        scenes = [s for act in self.acts for s in act.scenes]
        ids = [s.scene_id for s in scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate scene_id in SceneGraph")
        total = sum(s.duration_s for s in scenes)
        if not MIN_TOTAL_S <= total <= MAX_TOTAL_S:
            raise ValueError(f"total duration {total:.0f}s is outside 600–1080s (10–18 min)")
        for prev, nxt in zip(scenes, scenes[1:]):
            if prev.template == nxt.template:
                raise ValueError(
                    f"template {prev.template!r} repeats back-to-back at {prev.scene_id}->{nxt.scene_id}; "
                    "visual entropy is enforced, not hoped for"
                )
        if [a.index for a in self.acts] != list(range(1, len(self.acts) + 1)):
            raise ValueError("act indexes must be 1..n in order")
        return self

    def validate_against(self, brief: DataBrief) -> None:
        known = brief.fact_ids()
        for act in self.acts:
            for scene in act.scenes:
                missing = [f for f in scene.facts if f not in known]
                if missing:
                    raise ValueError(
                        f"scene {scene.scene_id} cites facts absent from the brief: {missing}"
                    )

    def scenes(self) -> list[Scene]:
        return [s for act in self.acts for s in act.scenes]
