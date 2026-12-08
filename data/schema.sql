-- ============================================================================
-- data/schema.sql — Production warehouse schema for the data documentary factory
--
-- Idempotent: safe to run against an existing database; each statement either
-- creates or migrates in place. Runs in WAL mode with foreign keys enforced.
--
-- Tiers (SYSTEM_DESIGN.md §8):
--   T0 cache     — scene mp4s, temp wavs, intermediate frames (deleted after mux)
--   T1 record    — snapshots, DataBrief, SceneGraph, QC reports, receipts (forever)
--   T2 media     — masters, FLAC audio (90-day window)
-- ============================================================================

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- Schema migrations (one runner, shared with src/factory/app/migrate.py)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    INTEGER PRIMARY KEY,
    name       TEXT    NOT NULL,
    applied_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- ---------------------------------------------------------------------------
-- dim_countries — 217 ISO-3 countries, regions, currencies, flag & GeoJSON refs
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_countries (
    iso3            TEXT    PRIMARY KEY,
    iso2            TEXT    NOT NULL,
    display_name    TEXT    NOT NULL,
    short_label     TEXT    NOT NULL,
    region          TEXT    NOT NULL,
    subregion       TEXT,
    currency_code   TEXT    NOT NULL,
    flag_svg_path   TEXT    NOT NULL,
    geojson_id      TEXT    NOT NULL,
    source          TEXT    NOT NULL DEFAULT 'ISO 3166-1',
    license         TEXT    NOT NULL DEFAULT 'CC-BY-4.0',
    created_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (length(iso3) = 3 AND iso3 = UPPER(iso3)),
    CHECK (length(iso2) = 2 AND iso2 = UPPER(iso2)),
    CHECK (length(currency_code) = 3 AND currency_code = UPPER(currency_code))
);

CREATE INDEX IF NOT EXISTS dim_countries_region ON dim_countries (region);
CREATE INDEX IF NOT EXISTS dim_countries_currency ON dim_countries (currency_code);

-- ---------------------------------------------------------------------------
-- fact_observations — raw indicator rows from World Bank, FRED, OECD, IMF, OWID, DBnomics, UN Data
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_observations (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    source               TEXT    NOT NULL,
    indicator_id         TEXT    NOT NULL,
    indicator_name       TEXT    NOT NULL,
    iso3                 TEXT    NOT NULL REFERENCES dim_countries(iso3),
    year                 INTEGER NOT NULL,
    value                REAL    NOT NULL,
    unit                 TEXT    NOT NULL,
    is_ppp               INTEGER NOT NULL DEFAULT 0,
    is_inflation_adjusted INTEGER NOT NULL DEFAULT 0,
    fetched_at           TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    snapshot_hash        TEXT    NOT NULL,
    UNIQUE (source, indicator_id, iso3, year),
    CHECK (year >= 1800 AND year <= 2100),
    CHECK (is_ppp IN (0, 1)),
    CHECK (is_inflation_adjusted IN (0, 1))
);

CREATE INDEX IF NOT EXISTS fact_observations_iso3 ON fact_observations (iso3);
CREATE INDEX IF NOT EXISTS fact_observations_source ON fact_observations (source);
CREATE INDEX IF NOT EXISTS fact_observations_year ON fact_observations (year);
CREATE INDEX IF NOT EXISTS fact_observations_snapshot ON fact_observations (snapshot_hash);

-- ---------------------------------------------------------------------------
-- episode_snapshots — frozen row-sets keyed by episode (T1 record, forever)
-- Any published number must be re-derivable and citable from here.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS episode_snapshots (
    episode_id       TEXT    PRIMARY KEY,
    snapshot_hash    TEXT    NOT NULL UNIQUE,
    brief_json       TEXT    NOT NULL,
    row_count        INTEGER NOT NULL DEFAULT 0,
    sources_json     TEXT    NOT NULL DEFAULT '[]',
    licenses_json    TEXT    NOT NULL DEFAULT '[]',
    created_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (length(episode_id) >= 6)
);

CREATE INDEX IF NOT EXISTS episode_snapshots_hash ON episode_snapshots (snapshot_hash);

-- ---------------------------------------------------------------------------
-- rss_items — RSS feed items discovered by the topic miner
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rss_items (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    feed_url       TEXT    NOT NULL,
    title          TEXT    NOT NULL,
    link           TEXT    NOT NULL UNIQUE,
    published_at   TEXT,
    fetched_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    relevance_score REAL,
    queued_at      TEXT
);

CREATE INDEX IF NOT EXISTS rss_items_feed ON rss_items (feed_url);
CREATE INDEX IF NOT EXISTS rss_items_queued ON rss_items (queued_at);

-- ---------------------------------------------------------------------------
-- videos — the episode record (one row per published or drafted video)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS videos (
    id                TEXT    PRIMARY KEY,
    title             TEXT    NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'draft',
    episode_snapshot_id TEXT REFERENCES episode_snapshots(episode_id),
    scenegraph_hash   TEXT,
    audio_hash        TEXT,
    master_hash       TEXT,
    preset            TEXT    NOT NULL DEFAULT '1440p60',
    duration_sec      INTEGER,
    youtube_video_id  TEXT    UNIQUE,
    facebook_video_id TEXT    UNIQUE,
    visibility        TEXT    NOT NULL DEFAULT 'private',
    published_at      TEXT,
    created_at        TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at        TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (length(id) >= 6),
    CHECK (status IN ('draft', 'rendering', 'qa_pending', 'approved', 'published', 'quarantined'))
);

CREATE INDEX IF NOT EXISTS videos_status ON videos (status);
CREATE INDEX IF NOT EXISTS videos_preset ON videos (preset);
CREATE INDEX IF NOT EXISTS videos_created ON videos (created_at);

-- ---------------------------------------------------------------------------
-- ats_snapshots — automated topic scoring snapshots (demand gate evidence)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ats_snapshots (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id         TEXT    NOT NULL,
    score            REAL    NOT NULL,
    demand_score     REAL    NOT NULL,
    cpm_score        REAL    NOT NULL,
    novelty_score    REAL    NOT NULL,
    evidence_json    TEXT    NOT NULL DEFAULT '{}',
    decided_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    decided_by       TEXT    NOT NULL DEFAULT 'system',
    CHECK (score >= 0 AND score <= 100)
);

CREATE INDEX IF NOT EXISTS ats_snapshots_topic ON ats_snapshots (topic_id);
CREATE INDEX IF NOT EXISTS ats_snapshots_score ON ats_snapshots (score DESC);

-- ---------------------------------------------------------------------------
-- hijack_attempts — recorded attempts to insert unverified claims (defense log)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hijack_attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id  TEXT    NOT NULL REFERENCES videos(id),
    stage       TEXT    NOT NULL,
    claim_text  TEXT    NOT NULL,
    source_ref  TEXT,
    detected_by TEXT    NOT NULL,
    detected_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    disposition TEXT    NOT NULL DEFAULT 'blocked',
    CHECK (disposition IN ('blocked', 'repaired', 'allowed_with_citation'))
);

CREATE INDEX IF NOT EXISTS hijack_attempts_episode ON hijack_attempts (episode_id);
CREATE INDEX IF NOT EXISTS hijack_attempts_stage ON hijack_attempts (stage);

-- ---------------------------------------------------------------------------
-- hijack_results — outcome of each attempted repair or block
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hijack_results (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id        INTEGER NOT NULL REFERENCES hijack_attempts(id),
    verdict           TEXT    NOT NULL,
    new_hash          TEXT,
    notes             TEXT,
    resolved_at       TEXT,
    CHECK (verdict IN ('transient', 'repairable', 'permanent', 'suspected_corruption'))
);

CREATE INDEX IF NOT EXISTS hijack_results_attempt ON hijack_results (attempt_id);
CREATE INDEX IF NOT EXISTS hijack_results_verdict ON hijack_results (verdict);

-- ---------------------------------------------------------------------------
-- stage_results — the stage table IS the queue (SYSTEM_DESIGN.md A4)
-- One writer, claim with conditional UPDATE, append-only state.
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stage_results (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id    TEXT    NOT NULL REFERENCES videos(id),
    run_id        TEXT    NOT NULL,
    stage         TEXT    NOT NULL,
    version       TEXT    NOT NULL,
    input_hash    TEXT    NOT NULL,
    output_hash   TEXT    NOT NULL,
    verdict       TEXT    NOT NULL DEFAULT 'pending',
    retry_no      INTEGER NOT NULL DEFAULT 0,
    cost_usd      REAL    NOT NULL DEFAULT 0.0,
    gpu_minutes   REAL    NOT NULL DEFAULT 0.0,
    review_min    REAL    NOT NULL DEFAULT 0.0,
    created_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (verdict IN ('pending', 'ok', 'repaired', 'quarantined', 'blocked'))
);

CREATE INDEX IF NOT EXISTS stage_results_episode ON stage_results (episode_id);
CREATE INDEX IF NOT EXISTS stage_results_stage ON stage_results (stage);
CREATE INDEX IF NOT EXISTS stage_results_verdict ON stage_results (verdict);

-- ---------------------------------------------------------------------------
-- cost_events — per-stage cost ledger (feeds INF-08 / INF-05 telemetry)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cost_events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    stage_result_id INTEGER REFERENCES stage_results(id),
    category      TEXT    NOT NULL,
    usd           REAL    NOT NULL,
    estimated_usd REAL    NOT NULL,
    resource_minutes REAL NOT NULL DEFAULT 0,
    provider      TEXT    NOT NULL,
    recorded_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (usd >= 0),
    CHECK (estimated_usd >= 0)
);

CREATE INDEX IF NOT EXISTS cost_events_category ON cost_events (category);
CREATE INDEX IF NOT EXISTS cost_events_recorded ON cost_events (recorded_at);

-- ---------------------------------------------------------------------------
-- license_ledger — every asset with its license and attribution (gate, not report)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS license_ledger (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id       TEXT    NOT NULL,
    asset_type     TEXT    NOT NULL,
    license_id     TEXT    NOT NULL,
    attribution    TEXT    NOT NULL,
    path_hash      TEXT    NOT NULL,
    verified_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    expires_at     TEXT
);

CREATE INDEX IF NOT EXISTS license_ledger_asset ON license_ledger (asset_id);
CREATE INDEX IF NOT EXISTS license_ledger_verified ON license_ledger (verified_at);

-- ---------------------------------------------------------------------------
-- Migration records for this schema file itself
-- ---------------------------------------------------------------------------
INSERT OR IGNORE INTO schema_migrations (version, name, applied_at)
VALUES (1, 'initial_warehouse_schema', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'));
