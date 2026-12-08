"""INF-07 — the fixture warehouse the restore smoke test rebuilds.

Not the real warehouse (that is the DAT track); the smallest database that
still exercises what INF-07 promises: migrations applied in order, foreign
keys that actually bite, and rows worth backing up. Two episodes, each with
one artifact row pointing at a content hash in the store.
"""

from __future__ import annotations

from pathlib import Path

from .migrate import Migration, connect, migrate

WAREHOUSE_MIGRATIONS = [
    Migration(
        version=1,
        name="episodes",
        sql="""
        CREATE TABLE IF NOT EXISTS episodes (
            id         TEXT PRIMARY KEY,
            title      TEXT NOT NULL,
            status     TEXT NOT NULL DEFAULT 'draft',
            created_at TEXT NOT NULL
        );
        """,
    ),
    Migration(
        version=2,
        name="artifacts",
        sql="""
        CREATE TABLE IF NOT EXISTS artifacts (
            episode_id TEXT NOT NULL REFERENCES episodes(id),
            kind       TEXT NOT NULL,
            sha256     TEXT NOT NULL,
            PRIMARY KEY (episode_id, kind, sha256)
        );
        """,
    ),
]

FIXTURE_EPISODES = [
    ("ep-0001", "The Quiet Arithmetic of a Data Documentary", "published", "2026-11-20T09:00:00+00:00"),
    ("ep-0002", "What a Thousand Episodes Cost", "published", "2026-11-21T09:00:00+00:00"),
]

FIXTURE_ARTIFACTS = [
    ("ep-0001", "master", "a" * 64),
    ("ep-0001", "qc-report", "b" * 64),
    ("ep-0002", "master", "c" * 64),
]


def build_fixture_warehouse(db_path: Path | str) -> list[int]:
    """Migrate a fresh database and load the fixture rows. Returns applied versions."""
    applied = migrate(db_path, WAREHOUSE_MIGRATIONS)
    with connect(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany(
            "INSERT OR IGNORE INTO episodes (id, title, status, created_at) VALUES (?, ?, ?, ?)",
            FIXTURE_EPISODES,
        )
        conn.executemany(
            "INSERT OR IGNORE INTO artifacts (episode_id, kind, sha256) VALUES (?, ?, ?)",
            FIXTURE_ARTIFACTS,
        )
        conn.execute("COMMIT")
    return applied


def warehouse_counts(db_path: Path | str) -> dict[str, int]:
    with connect(db_path) as conn:
        episodes = conn.execute("SELECT COUNT(*) AS n FROM episodes").fetchone()["n"]
        artifacts = conn.execute("SELECT COUNT(*) AS n FROM artifacts").fetchone()["n"]
    return {"episodes": int(episodes), "artifacts": int(artifacts)}
