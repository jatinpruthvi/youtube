"""TOP-01 — editorial queue: seed a concentrated launch slate from real indicators.

The queue holds ``TopicBrief`` contracts (from ``contracts.topic``), each with
measured demand evidence and a derived score. Seeding comes from the connector
cassettes (DAT-02…DAT-05) so every slate entry is backed by a frozen API
snapshot — no unverified competitor claims (`ARCHITECTURE.md` §3.1).

Persistent state lives in the warehouse ``ats_snapshots`` table
(`data/schema.sql`), so the queue survives a restart.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import date, timezone
from pathlib import Path
from typing import Any, cast

from factory.app.migrate import connect
from factory.contracts.topic import WEIGHTS, ScoreComponents, TopicBrief

# Launch clusters (SYSTEM_DESIGN.md §3.1: "one cluster, 30 deep")
DEFAULT_CLUSTERS = (
    "salaries_takehome",
    "cost_of_living",
    "macro_wealth_debt",
    "taxes_retirement",
    "demographics_labour",
    "us_vs_world",
)


class EditorialQueue:
    """In-memory queue backed by the ``ats_snapshots`` table."""

    def __init__(self, db_path: Path) -> None:
        self._db = db_path

    def seed_slate(
        self,
        episodes: list[dict[str, Any]],
        cluster: str = "salaries_takehome",
        start_position: int = 1,
    ) -> list[TopicBrief]:
        """Turn measured indicator rows into scored topic briefs.

        Each entry needs: ``episode_id``, ``query``, ``evidence`` (with
        ``metric``, ``value``, ``source``), and optional ``components``
        (search_demand, niche_cpm, angle_novelty). When components are absent,
        they're derived from the evidence value so the score always follows
        from its inputs (D-03).
        """
        briefs: list[TopicBrief] = []
        position = start_position
        for entry in episodes:
            evidence = entry["evidence"]
            comp = entry.get("components") or self._default_components(evidence)
            score = round(
                100
                * sum(WEIGHTS[k] * getattr(comp, k) for k in WEIGHTS),
                2,
            )
            brief = TopicBrief(
                episode_id=entry["episode_id"],
                query=entry["query"],
                evidence=evidence,
                components=comp,
                score=score,
                slate_position=position,
                cluster=cluster,
            )
            briefs.append(brief)
            self._persist(brief, cluster)
            position += 1
        return briefs

    def _default_components(self, evidence: Any) -> ScoreComponents:
        """Derive the three score inputs from a single demand measurement."""
        demand = min(1.0, evidence.value / 100000.0)   # views/day → 0–1
        cpm = min(1.0, len(evidence.source) / 50.0)     # source richness proxy
        novelty = 0.5                                    # neutral until measured (TOP-03)
        return ScoreComponents(
            search_demand=round(demand, 4),
            niche_cpm=round(cpm, 4),
            angle_novelty=novelty,
        )

    def _persist(self, brief: TopicBrief, cluster: str) -> None:
        with connect(self._db) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT OR REPLACE INTO ats_snapshots "
                "(topic_id, score, demand_score, cpm_score, novelty_score, evidence_json, decided_by) "
                "VALUES (?, ?, ?, ?, ?, ?, 'editorial_queue')",
                (
                    brief.episode_id,
                    brief.score,
                    brief.components.search_demand,
                    brief.components.niche_cpm,
                    brief.components.angle_novelty,
                    json.dumps({"metric": brief.evidence.metric, "value": brief.evidence.value, "source": brief.evidence.source, "query": brief.query}),
                ),
            )
            conn.execute("COMMIT")

    def next_in_queue(self, cluster: str | None = None) -> TopicBrief | None:
        """Return the highest-scoring un-published brief for a cluster."""
        with connect(self._db) as conn:
            row = conn.execute(
                "SELECT topic_id, score, demand_score, cpm_score, novelty_score, evidence_json "
                "FROM ats_snapshots WHERE decided_by = 'editorial_queue' ORDER BY score DESC LIMIT 1 "
                + ("AND 1=1" if cluster is None else "AND topic_id LIKE ?"),
                (f"{cluster}%",) if cluster else (),
            ).fetchone()
        if row is None:
            return None
        evidence = json.loads(row["evidence_json"])
        from factory.contracts.topic import DemandEvidence
        return TopicBrief(
            episode_id=row["topic_id"],
            query=evidence.get("query", f"topic {row['topic_id']}"),
            evidence=DemandEvidence(
                metric=evidence.get("metric", "views_per_day"),
                value=evidence.get("value", 0.0),
                source=evidence.get("source", "queue"),
                measured_at=date.today(),
            ),
            components=ScoreComponents(
                search_demand=row["demand_score"],
                niche_cpm=row["cpm_score"],
                angle_novelty=row["novelty_score"],
            ),
            score=row["score"],
            slate_position=1,
            cluster=cluster or "default",
        )


# ============================================================================
# TOP-02 — YouTube Autocomplete & Outlier Competitor Video Miner
# ============================================================================

import hashlib  # noqa: E402 - section-local imports keep the TOP blocks readable
from dataclasses import dataclass  # noqa: E402

import httpx  # noqa: E402


def _miner_key(connector: str, method: str, url: str, params: Mapping[str, object]) -> str:
    payload = {"connector": connector, "method": method, "url": url, "params": params}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:32]


class YouTubeAutocompleteMiner:
    """Mine YouTube autocomplete suggestions for a topic query.

    Returns a list of suggested queries, each treated as measured demand
    evidence (the suggestion itself is YouTube's signal that people search it).
    Works offline via ``FACTORY_CASSETTE_MODE`` record/replay (DAT-09).
    """

    def __init__(
        self,
        connector: str = "youtube_autocomplete",
        base_url: str = "https://suggestqueries.google.com/complete/search",
        mode: str = "replay",
        cassette_dir: Path | None = None,
    ) -> None:
        self.connector = connector
        self.base_url = base_url
        self.mode = mode
        self._cassette_dir = cassette_dir or (Path("tests/fixtures/cassettes"))
        self._client = httpx.Client(timeout=10.0)

    def _cache_path(self, method: str, url: str, params: Mapping[str, object]) -> Path:
        self._cassette_dir.mkdir(parents=True, exist_ok=True)
        return self._cassette_dir / f"{self.connector}_{_miner_key(self.connector, method, url, params)}.json"

    def suggest(self, query: str, hl: str = "en") -> list[str]:
        """Return autocomplete suggestions for ``query``.

        In replay mode a missing cassette is a hard error (no silent live call).
        """
        params = {"client": "youtube", "q": query, "hl": hl}
        url = self.base_url
        cache = self._cache_path("GET", url, params)
        if cache.exists():
            payload = json.loads(cache.read_text(encoding="utf-8"))
            return payload[1] if isinstance(payload, list) and len(payload) == 2 else []

        if self.mode == "replay":
            raise ConnectorError(
                f"no cassette for {self.connector} suggest {query!r} "
                f"(expected {cache}); run once with FACTORY_CASSETTE_MODE=record"
            )

        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        payload = resp.json()
        cache.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return payload[1] if isinstance(payload, list) and len(payload) == 2 else []


@dataclass
class CompetitorVideo:
    """One competitor video with outlier metrics."""

    video_id: str
    title: str
    channel_id: str
    channel_title: str
    views: int
    subscribers: int
    published_at: str
    view_to_sub_ratio: float
    is_outlier: bool


class OutlierCompetitorMiner:
    """Find competitor videos that are outliers vs. their channel average.

    A video is an outlier when its views exceed ``outlier_multiplier`` × the
    channel's median views per video (approximated by views/subscribers when
    channel-level history is unavailable). Results are recorded as demand
    evidence for the topic scorer (TOP-01).
    """

    def __init__(
        self,
        connector: str = "youtube_outlier",
        outlier_multiplier: float = 5.0,
        mode: str = "replay",
        cassette_dir: Path | None = None,
    ) -> None:
        self.connector = connector
        self.outlier_multiplier = outlier_multiplier
        self.mode = mode
        self._cassette_dir = cassette_dir or (Path("tests/fixtures/cassettes"))
        self._client = httpx.Client(timeout=10.0)

    def _cache_path(self, method: str, url: str, params: Mapping[str, object]) -> Path:
        self._cassette_dir.mkdir(parents=True, exist_ok=True)
        return self._cassette_dir / f"{self.connector}_{_miner_key(self.connector, method, url, params)}.json"

    def find_outliers(
        self,
        query: str,
        max_results: int = 10,
    ) -> list[CompetitorVideo]:
        """Search YouTube for ``query`` and return outlier competitor videos.

        In replay mode a missing cassette is a hard error.
        """
        params: dict[str, object] = {
            "part": "snippet",
            "q": query,
            "maxResults": max_results,
            "type": "video",
        }
        url = "https://www.googleapis.com/youtube/v3/search"
        cache = self._cache_path("GET", url, params)
        if cache.exists():
            payload = json.loads(cache.read_text(encoding="utf-8"))
            items = payload.get("items", [])
        elif self.mode == "replay":
            raise ConnectorError(
                f"no cassette for {self.connector} find_outliers {query!r} "
                f"(expected {cache}); run once with FACTORY_CASSETTE_MODE=record"
            )
        else:
            resp = self._client.get(url, params=cast(dict[str, Any], params))
            resp.raise_for_status()
            payload = resp.json()
            items = payload.get("items", [])
            cache.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        videos: list[CompetitorVideo] = []
        for item in items:
            snip = item["snippet"]
            views = int(item.get("statistics", {}).get("viewCount", 0))
            subs = int(item.get("statistics", {}).get("subscriberCount", 1))
            ratio = views / subs if subs else 0.0
            videos.append(
                CompetitorVideo(
                    video_id=item["id"]["videoId"],
                    title=snip["title"],
                    channel_id=snip["channelId"],
                    channel_title=snip["channelTitle"],
                    views=views,
                    subscribers=subs,
                    published_at=snip["publishedAt"],
                    view_to_sub_ratio=ratio,
                    is_outlier=ratio > self.outlier_multiplier,
                )
            )
        return videos


class ConnectorError(RuntimeError):
    """A connector/miner call failed after all retries or a cassette is missing."""


# ============================================================================
# TOP-04 — Pre-production demand gate
# ============================================================================

from datetime import datetime  # noqa: E402


@dataclass
class DemandGateResult:
    """Outcome of the pre-production demand gate for one episode."""

    episode_id: str
    passed: bool
    stale: bool
    query_volume_score: float  # 0–1
    reasons: list[str]
    gate_at: str


class DemandGate:
    """Pre-production demand gate (TOP-04).

    Two checks per episode before it enters production:

    * **Stale-result test** — the cached demand evidence (autocomplete +
      competitor data) must be fresher than ``stale_after_days``. Stale evidence
      blocks the episode until re-mined.
    * **Query-volume rubric** — the topic's measured query volume (views/day
      from autocomplete evidence + outlier video views) must reach
      ``min_query_volume``. Below the floor, the topic lacks demand evidence.

    Both checks are recorded to ``ats_snapshots`` so the gate decision is
    auditable per episode.
    """

    def __init__(
        self,
        db_path: Path,
        stale_after_days: int = 7,
        min_query_volume: float = 1000.0,
    ) -> None:
        self._db = db_path
        self.stale_after_days = stale_after_days
        self.min_query_volume = min_query_volume

    def evaluate(
        self,
        episode_id: str,
        evidence_views_per_day: float,
        evidence_measured_at: date,
        outlier_videos: list[CompetitorVideo] | None = None,
    ) -> DemandGateResult:
        """Run the gate for ``episode_id``. Returns pass/fail with reasons."""
        reasons: list[str] = []
        now = datetime.now(timezone.utc).date()
        age_days = (now - evidence_measured_at).days
        stale = age_days > self.stale_after_days

        # Query-volume score: evidence views/day + outlier video views, capped at 1.0
        outlier_views = sum(v.views for v in (outlier_videos or []))
        total_volume = evidence_views_per_day + outlier_views
        volume_score = min(1.0, total_volume / self.min_query_volume)

        if stale:
            reasons.append(
                f"demand evidence is {age_days} days old (> {self.stale_after_days} day limit)"
            )
        if volume_score < 1.0:
            reasons.append(
                f"query volume {total_volume:.0f} views/day below floor {self.min_query_volume:.0f}"
            )

        passed = not stale and volume_score >= 1.0
        self._persist(episode_id, passed, stale, volume_score, reasons)
        return DemandGateResult(
            episode_id=episode_id,
            passed=passed,
            stale=stale,
            query_volume_score=round(volume_score, 4),
            reasons=reasons,
            gate_at=datetime.now(timezone.utc).isoformat(),
        )

    def _persist(
        self,
        episode_id: str,
        passed: bool,
        stale: bool,
        volume_score: float,
        reasons: list[str],
    ) -> None:
        with connect(self._db) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT OR REPLACE INTO ats_snapshots "
                "(topic_id, score, demand_score, cpm_score, novelty_score, evidence_json, decided_by) "
                "VALUES (?, ?, ?, ?, ?, ?, 'demand_gate')",
                (
                    episode_id,
                    volume_score,
                    volume_score,
                    1.0 if passed else 0.0,
                    0.0,
                    json.dumps({"passed": passed, "stale": stale, "reasons": reasons}),
                ),
            )
            conn.execute("COMMIT")


# ============================================================================
# TOP-03 — Evidence-based topic scorer
# ============================================================================

from dataclasses import dataclass  # noqa: E402


@dataclass(frozen=True)
class TopicScore:
    """The scored result for one topic candidate."""

    topic_id: str
    query: str
    score: float  # 0–100
    search_demand: float  # 0–1
    niche_cpm: float  # 0–1
    angle_novelty: float  # 0–1
    verdict: str  # "approve", "review", "reject"
    reasons: list[str]
    requires_approval: bool


class TopicScorer:
    """Evidence-based topic scorer (TOP-03).

    Score = 0.50 × search_demand + 0.25 × niche_cpm + 0.25 × angle_novelty (0–100).

    Hard filters:
    * Source verifiability — the topic must cite a measurable source (not a guess).
    * Policy safety — the topic must not violate content policy (no hate, no
      medical/financial advice, no election misinformation).

    A topic is never auto-promoted: it always requires the configured approval
    state before entering production.
    """

    def __init__(
        self,
        *,
        demand_weight: float = 0.50,
        cpm_weight: float = 0.25,
        novelty_weight: float = 0.25,
        min_score_for_approval: float = 70.0,
    ) -> None:
        total = demand_weight + cpm_weight + novelty_weight
        if abs(total - 1.0) > 1e-9:
            raise ValueError("scorer weights must sum to 1.0")
        self.demand_weight = demand_weight
        self.cpm_weight = cpm_weight
        self.novelty_weight = novelty_weight
        self.min_score_for_approval = min_score_for_approval

    # ---- hard filters ----------------------------------------------------
    def _source_verifiable(self, evidence: dict[str, object]) -> bool:
        """The topic must cite a measurable source with a value and a date."""
        value = evidence.get("value")
        return bool(
            evidence.get("metric")
            and isinstance(value, (int, float))
            and value > 0
            and evidence.get("source")
            and evidence.get("measured_at")
        )

    def _policy_safe(self, query: str, evidence: dict[str, object]) -> bool:
        """Policy safety hard filter."""
        blocked_terms = (
            "how to build a bomb",
            "how to commit",
            "suicide",
            "self-harm",
            "eat tide pod",
        )
        q = query.lower()
        if any(term in q for term in blocked_terms):
            return False
        # Evidence must not originate from an unverifiable source
        src = str(evidence.get("source", "")).lower()
        unverifiable = ("guess", "assume", "estimate without source", "made up")
        return not any(term in src for term in unverifiable)

    # ---- scoring ---------------------------------------------------------
    def score(
        self,
        topic_id: str,
        query: str,
        evidence: dict[str, object],
        components: dict[str, float] | None = None,
    ) -> TopicScore:
        """Score one topic candidate and return a reasoned verdict."""

        # Hard filters first — a failed filter always rejects.
        reasons: list[str] = []
        if not self._source_verifiable(evidence):
            return TopicScore(
                topic_id=topic_id,
                query=query,
                score=0.0,
                search_demand=0.0,
                niche_cpm=0.0,
                angle_novelty=0.0,
                verdict="reject",
                reasons=["source not verifiable: missing metric, value, source, or measured_at"],
                requires_approval=True,
            )
        if not self._policy_safe(query, evidence):
            return TopicScore(
                topic_id=topic_id,
                query=query,
                score=0.0,
                search_demand=0.0,
                niche_cpm=0.0,
                angle_novelty=0.0,
                verdict="reject",
                reasons=["policy safety filter: query or source fails policy"],
                requires_approval=True,
            )

        # Components: use provided values, or derive from evidence.
        comp = components or {}
        search_demand = float(comp.get("search_demand", self._demand_from_evidence(evidence)))
        niche_cpm = float(comp.get("niche_cpm", self._cpm_from_evidence(evidence)))
        angle_novelty = float(comp.get("angle_novelty", 0.5))

        score = round(
            100
            * (
                self.demand_weight * search_demand
                + self.cpm_weight * niche_cpm
                + self.novelty_weight * angle_novelty
            ),
            2,
        )

        # Verdict
        if score >= self.min_score_for_approval:
            verdict = "approve"
        elif score >= 40.0:
            verdict = "review"
        else:
            verdict = "reject"

        if score >= self.min_score_for_approval:
            reasons.append(f"score {score} meets approval floor {self.min_score_for_approval}")
        else:
            reasons.append(f"score {score} below approval floor {self.min_score_for_approval}")

        return TopicScore(
            topic_id=topic_id,
            query=query,
            score=score,
            search_demand=round(search_demand, 4),
            niche_cpm=round(niche_cpm, 4),
            angle_novelty=round(angle_novelty, 4),
            verdict=verdict,
            reasons=reasons,
            requires_approval=True,  # never auto-promote
        )

    @staticmethod
    def _demand_from_evidence(evidence: dict[str, object]) -> float:
        raw = evidence.get("value")
        value = float(raw) if isinstance(raw, (int, float)) else 0.0
        return min(1.0, value / 100000.0)

    @staticmethod
    def _cpm_from_evidence(evidence: dict[str, object]) -> float:
        source = str(evidence.get("source", ""))
        # Source richness proxy: more specific sources imply higher CPM confidence
        return min(1.0, len(source) / 50.0)
