"""TOP-01 — editorial queue: seed a launch slate, persist to ats_snapshots, pop next in queue.

Depends on DAT-01 (warehouse schema). No cloud, no network — cassettes supply
the indicator data.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, "src")

from factory.app.migrate import connect  # noqa: E402
from factory.contracts.topic import DemandEvidence, ScoreComponents, WEIGHTS  # noqa: E402
from factory.data.topics import DEFAULT_CLUSTERS, EditorialQueue  # noqa: E402

SCHEMA_PATH = pathlib.Path("data/schema.sql")


def _init_db(db: pathlib.Path) -> None:
    with connect(db) as conn:
        conn.executescript(SCHEMA_PATH.read_text())


# ---- seeding ---------------------------------------------------------------
def test_seed_slate_creates_scored_briefs(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    queue = EditorialQueue(db)

    briefs = queue.seed_slate(
        [
            {
                "episode_id": "ep-0001",
                "query": "Average salary by country 2026 take-home pay",
                "evidence": DemandEvidence(
                    metric="views_per_day",
                    value=50000.0,
                    source="YouTube autocomplete cassette",
                    measured_at=__import__("datetime").date.today(),
                ),
                "components": ScoreComponents(
                    search_demand=0.80, niche_cpm=0.60, angle_novelty=0.90
                ),
            },
            {
                "episode_id": "ep-0002",
                "query": "What $1000 buys in 50 countries cost of living",
                "evidence": DemandEvidence(
                    metric="views_per_day",
                    value=30000.0,
                    source="YouTube autocomplete cassette",
                    measured_at=__import__("datetime").date.today(),
                ),
                "components": ScoreComponents(
                    search_demand=0.60, niche_cpm=0.50, angle_novelty=0.70
                ),
            },
        ],
        cluster="salaries_takehome",
        start_position=1,
    )

    assert len(briefs) == 2
    assert briefs[0].slate_position == 1
    assert briefs[1].slate_position == 2
    assert briefs[0].cluster == "salaries_takehome"

    # score must follow from its components (D-03)
    expected = round(
        100
        * sum(WEIGHTS[k] * getattr(briefs[0].components, k) for k in WEIGHTS),
        2,
    )
    assert briefs[0].score == pytest.approx(expected, abs=0.5)
    assert briefs[0].score > briefs[1].score  # higher components → higher score


def test_seed_slate_derives_components_when_absent(tmp_path: pathlib.Path) -> None:
    """No components → derived from evidence, score still follows D-03."""
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    queue = EditorialQueue(db)

    briefs = queue.seed_slate(
        [
            {
                "episode_id": "ep-0001",
                "query": "Average salary by country 2026",
                "evidence": DemandEvidence(
                    metric="views_per_day",
                    value=50000.0,
                    source="cassette",
                    measured_at=__import__("datetime").date.today(),
                ),
                # no components → derived
            },
        ],
    )

    assert len(briefs) == 1
    expected = round(
        100
        * sum(WEIGHTS[k] * getattr(briefs[0].components, k) for k in WEIGHTS),
        2,
    )
    assert briefs[0].score == pytest.approx(expected, abs=0.5)


# ---- persistence -----------------------------------------------------------
def test_seed_persists_to_ats_snapshots(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    queue = EditorialQueue(db)

    queue.seed_slate(
        [
            {
                "episode_id": "ep-0001",
                "query": "Test query for persistence",
                "evidence": DemandEvidence(
                    metric="views_per_day",
                    value=10000.0,
                    source="test",
                    measured_at=__import__("datetime").date.today(),
                ),
                "components": ScoreComponents(
                    search_demand=0.5, niche_cpm=0.5, angle_novelty=0.5
                ),
            },
        ],
    )

    with connect(db) as conn:
        row = conn.execute(
            "SELECT topic_id, score FROM ats_snapshots WHERE topic_id = 'ep-0001'"
        ).fetchone()
    assert row is not None
    assert row["score"] == pytest.approx(50.0)


# ---- next in queue ---------------------------------------------------------
def test_next_in_queue_returns_highest_scored(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    queue = EditorialQueue(db)

    queue.seed_slate(
        [
            {
                "episode_id": "ep-low",
                "query": "low score topic",
                "evidence": DemandEvidence(
                    metric="views_per_day",
                    value=1000.0,
                    source="test",
                    measured_at=__import__("datetime").date.today(),
                ),
                "components": ScoreComponents(
                    search_demand=0.2, niche_cpm=0.2, angle_novelty=0.2
                ),
            },
            {
                "episode_id": "ep-high",
                "query": "high score topic",
                "evidence": DemandEvidence(
                    metric="views_per_day",
                    value=90000.0,
                    source="test",
                    measured_at=__import__("datetime").date.today(),
                ),
                "components": ScoreComponents(
                    search_demand=0.9, niche_cpm=0.9, angle_novelty=0.9
                ),
            },
        ],
    )

    next_brief = queue.next_in_queue()
    assert next_brief is not None
    assert next_brief.episode_id == "ep-high"
    assert next_brief.score > 50


def test_default_clusters_are_six(tmp_path: pathlib.Path) -> None:
    """One cluster, 30 deep (SYSTEM_DESIGN.md §3.1)."""
    assert len(DEFAULT_CLUSTERS) == 6
    assert "salaries_takehome" in DEFAULT_CLUSTERS
    assert "cost_of_living" in DEFAULT_CLUSTERS
    assert "us_vs_world" in DEFAULT_CLUSTERS
