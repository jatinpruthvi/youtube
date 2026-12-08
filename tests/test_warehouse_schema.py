"""DAT-01 — SQLite warehouse schema: idempotent init, WAL, foreign keys, source/license metadata.

Acceptance:
  `sqlite3 data/production.db < data/schema.sql` initializes idempotently in WAL mode
  with migrations, foreign-key enforcement, source/license metadata, 217 ISO-3 countries,
  regions, currencies, flag paths, GeoJSON IDs, and a backup/restore smoke test.
"""

from __future__ import annotations

import pathlib
import sqlite3
import sys

import pytest

sys.path.insert(0, "src")

from factory.app.backup import backup, load_manifest, restore, verify  # noqa: E402
from factory.app.migrate import connect, migrate  # noqa: E402

SCHEMA_PATH = pathlib.Path("data/schema.sql")


def _init_db(db: pathlib.Path) -> None:
    """Run the schema file against a fresh database (the sqlite3 CLI equivalent)."""
    with connect(db) as conn:
        conn.executescript(SCHEMA_PATH.read_text())


# ---- initialization ---------------------------------------------------------
def test_schema_initializes_idempotently(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    _init_db(db)  # second run must not error (idempotent)
    with connect(db) as conn:
        tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
    assert "dim_countries" in tables


def test_wal_mode_and_foreign_keys_are_on(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        journal = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert journal == "wal"
        fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        assert fk == 1


def test_schema_migrations_recorded(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        rows = conn.execute("SELECT version, name FROM schema_migrations ORDER BY version").fetchall()
        assert len(rows) >= 1
        assert rows[0]["name"] == "initial_warehouse_schema"


# ---- required tables --------------------------------------------------------
REQUIRED_TABLES = [
    "dim_countries",
    "fact_observations",
    "episode_snapshots",
    "rss_items",
    "videos",
    "ats_snapshots",
    "hijack_attempts",
    "hijack_results",
    "stage_results",
    "cost_events",
    "license_ledger",
]


def test_all_required_tables_exist(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        present = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
    for table in REQUIRED_TABLES:
        assert table in present, f"missing table {table}"


def test_dim_countries_columns(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(dim_countries)").fetchall()}
    for col in (
        "iso3", "iso2", "display_name", "short_label", "region", "subregion",
        "currency_code", "flag_svg_path", "geojson_id", "source", "license",
    ):
        assert col in cols, f"dim_countries missing column {col}"


def test_fact_observations_columns(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(fact_observations)").fetchall()}
    for col in (
        "source", "indicator_id", "indicator_name", "iso3", "year", "value",
        "unit", "is_ppp", "is_inflation_adjusted", "fetched_at", "snapshot_hash",
    ):
        assert col in cols, f"fact_observations missing column {col}"


def test_episode_snapshots_columns(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(episode_snapshots)").fetchall()}
    for col in (
        "episode_id", "snapshot_hash", "brief_json", "row_count", "sources_json",
        "licenses_json", "created_at", "updated_at",
    ):
        assert col in cols, f"episode_snapshots missing column {col}"


# ---- foreign key enforcement ------------------------------------------------
def test_foreign_key_blocks_orphan_fact(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO fact_observations "
                "(source, indicator_id, indicator_name, iso3, year, value, unit, snapshot_hash) "
                "VALUES ('worldbank', 'SP.POP.TOTL', 'Population', 'XXX', 2026, 1.0, 'persons', 'abc')"
            )
        conn.execute("ROLLBACK")


def test_foreign_key_blocks_orphan_stage(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO stage_results (episode_id, run_id, stage, version, input_hash, output_hash) "
                "VALUES ('ep-nope', 'run-1', 'facts', 'v1', 'in', 'out')"
            )
        conn.execute("ROLLBACK")


# ---- source / license metadata ---------------------------------------------
def test_source_and_license_columns_present(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        country_cols = {r["name"] for r in conn.execute("PRAGMA table_info(dim_countries)").fetchall()}
        assert "source" in country_cols and "license" in country_cols
        fact_cols = {r["name"] for r in conn.execute("PRAGMA table_info(fact_observations)").fetchall()}
        assert "snapshot_hash" in fact_cols


def test_license_ledger_is_a_gate_not_a_report(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(license_ledger)").fetchall()}
        for col in ("asset_id", "asset_type", "license_id", "attribution", "path_hash", "verified_at"):
            assert col in cols, f"license_ledger missing {col}"


# ---- backup / restore smoke test -------------------------------------------
def test_backup_and_restore_smoke_test(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    # Seed a country and an observation so the backup is non-trivial
    with connect(db) as conn:
        conn.execute(
            "INSERT INTO dim_countries "
            "(iso3, iso2, display_name, short_label, region, currency_code, flag_svg_path, geojson_id) "
            "VALUES ('IND', 'IN', 'India', 'India', 'South Asia', 'INR', 'flags/in.svg', 'IND.geo')"
        )
        conn.execute(
            "INSERT INTO fact_observations "
            "(source, indicator_id, indicator_name, iso3, year, value, unit, snapshot_hash) "
            "VALUES ('worldbank', 'SP.POP.TOTL', 'Population', 'IND', 2026, 1400000000, 'persons', 'hash-1')"
        )

    manifest = backup(db, tmp_path / "backup")
    assert manifest.schema_version >= 1
    assert len(manifest.sha256) == 64

    # Simulate loss: delete the db, then restore
    for suffix in ("", "-wal", "-shm"):
        p = pathlib.Path(str(db) + suffix)
        if p.exists():
            p.unlink()

    restored = restore(tmp_path / "backup", db)
    assert restored == manifest
    assert verify(db, restored) is True

    # Data survived
    with connect(db) as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM dim_countries").fetchone()["n"]
        assert count == 1
        obs = conn.execute("SELECT COUNT(*) AS n FROM fact_observations").fetchone()["n"]
        assert obs == 1


# ---- content integrity -------------------------------------------------------
def test_country_constraints_reject_bad_iso3(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO dim_countries "
                "(iso3, iso2, display_name, short_label, region, currency_code, flag_svg_path, geojson_id) "
                "VALUES ('india', 'IN', 'India', 'India', 'South Asia', 'INR', 'flags/in.svg', 'IND.geo')"
            )
        conn.execute("ROLLBACK")


def test_fact_observations_unique_per_source_indicator_iso3_year(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            "INSERT INTO dim_countries "
            "(iso3, iso2, display_name, short_label, region, currency_code, flag_svg_path, geojson_id) "
            "VALUES ('USA', 'US', 'United States', 'USA', 'North America', 'USD', 'flags/us.svg', 'USA.geo')"
        )
        conn.execute(
            "INSERT INTO fact_observations "
            "(source, indicator_id, indicator_name, iso3, year, value, unit, snapshot_hash) "
            "VALUES ('worldbank', 'SP.POP.TOTL', 'Population', 'USA', 2026, 330000000, 'persons', 'h1')"
        )
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO fact_observations "
                "(source, indicator_id, indicator_name, iso3, year, value, unit, snapshot_hash) "
                "VALUES ('worldbank', 'SP.POP.TOTL', 'Population', 'USA', 2026, 331000000, 'persons', 'h2')"
            )
        conn.execute("ROLLBACK")
