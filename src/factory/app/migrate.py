"""INF-07 — SQLite under migrations, WAL, and foreign keys.

Every SQLite file the factory keeps — the budget ledger, telemetry, the
warehouse — runs with the same three settings, and schema changes go through
one runner instead of ad-hoc ``CREATE TABLE IF NOT EXISTS`` scattered through
the code:

* **WAL** — readers never block the writer, so a dashboard query cannot stall
  a settlement;
* **foreign keys on** — SQLite's default is off, which means a child row can
  point at a parent that does not exist. On, it cannot;
* **migrations** — each schema change is a numbered, named, idempotent step
  recorded in ``schema_migrations``. Running the runner twice is a no-op the
  second time, and a database that has not seen a migration yet is brought
  forward in order.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    INTEGER PRIMARY KEY,
    name       TEXT    NOT NULL,
    applied_at TEXT    NOT NULL
);
"""


class MigrationError(RuntimeError):
    """A migration could not be applied."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str


def connect(db_path: Path | str) -> sqlite3.Connection:
    """The one way the factory opens a SQLite file: WAL + foreign keys."""
    conn = sqlite3.connect(db_path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def applied_versions(db_path: Path | str) -> list[int]:
    path = Path(db_path)
    if not path.exists():
        return []
    with connect(path) as conn:
        conn.executescript(SCHEMA_TABLE)
        rows = conn.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()
    return [int(r["version"]) for r in rows]


def migrate(db_path: Path | str, migrations: list[Migration]) -> list[int]:
    """Apply every pending migration in version order; return the applied set.

    Idempotent: a migration whose version is already recorded is skipped, so
    the runner is safe to call on every startup. Each migration runs in its
    own transaction — a half-applied schema is never left behind.
    """
    versions = [m.version for m in migrations]
    if len(set(versions)) != len(versions):
        raise MigrationError(f"duplicate migration versions: {versions}")
    if versions != sorted(versions):
        raise MigrationError(f"migrations must be given in version order: {versions}")

    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    applied: list[int] = []
    with connect(path) as conn:
        conn.executescript(SCHEMA_TABLE)
        done = {int(r["version"]) for r in
                conn.execute("SELECT version FROM schema_migrations").fetchall()}
        for migration in migrations:
            if migration.version in done:
                continue
            conn.execute("BEGIN IMMEDIATE")
            try:
                for statement in migration.sql.split(";"):
                    statement = statement.strip()
                    if statement:
                        conn.execute(statement)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                    (migration.version, migration.name, datetime.now(timezone.utc).isoformat()),
                )
                conn.execute("COMMIT")
            except Exception as exc:
                conn.execute("ROLLBACK")
                raise MigrationError(
                    f"migration {migration.version} ({migration.name}) failed: {exc}"
                ) from exc
            applied.append(migration.version)
    return applied
