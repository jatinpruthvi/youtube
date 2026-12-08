"""SCR-02 — Script generator: versioned prompts, caching, model fallback.

All tests run offline with a mock LLM client — no network, no API keys.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from factory.contracts.topic import DemandEvidence, ScoreComponents, TopicBrief, WEIGHTS
from factory.script.generator import LLMClient, ScriptGenerationError, ScriptGenerator


class MockLLMClient:
    """Returns a valid script + SceneGraph JSON, optionally failing N times."""

    def __init__(
        self,
        responses: list[str] | None = None,
        fail_n_times: int = 0,
    ) -> None:
        self._responses = responses or [self._default_response()]
        self._fail_n_times = fail_n_times
        self._calls: list[dict[str, object]] = []

    @staticmethod
    def _default_response() -> str:
        scenes = []
        templates = [
            "BarChartRace",
            "WorldChoroplethMap",
            "SpotlightCountryCard",
            "DualSplitComparison",
            "HistoricalLineRace",
            "AnimatedBubbleScatter",
            "DistributionHistogram",
            "ChapterTitleCard",
        ]
        for i in range(30):
            scenes.append(
                {
                    "scene_id": f"s{i+1:02d}",
                    "template": templates[i % len(templates)],
                    "narration": "This is a sample narration sentence about data. " * 3,
                    "facts": ["F001"],
                    "duration_s": 30.0,
                    "sfx_cues": ["whoosh"],
                }
            )
        # Adjust durations to sum ~870s
        payload = {
            "word_count": 2200,
            "scene_graph": {
                "episode_id": "ep-0001",
                "prompt_version": "p1",
                "acts": [
                    {
                        "index": 1,
                        "title": "The top of the table",
                        "scenes": scenes,
                    }
                ],
            },
        }
        return json.dumps(payload)

    def generate(
        self,
        model_id: str,
        system_prompt: str,
        user_prompt: str,
        cached_prefix: str | None = None,
    ) -> str:
        self._calls.append(
            {
                "model_id": model_id,
                "has_cached_prefix": cached_prefix is not None,
                "system_len": len(system_prompt),
                "user_len": len(user_prompt),
            }
        )
        if self._fail_n_times > 0 and len(self._calls) <= self._fail_n_times:
            raise RuntimeError("simulated API failure")
        return self._responses[min(len(self._calls) - 1, len(self._responses) - 1)] if self._responses else self._default_response()


def _topic() -> TopicBrief:
    return TopicBrief(
        episode_id="ep-0001",
        query="Average salary by country 2026 take-home pay",
        evidence=DemandEvidence(
            metric="views_per_day",
            value=50000.0,
            source="YouTube autocomplete cassette",
            measured_at=__import__("datetime").date.today(),
        ),
        components=ScoreComponents(
            search_demand=0.80, niche_cpm=0.60, angle_novelty=0.90
        ),
        score=77.5,
        slate_position=1,
        cluster="salaries_takehome",
    )


# ---- basic generation -----------------------------------------------------
def test_generate_script_returns_valid_result(tmp_path: Path) -> None:
    client = MockLLMClient()
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    result = gen.generate_script(_topic(), data_brief)

    assert result.episode_id == "ep-0001"
    assert 1700 <= result.word_count <= 2600
    assert result.cost_usd <= 0.30
    assert result.attempts == 1
    assert result.model_used == "claude-3-5-sonnet-20260101"
    assert result.provider_used == "anthropic"
    # SceneGraph validates against fact IDs
    assert result.scene_graph.episode_id == "ep-0001"


def test_cache_hit_rate_exceeds_target(tmp_path: Path) -> None:
    """Repeated generations with the same prompt prefix should be cache hits."""
    client = MockLLMClient()
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    for _ in range(5):
        gen.generate_script(_topic(), data_brief)

    stats = gen.cache_stats
    assert stats["cache_hit_rate"] > 0.70, f"hit rate {stats['cache_hit_rate']} below 70%"


def test_cost_within_budget(tmp_path: Path) -> None:
    client = MockLLMClient()
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    gen.generate_script(_topic(), data_brief)
    assert gen.total_cost_usd <= 0.30


# ---- fallback on repeated failure -----------------------------------------
def test_falls_back_to_alternate_on_repeated_failure(tmp_path: Path) -> None:
    """One failure on primary => switch to alternate provider."""
    client = MockLLMClient(fail_n_times=1)
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    # First call fails (primary), fallback to alternate, second call succeeds
    result = gen.generate_script(_topic(), data_brief)
    assert result.attempts == 2
    # The successful call used the alternate provider
    assert result.model_used == "claude-3-haiku-20260101"
    assert result.provider_used == "anthropic"


def test_exceeding_repair_limit_raises(tmp_path: Path) -> None:
    """More failures than the repair limit => ScriptGenerationError."""
    client = MockLLMClient(fail_n_times=5)  # always fails
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    with pytest.raises(ScriptGenerationError, match="failed to generate"):
        gen.generate_script(_topic(), data_brief)


# ---- fact-audit gate ------------------------------------------------------
def test_fact_audit_rejects_then_repairs(tmp_path: Path) -> None:
    """Audit fails once, passes on retry => success with 2 attempts."""
    client = MockLLMClient()
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    call_count = 0

    def audit(script_text: str) -> tuple[bool, list[str]]:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return False, ["ungrounded number"]
        return True, []

    result = gen.generate_script(_topic(), data_brief, fact_audit_fn=audit)
    assert result.attempts == 2
    assert result.word_count == 2200


def test_fact_audit_repeated_failure_blocks(tmp_path: Path) -> None:
    """Audit always fails => blocked after repair limit."""
    client = MockLLMClient()
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    data_brief = json.dumps({"facts": [{"fact_id": "F001", "value": 70000.0}]})

    def audit(script_text: str) -> tuple[bool, list[str]]:
        return False, ["always ungrounded"]

    with pytest.raises(ScriptGenerationError):
        gen.generate_script(_topic(), data_brief, fact_audit_fn=audit)


# ---- model config ---------------------------------------------------------
def test_primary_and_alternate_models_loaded() -> None:
    client = MockLLMClient()
    gen = ScriptGenerator(client, models_path="config/models.yaml", prompts_dir="config/prompts")
    assert gen._primary.model_id == "claude-3-5-sonnet-20260101"
    assert gen._alternate.model_id == "claude-3-haiku-20260101"
    assert gen._primary.provider == "anthropic"
