"""INF-07 — backup, restore, and verification with a manifest.

A backup is two things: a consistent copy of the database (taken with
SQLite's own backup API, so a writer mid-transaction cannot produce a torn
file) and a **manifest** — the copy's SHA-256, its size, and the schema
version it carries. The manifest is what makes the backup *checkable*:
restore copies the file back and hashes it against the manifest, and a
verification run does the same thing on demand.

Both commands exit non-zero on failure, because a restore that silently
produced a different database is worse than no restore at all — it would be
believed.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .migrate import connect
from .store import sha256_file

MANIFEST_NAME = "manifest.json"


class BackupError(RuntimeError):
    """A backup, restore, or verification failed."""


@dataclass(frozen=True)
class Manifest:
    db_name: str
    sha256: str
    size_bytes: int
    schema_version: int
    created_at: str

    def to_json(self) -> dict[str, object]:
        return {
            "db_name": self.db_name,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "schema_version": self.schema_version,
            "created_at": self.created_at,
        }

    @classmethod
    def from_json(cls, payload: dict[str, object]) -> "Manifest":
        try:
            return cls(
                db_name=str(payload["db_name"]),
                sha256=str(payload["sha256"]),
                size_bytes=int(payload["size_bytes"]),  # type: ignore[arg-type]
                schema_version=int(payload["schema_version"]),  # type: ignore[arg-type]
                created_at=str(payload["created_at"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise BackupError(f"manifest is malformed: {exc}") from exc


def _schema_version(db_path: Path) -> int:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations"
        ).fetchone()
    return int(row["v"])


def backup(db_path: Path | str, dest_dir: Path | str) -> Manifest:
    """Copy ``db_path`` consistently into ``dest_dir`` and write the manifest."""
    source = Path(db_path)
    if not source.exists():
        raise BackupError(f"nothing to back up: {source} does not exist")
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / source.name

    # sqlite3's backup API copies a consistent snapshot even while another
    # connection holds a write transaction; a plain file copy does not.
    with connect(source) as src, sqlite3.connect(target) as dst:
        src.backup(dst)

    manifest = Manifest(
        db_name=source.name,
        sha256=sha256_file(target),
        size_bytes=target.stat().st_size,
        schema_version=_schema_version(target),
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    (dest / MANIFEST_NAME).write_text(json.dumps(manifest.to_json(), indent=2, sort_keys=True))
    return manifest


def load_manifest(backup_dir: Path | str) -> Manifest:
    path = Path(backup_dir) / MANIFEST_NAME
    if not path.exists():
        raise BackupError(f"no manifest at {path}: not a backup directory")
    try:
        return Manifest.from_json(json.loads(path.read_text()))
    except json.JSONDecodeError as exc:
        raise BackupError(f"manifest at {path} is not valid JSON: {exc}") from exc


def verify(db_path: Path | str, manifest: Manifest) -> bool:
    """Hash ``db_path`` and compare with the manifest. False, never a guess."""
    path = Path(db_path)
    if not path.exists():
        return False
    return sha256_file(path) == manifest.sha256 and path.stat().st_size == manifest.size_bytes


def restore(backup_dir: Path | str, dest_path: Path | str) -> Manifest:
    """Copy the backup back and verify it against the manifest.

    The copy is verified *before* it is put in place: a backup whose bytes do
    not match its manifest raises instead of installing a database nobody
    checked.
    """
    manifest = load_manifest(backup_dir)
    source = Path(backup_dir) / manifest.db_name
    if not source.exists():
        raise BackupError(f"the backup file {source} is missing")
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=".restore-")
    try:
        with open(fd, "wb") as handle:
            shutil.copyfileobj(open(source, "rb"), handle)
        if not verify(tmp, manifest):
            raise BackupError(
                f"the restored copy does not match the manifest "
                f"(expected sha256 {manifest.sha256}): refusing to install it"
            )
        import os

        os.replace(tmp, dest)
    except BaseException:
        try:
            import os

            os.unlink(tmp)
        except OSError:
            pass
        raise
    return manifest
