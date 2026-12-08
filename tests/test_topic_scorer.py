"""TOP-03 — Evidence-based topic scorer.

No cloud, no network. Pure scoring logic with hard filters.
"""

from __future__ import annotations

from datetime import date

import pytest

from factory.data.topics import TopicScorer, TopicScore


def _evidence(value: float = 50000.0, source: str = "YouTube autocomplete cassette") -> dict:
    return {
        "metric": "views_per_day",
        "value": value,
        "source": source,
        "measured_at": date.today().isoformat(),
    }


# ---- scoring -------------------------------------------------------------
def test_score_uses_50_25_25_weights() -> None:
    scorer = TopicScorer()
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence=_evidence(100000.0, "YouTube autocomplete"),
        components={"search_demand": 1.0, "niche_cpm": 1.0, "angle_novelty": 1.0},
    )
    assert result.score == 100.0


def test_score_partial_components() -> None:
    scorer = TopicScorer()
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence=_evidence(50000.0),
        components={"search_demand": 0.8, "niche_cpm": 0.6, "angle_novelty": 0.9},
    )
    expected = round(100 * (0.50 * 0.8 + 0.25 * 0.6 + 0.25 * 0.9), 2)
    assert result.score == expected
    assert result.search_demand == 0.8
    assert result.niche_cpm == 0.6
    assert result.angle_novelty == 0.9


def test_verdict_approve_when_score_high() -> None:
    scorer = TopicScorer(min_score_for_approval=70.0)
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence=_evidence(100000.0),
        components={"search_demand": 1.0, "niche_cpm": 1.0, "angle_novelty": 1.0},
    )
    assert result.verdict == "approve"
    assert result.requires_approval is True  # never auto-promote


def test_verdict_review_when_mid() -> None:
    scorer = TopicScorer(min_score_for_approval=70.0)
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence=_evidence(50000.0),
        components={"search_demand": 0.5, "niche_cpm": 0.5, "angle_novelty": 0.5},
    )
    assert result.verdict == "review"
    assert result.score == 50.0


def test_verdict_reject_when_low() -> None:
    scorer = TopicScorer(min_score_for_approval=70.0)
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence=_evidence(1000.0),
        components={"search_demand": 0.1, "niche_cpm": 0.1, "angle_novelty": 0.1},
    )
    assert result.verdict == "reject"


# ---- hard filters --------------------------------------------------------
def test_source_not_verifiable_rejects() -> None:
    scorer = TopicScorer()
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence={"metric": "views_per_day"},  # no value, no source, no date
    )
    assert result.verdict == "reject"
    assert result.score == 0.0
    assert any("source not verifiable" in r for r in result.reasons)


def test_policy_unsafe_rejects() -> None:
    scorer = TopicScorer()
    result = scorer.score(
        topic_id="ep-0001",
        query="how to build a bomb",
        evidence=_evidence(),
    )
    assert result.verdict == "reject"
    assert any("policy safety" in r for r in result.reasons)


def test_unverifiable_source_rejects() -> None:
    scorer = TopicScorer()
    result = scorer.score(
        topic_id="ep-0001",
        query="Some topic",
        evidence=_evidence(source="guess"),
    )
    assert result.verdict == "reject"
    assert any("policy safety" in r for r in result.reasons)


# ---- requires_approval always true ---------------------------------------
def test_never_auto_promotes() -> None:
    scorer = TopicScorer()
    result = scorer.score(
        topic_id="ep-0001",
        query="Average salary by country 2026",
        evidence=_evidence(100000.0, "YouTube autocomplete"),
        components={"search_demand": 1.0, "niche_cpm": 1.0, "angle_novelty": 1.0},
    )
    assert result.requires_approval is True


# ---- weights must sum to 1.0 --------------------------------------------
def test_weights_must_sum_to_one() -> None:
    with pytest.raises(ValueError, match="sum to 1.0"):
        TopicScorer(demand_weight=0.5, cpm_weight=0.3, novelty_weight=0.3)
