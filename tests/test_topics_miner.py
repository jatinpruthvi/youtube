"""TOP-02 — YouTube Autocomplete & Outlier Competitor Video Miner.

Offline-first: record/replay via cassettes (DAT-09). No network in tests.
"""

from __future__ import annotations

import json
import pathlib

import httpx
import pytest

from factory.data.topics import (
    CompetitorVideo,
    ConnectorError,
    OutlierCompetitorMiner,
    YouTubeAutocompleteMiner,
)


# ---- YouTubeAutocompleteMiner ---------------------------------------------
def test_autocomplete_suggest_replay_from_cassette(tmp_path: pathlib.Path) -> None:
    cassette_dir = tmp_path / "cassettes"
    miner = YouTubeAutocompleteMiner(mode="replay", cassette_dir=cassette_dir)
    cassette_dir.mkdir(parents=True, exist_ok=True)

    # Pre-write a cassette
    cache_path = miner._cache_path("GET", miner.base_url, {"client": "youtube", "q": "average salary", "hl": "en"})
    cache_path.write_text(json.dumps(["average salary", ["average salary 2026", "average salary by country"]]), encoding="utf-8")

    suggestions = miner.suggest("average salary")
    assert suggestions == ["average salary 2026", "average salary by country"]


def test_autocomplete_suggest_replay_missing_cassette_raises(tmp_path: pathlib.Path) -> None:
    miner = YouTubeAutocompleteMiner(mode="replay", cassette_dir=tmp_path / "cassettes")
    with pytest.raises(ConnectorError, match="no cassette"):
        miner.suggest("average salary")


def test_autocomplete_suggest_record_writes_cassette(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cassette_dir = tmp_path / "cassettes"
    miner = YouTubeAutocompleteMiner(mode="record", cassette_dir=cassette_dir)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=["average salary", ["average salary 2026"]])

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        miner._client = client  # type: ignore[attr-defined]
        suggestions = miner.suggest("average salary")
    assert suggestions == ["average salary 2026"]

    # cassette written
    cassettes = list(cassette_dir.glob("youtube_autocomplete_*.json"))
    assert len(cassettes) == 1


# ---- OutlierCompetitorMiner -----------------------------------------------
def test_outlier_miner_identifies_outliers(tmp_path: pathlib.Path) -> None:
    cassette_dir = tmp_path / "cassettes"
    miner = OutlierCompetitorMiner(
        outlier_multiplier=5.0, mode="replay", cassette_dir=cassette_dir
    )
    cassette_dir.mkdir(parents=True, exist_ok=True)

    url = "https://www.googleapis.com/youtube/v3/search"
    params = {"part": "snippet", "q": "average salary", "maxResults": 10, "type": "video"}
    cache_path = miner._cache_path("GET", url, params)
    cache_path.write_text(
        json.dumps(
            {
                "items": [
                    {
                        "id": {"videoId": "vid1"},
                        "snippet": {
                            "title": "High performer",
                            "channelId": "ch1",
                            "channelTitle": "Big Channel",
                            "publishedAt": "2026-01-01T00:00:00Z",
                        },
                        "statistics": {"viewCount": "1000000", "subscriberCount": "100000"},
                    },
                    {
                        "id": {"videoId": "vid2"},
                        "snippet": {
                            "title": "Normal performer",
                            "channelId": "ch2",
                            "channelTitle": "Small Channel",
                            "publishedAt": "2026-01-01T00:00:00Z",
                        },
                        "statistics": {"viewCount": "10000", "subscriberCount": "100000"},
                    },
                ]
            }
        ),
        encoding="utf-8",
    )

    videos = miner.find_outliers("average salary")
    assert len(videos) == 2
    outliers = [v for v in videos if v.is_outlier]
    assert len(outliers) == 1
    assert outliers[0].video_id == "vid1"
    assert outliers[0].view_to_sub_ratio == 10.0  # 1000000/100000
    assert not videos[1].is_outlier  # ratio 0.1


def test_outlier_miner_replay_missing_cassette_raises(tmp_path: pathlib.Path) -> None:
    miner = OutlierCompetitorMiner(mode="replay", cassette_dir=tmp_path / "cassettes")
    with pytest.raises(ConnectorError, match="no cassette"):
        miner.find_outliers("average salary")


def test_outlier_miner_record_writes_cassette(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cassette_dir = tmp_path / "cassettes"
    miner = OutlierCompetitorMiner(mode="record", cassette_dir=cassette_dir)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"items": [{"id": {"videoId": "vid1"}, "snippet": {"title": "t", "channelId": "c", "channelTitle": "ch", "publishedAt": "2026-01-01T00:00:00Z"}, "statistics": {"viewCount": "500", "subscriberCount": "100"}}]},
        )

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        miner._client = client  # type: ignore[attr-defined]
        videos = miner.find_outliers("average salary")
    assert len(videos) == 1
    # ratio 500/100 = 5.0, multiplier 5.0 → not an outlier (5.0 > 5.0 is False)
    assert videos[0].is_outlier is False
    assert videos[0].view_to_sub_ratio == 5.0
    # cassette written
    cassettes = list(cassette_dir.glob("youtube_outlier_*.json"))
    assert len(cassettes) == 1


# ============================================================================
# TOP-04 — Pre-production demand gate
# ============================================================================
def test_demand_gate_passes_when_fresh_and_high_volume(tmp_path: pathlib.Path) -> None:
    from factory.data.topics import DemandGate

    db = tmp_path / "warehouse.sqlite3"
    # Use the warehouse schema so ats_snapshots exists
    from factory.app.migrate import connect
    schema_path = pathlib.Path("data/schema.sql")
    with connect(db) as conn:
        conn.executescript(schema_path.read_text())

    gate = DemandGate(db, stale_after_days=7, min_query_volume=1000.0)
    from datetime import date
    result = gate.evaluate(
        episode_id="ep-0001",
        evidence_views_per_day=5000.0,
        evidence_measured_at=date.today(),
    )
    assert result.passed is True
    assert result.stale is False
    assert result.query_volume_score == 1.0
    assert result.reasons == []


def test_demand_gate_fails_when_stale(tmp_path: pathlib.Path) -> None:
    from factory.data.topics import DemandGate

    db = tmp_path / "warehouse.sqlite3"
    from factory.app.migrate import connect
    schema_path = pathlib.Path("data/schema.sql")
    with connect(db) as conn:
        conn.executescript(schema_path.read_text())

    gate = DemandGate(db, stale_after_days=7, min_query_volume=1000.0)
    from datetime import date, timedelta
    result = gate.evaluate(
        episode_id="ep-0002",
        evidence_views_per_day=5000.0,
        evidence_measured_at=date.today() - timedelta(days=10),
    )
    assert result.passed is False
    assert result.stale is True
    assert any("days old" in r for r in result.reasons)


def test_demand_gate_fails_when_low_volume(tmp_path: pathlib.Path) -> None:
    from factory.data.topics import DemandGate

    db = tmp_path / "warehouse.sqlite3"
    from factory.app.migrate import connect
    schema_path = pathlib.Path("data/schema.sql")
    with connect(db) as conn:
        conn.executescript(schema_path.read_text())

    gate = DemandGate(db, stale_after_days=7, min_query_volume=10000.0)
    from datetime import date
    result = gate.evaluate(
        episode_id="ep-0003",
        evidence_views_per_day=500.0,
        evidence_measured_at=date.today(),
    )
    assert result.passed is False
    assert result.stale is False
    assert result.query_volume_score == 0.05  # 500/10000
    assert any("below floor" in r for r in result.reasons)


def test_demand_gate_outlier_videos_count_toward_volume(tmp_path: pathlib.Path) -> None:
    from factory.data.topics import DemandGate, CompetitorVideo

    db = tmp_path / "warehouse.sqlite3"
    from factory.app.migrate import connect
    schema_path = pathlib.Path("data/schema.sql")
    with connect(db) as conn:
        conn.executescript(schema_path.read_text())

    gate = DemandGate(db, stale_after_days=7, min_query_volume=10000.0)
    from datetime import date
    result = gate.evaluate(
        episode_id="ep-0004",
        evidence_views_per_day=2000.0,
        evidence_measured_at=date.today(),
        outlier_videos=[
            CompetitorVideo(
                video_id="v1", title="t", channel_id="c", channel_title="ch",
                views=8000, subscribers=1000, published_at="2026-01-01T00:00:00Z",
                view_to_sub_ratio=8.0, is_outlier=True,
            )
        ],
    )
    # 2000 + 8000 = 10000 → score 1.0 → passes
    assert result.passed is True
    assert result.query_volume_score == 1.0
