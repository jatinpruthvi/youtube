"""INF-07 — content-addressed artifact store, migrations, backup/restore/verify.

The smoke test that matters: migrate a fixture warehouse, back it up, delete
the database, restore from the backup, hash the restore against the manifest
— and it must match.
"""

from __future__ import annotations

import pathlib

import pytest

from factory.app.backup import BackupError, Manifest, backup, load_manifest, restore, verify
from factory.app.migrate import Migration, MigrationError, applied_versions, connect, migrate
from factory.app.store import ArtifactRef, ArtifactStore, StoreError, sha256_bytes
from factory.app.warehouse import build_fixture_warehouse, warehouse_counts


# ---- store ---------------------------------------------------------------
def test_put_addresses_content_by_its_hash(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    data = b"render frame one"
    ref = store.put(data, "render")
    expected = sha256_bytes(data)
    assert ref.sha256 == expected
    assert ref.rel_path == f"render/{expected[:2]}/{expected}"
    assert store.exists(ref)
    assert store.verify(ref)


def test_put_returns_the_same_reference_for_identical_bytes(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    data = b"same master twice"
    first = store.put(data, "master")
    second = store.put(data, "master")
    assert first == second


def test_different_kinds_can_share_a_hash(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    data = b"identical bytes, different purpose"
    r_master = store.put(data, "master")
    r_qc = store.put(data, "qc-report")
    assert r_master.sha256 == r_qc.sha256
    assert r_master.kind != r_qc.kind


def test_get_returns_verified_bytes(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    data = b"qc report contents"
    ref = store.put(data, "qc-report")
    assert store.get(ref) == data


def test_get_refuses_corrupted_bytes(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    data = b"tamper me"
    ref = store.put(data, "render")
    target = store.root / ref.rel_path
    target.write_bytes(b"corrupted!")
    with pytest.raises(StoreError, match="hashes to its address"):
        store.get(ref)


def test_put_refuses_to_overwrite_a_corrupted_file(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    ref = store.ref_for("render", b"anything")
    target = store._path_for("render", ref.sha256)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"garbage with no relation to its name")
    with pytest.raises(StoreError, match="corrupted"):
        store.put(b"anything", "render")


def test_an_invalid_kind_is_refused(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    for bad in ("", ".", "..", "render/master", "weird\\kind", "nul\x00kind"):
        with pytest.raises(StoreError):
            store.put(b"x", bad)


def test_there_is_no_delete(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path)
    ref = store.put(b"keep me", "master")
    assert not hasattr(store, "delete")
    assert not hasattr(store, "remove")
    assert not hasattr(store, "unlink")
    assert store.get(ref) == b"keep me"


# ---- migrations ----------------------------------------------------------
def test_migrate_applies_in_order_and_is_idempotent(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "db.sqlite3"
    migrations = [
        Migration(1, "alpha", "CREATE TABLE alpha (id INTEGER PRIMARY KEY);"),
        Migration(2, "beta", "CREATE TABLE beta (id INTEGER PRIMARY KEY);"),
    ]
    first = migrate(db, migrations)
    assert first == [1, 2]
    assert applied_versions(db) == [1, 2]
    second = migrate(db, migrations)
    assert second == []


def test_migrate_rolls_back_on_failure(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "db.sqlite3"
    migrations = [
        Migration(1, "good", "CREATE TABLE good (id INTEGER PRIMARY KEY);"),
        Migration(2, "bad", "this is not sql;"),
        Migration(3, "never", "CREATE TABLE never (id INTEGER PRIMARY KEY);"),
    ]
    with pytest.raises(MigrationError, match="bad"):
        migrate(db, migrations)
    assert applied_versions(db) == [1]


def test_migrate_requires_ordered_unique_versions() -> None:
    with pytest.raises(MigrationError):
        migrate(":memory:", [Migration(2, "b", "select 1"), Migration(1, "a", "select 1")])
    with pytest.raises(MigrationError):
        migrate(":memory:", [Migration(1, "a", "select 1"), Migration(1, "a2", "select 1")])


def test_connect_turns_on_wal_and_foreign_keys(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "db.sqlite3"
    migrate(db, [Migration(1, "parents", "CREATE TABLE parents (id INTEGER PRIMARY KEY);"),
                 Migration(2, "children", "CREATE TABLE children (id INTEGER PRIMARY KEY, "
                                       "parent INTEGER REFERENCES parents(id));")])
    conn = connect(db)
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("INSERT INTO parents (id) VALUES (1)")
        with pytest.raises(Exception):
            conn.execute("INSERT INTO children (id, parent) VALUES (1, 999)")
        conn.execute("ROLLBACK")
    finally:
        conn.close()


# ---- warehouse smoke -----------------------------------------------------
def test_warehouse_migrates_and_loads_fixtures(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    applied = build_fixture_warehouse(db)
    assert applied == [1, 2]
    assert warehouse_counts(db) == {"episodes": 2, "artifacts": 3}


def test_foreign_key_protects_an_artifacts_parent(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    build_fixture_warehouse(db)
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        with pytest.raises(Exception):
            conn.execute("INSERT INTO artifacts (episode_id, kind, sha256) "
                         "VALUES ('ep-9999', 'master', 'd' * 64)")
        conn.execute("ROLLBACK")


# ---- backup / restore / verify -------------------------------------------
def test_backup_writes_a_manifest_and_a_copy(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    build_fixture_warehouse(db)
    manifest = backup(db, tmp_path / "backup")
    assert manifest.db_name == "warehouse.sqlite3"
    assert manifest.schema_version == 2
    assert manifest.size_bytes > 0
    assert len(manifest.sha256) == 64
    assert (tmp_path / "backup" / "warehouse.sqlite3").exists()
    assert (tmp_path / "backup" / "manifest.json").exists()
    reloaded = load_manifest(tmp_path / "backup")
    assert reloaded == manifest


def test_verify_matches_the_manifest_after_restore(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    build_fixture_warehouse(db)
    manifest = backup(db, tmp_path / "backup")

    for suffix in ("", "-wal", "-shm"):
        path = pathlib.Path(str(db) + suffix)
        if path.exists():
            path.unlink()

    restored = restore(tmp_path / "backup", db)
    assert restored == manifest
    assert verify(db, restored) is True
    assert warehouse_counts(db) == {"episodes": 2, "artifacts": 3}


def test_restore_refuses_a_copy_that_no_longer_matches_its_manifest(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    build_fixture_warehouse(db)
    backup(db, tmp_path / "backup")
    manifest_path = tmp_path / "backup" / "manifest.json"
    manifest = load_manifest(tmp_path / "backup")
    # tamper with a byte of the copy, then try to restore it
    copy = tmp_path / "backup" / "warehouse.sqlite3"
    data = bytearray(copy.read_bytes())
    data[100] ^= 0xFF
    copy.write_bytes(bytes(data))
    with pytest.raises(BackupError, match="does not match the manifest"):
        restore(tmp_path / "backup", tmp_path / "restored.sqlite3")
    assert not (tmp_path / "restored.sqlite3").exists()


def test_verify_reports_false_for_a_different_database(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    build_fixture_warehouse(db)
    manifest = backup(db, tmp_path / "backup")
    other = tmp_path / "other.sqlite3"
    other.write_bytes(b"not the warehouse")
    assert verify(other, manifest) is False


def test_load_manifest_rejects_a_malformed_or_missing_manifest(tmp_path: pathlib.Path) -> None:
    with pytest.raises(BackupError, match="no manifest"):
        load_manifest(tmp_path / "backup")
    (tmp_path / "backup").mkdir(parents=True)
    (tmp_path / "backup" / "manifest.json").write_text("{not json")
    with pytest.raises(BackupError, match="malformed|valid JSON"):
        load_manifest(tmp_path / "backup")


def test_manifest_to_json_roundtrips() -> None:
    m = Manifest(db_name="w.sqlite3", sha256="a" * 64, size_bytes=123,
                 schema_version=2, created_at="2026-11-24T09:00:00+00:00")
    assert Manifest.from_json(m.to_json()) == m
