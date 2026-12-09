"""INF-04 — archive sync, SigV4 signing, and the scratch prune policy."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from factory.app.archive import (
    ArchiveError,
    ArchiveSync,
    LocalArchive,
    R2Archive,
    ScratchError,
    ScratchPruner,
    manifest_json,
    sigv4_headers,
)
from factory.app.store import ArtifactStore


def filled_store(tmp_path: Path) -> ArtifactStore:
    store = ArtifactStore(tmp_path / "artifacts")
    store.put(b"report", "reports")
    store.put(b"snapshot", "snapshots")
    store.put(b"wav", "audio")
    return store


def test_local_archive_round_trip(tmp_path: Path) -> None:
    archive = LocalArchive(tmp_path / "archive")
    archive.put("factory/artifacts/reports/x", b"hello")
    assert archive.exists("factory/artifacts/reports/x")
    assert archive.get("factory/artifacts/reports/x") == b"hello"
    assert archive.list("factory/artifacts") == ["factory/artifacts/reports/x"]


def test_a_parent_path_in_a_key_is_refused(tmp_path: Path) -> None:
    archive = LocalArchive(tmp_path / "archive")
    with pytest.raises(ArchiveError, match="invalid archive key"):
        archive.put("../escape", b"x")


def test_sync_uploads_store_and_snapshots(tmp_path: Path) -> None:
    store = filled_store(tmp_path)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text('{"episode_id": "episode-001"}', encoding="utf-8")
    archive = LocalArchive(tmp_path / "archive")
    manifest = ArchiveSync(store, archive).sync(snapshots={"episode-001.json": snapshot})

    assert manifest.uploaded == 4
    assert manifest.skipped == 0
    assert manifest.backend == "local"
    keys = {f.key for f in manifest.files}
    assert "factory/snapshots/episode-001.json" in keys
    assert len(keys) == 4
    assert archive.exists("factory/snapshots/episode-001.json")
    assert archive.get("factory/snapshots/episode-001.json") == snapshot.read_bytes()


def test_a_second_sync_uploads_nothing(tmp_path: Path) -> None:
    store = filled_store(tmp_path)
    archive = LocalArchive(tmp_path / "archive")
    sync = ArchiveSync(store, archive)
    sync.sync()
    second = sync.sync()
    assert second.uploaded == 0
    assert second.skipped == 3
    assert len(second.files) == 3


def test_the_manifest_records_the_hash_of_every_file(tmp_path: Path) -> None:
    store = filled_store(tmp_path)
    manifest = ArchiveSync(store, LocalArchive(tmp_path / "archive")).sync()
    payload = json.loads(manifest_json(manifest))
    assert payload["total_bytes"] == sum(f.size_bytes for f in manifest.files)
    assert all(len(item["sha256"]) == 64 for item in payload["files"])
    assert all(1 <= item["size_bytes"] for item in payload["files"])


def test_verify_compares_the_archive_with_the_store(tmp_path: Path) -> None:
    store = filled_store(tmp_path)
    archive = LocalArchive(tmp_path / "archive")
    sync = ArchiveSync(store, archive)
    sync.sync()
    assert set(sync.verify().values()) == {True}


def test_verify_reports_a_changed_archive_as_false(tmp_path: Path) -> None:
    store = filled_store(tmp_path)
    archive = LocalArchive(tmp_path / "archive")
    sync = ArchiveSync(store, archive)
    sync.sync()
    key = sync.verify().popitem()[0]
    archive.put(key, b"tampered")
    assert sync.verify()[key] is False


def test_a_missing_snapshot_is_an_error_not_a_silent_skip(tmp_path: Path) -> None:
    store = filled_store(tmp_path)
    with pytest.raises(ArchiveError, match="does not exist"):
        ArchiveSync(store, LocalArchive(tmp_path / "archive")).sync(
            snapshots={"gone.json": tmp_path / "gone.json"}
        )


def test_sigv4_is_deterministic_for_the_same_request() -> None:
    when = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
    url = "https://example.r2.cloudflarestorage.com/bucket/factory/artifacts/x"
    first = sigv4_headers("PUT", url, b"hello", "key", "secret", now=when)
    second = sigv4_headers("PUT", url, b"hello", "key", "secret", now=when)
    assert first == second


def test_sigv4_changes_with_the_body() -> None:
    when = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
    url = "https://example.r2.cloudflarestorage.com/bucket/key"
    first = sigv4_headers("PUT", url, b"one", "key", "secret", now=when)
    second = sigv4_headers("PUT", url, b"two", "key", "secret", now=when)
    assert first["authorization"] != second["authorization"]


def test_sigv4_header_names_every_signed_header() -> None:
    headers = sigv4_headers("PUT", "https://host/bucket/key", b"", "AKID", "secret")
    authorization = headers["authorization"]
    assert authorization.startswith("AWS4-HMAC-SHA256 Credential=AKID/")
    assert "SignedHeaders=host;x-amz-content-sha256;x-amz-date" in authorization
    assert "/auto/s3/aws4_request" in authorization
    assert headers["x-amz-content-sha256"] == ("e3b0c44298fc1c149afbf4c8996fb924" "27ae41e4649b934ca495991b7852b855")


def test_r2_put_get_and_list_with_a_fake_transport() -> None:
    calls: list[tuple[str, str, dict[str, str], bytes]] = []

    def http(method: str, url: str, headers: dict[str, str], data: bytes) -> tuple[int, bytes]:
        calls.append((method, url, headers, data))
        if method == "HEAD":
            return 404, b""
        if method == "GET" and "list-type=2" in url:
            body = b"<ListBucketResult><Contents><Key>factory/a.wav</Key></Contents></ListBucketResult>"
            return 200, body
        if method == "GET":
            return 200, b"payload"
        return 200, b""

    archive = R2Archive("https://example.r2.cloudflarestorage.com", "bucket", "AKID", "secret", http=http)
    archive.put("factory/a.wav", b"payload")
    assert archive.get("factory/a.wav") == b"payload"
    assert archive.exists("factory/missing.wav") is False
    assert archive.list("factory/") == ["factory/a.wav"]
    assert calls[0][0] == "PUT"
    assert all("authorization" in call[2] for call in calls)


def test_r2_refuses_a_non_https_endpoint() -> None:
    with pytest.raises(ArchiveError, match="https"):
        R2Archive("http://example.com", "bucket", "key", "secret")


def test_r2_reports_a_failed_upload() -> None:
    def http(method: str, url: str, headers: dict[str, str], data: bytes) -> tuple[int, bytes]:
        return 403, b"denied"

    archive = R2Archive("https://example.r2.cloudflarestorage.com", "bucket", "k", "s", http=http)
    with pytest.raises(ArchiveError, match="403"):
        archive.put("factory/a.wav", b"x")


def age(path: Path, days: int) -> None:
    stamp = time.time() - days * 86_400
    os.utime(path, (stamp, stamp))


def test_prune_removes_only_old_scratch(tmp_path: Path) -> None:
    root = tmp_path / "scratch"
    (root / "scene-cache").mkdir(parents=True)
    old = root / "scene-cache" / "old.bin"
    new = root / "scene-cache" / "new.bin"
    old.write_bytes(b"x" * 10)
    new.write_bytes(b"y" * 5)
    age(old, 8)
    age(new, 1)

    report = ScratchPruner(root, retention_days=7).prune()
    assert report.removed == ("scene-cache/old.bin",)
    assert report.bytes_freed == 10
    assert report.kept == 1
    assert not old.exists() and new.exists()


def test_a_dry_run_removes_nothing(tmp_path: Path) -> None:
    root = tmp_path / "scratch"
    root.mkdir()
    old = root / "old.bin"
    old.write_bytes(b"x")
    age(old, 30)
    report = ScratchPruner(root, retention_days=7).prune(dry_run=True)
    assert report.removed == ("old.bin",)
    assert report.dry_run is True
    assert old.exists()


def test_prune_tidies_the_directories_it_empties(tmp_path: Path) -> None:
    root = tmp_path / "scratch"
    folder = root / "scene-cache" / "s01"
    folder.mkdir(parents=True)
    old = folder / "frame.bin"
    old.write_bytes(b"x")
    age(old, 30)
    ScratchPruner(root, retention_days=7).prune()
    assert root.exists()
    assert not folder.exists()


def test_prune_refuses_a_protected_root(tmp_path: Path) -> None:
    with pytest.raises(ScratchError, match="protected component"):
        ScratchPruner(tmp_path / "artifacts", retention_days=7)


def test_prune_refuses_the_repository_root() -> None:
    with pytest.raises(ScratchError, match="repository"):
        ScratchPruner(Path(__file__).resolve().parents[1], retention_days=7, repo_root=Path(__file__).resolve().parents[1])


def test_a_negative_window_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ScratchError, match="negative"):
        ScratchPruner(tmp_path / "scratch", retention_days=-1)


def test_plan_uses_the_injected_clock(tmp_path: Path) -> None:
    root = tmp_path / "scratch"
    root.mkdir()
    item = root / "a.bin"
    item.write_bytes(b"x")
    age(item, 3)
    now = datetime.now(timezone.utc) + timedelta(days=5)
    assert ScratchPruner(root, retention_days=7).plan(now=now) == [item]
    assert ScratchPruner(root, retention_days=7).plan() == []
