"""INF-04 — archive sync and scratch pruning.

Two policies, both testable without a bucket.

**Sync** copies every artifact in the content-addressed store — plus the frozen
snapshot files an episode needs to be rebuilt — to an archive backend, and
writes a manifest of what went where. Running it twice uploads nothing the
second time, because the archive is addressed by path and asked before it is
written.

**Prune** deletes only files under the scratch root that are older than the
retention window, then removes the directories it emptied. It refuses a root
that holds artifacts, masters or a publish directory: the pruning policy exists
to delete what can be rebuilt, not what cannot.

The local backend is what runs here. :class:`R2Archive` speaks the S3 API with
SigV4 signed by ``hmac`` and ``urllib`` from the standard library, so no new
dependency is added; it has not been exercised against a live bucket, and
``docs/TRACKER.md`` keeps INF-04 open until it is.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Protocol, Sequence
from urllib.parse import parse_qsl, quote, urlsplit
from xml.etree import ElementTree

from .store import ArtifactStore, sha256_file

PROTECTED_COMPONENTS = frozenset({"artifacts", "masters", "published", "archive", "secrets", ".git"})


class ArchiveError(RuntimeError):
    """A sync, a download, or a signature failed."""


class ScratchError(RuntimeError):
    """The prune was asked to work on a root it must not touch."""


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- backends
class ArchiveBackend(Protocol):
    name: str

    def put(self, key: str, data: bytes) -> None: ...

    def get(self, key: str) -> bytes: ...

    def exists(self, key: str) -> bool: ...

    def list(self, prefix: str = "") -> list[str]: ...


def _safe_key(key: str) -> str:
    if not key or key.startswith("/") or "\\" in key:
        raise ArchiveError(f"invalid archive key {key!r}")
    if any(part in ("..", "") for part in key.split("/")):
        raise ArchiveError(f"invalid archive key {key!r}: no empty or parent components")
    return key


class LocalArchive:
    """A directory that stands in for the bucket. Used by the tests and a dev box."""

    name = "local"

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    def _path(self, key: str) -> Path:
        return self._root / _safe_key(key)

    def put(self, key: str, data: bytes) -> None:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def get(self, key: str) -> bytes:
        target = self._path(key)
        if not target.is_file():
            raise ArchiveError(f"{key} is not in the archive")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def list(self, prefix: str = "") -> list[str]:
        return sorted(
            path.relative_to(self._root).as_posix()
            for path in self._root.rglob("*")
            if path.is_file() and path.relative_to(self._root).as_posix().startswith(prefix)
        )


# ------------------------------------------------------------ R2 / S3 API
HttpCall = Callable[[str, str, dict[str, str], bytes], "tuple[int, bytes]"]


def _urllib_http(method: str, url: str, headers: dict[str, str], data: bytes) -> tuple[int, bytes]:
    request = urllib.request.Request(
        url,
        data=None if method in ("GET", "HEAD", "DELETE") else data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - fixed https endpoint
            return int(response.status), response.read()
    except urllib.error.HTTPError as exc:
        return int(exc.code), exc.read()


def _sign(key: bytes, message: str) -> bytes:
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).digest()


def sigv4_headers(
    method: str,
    url: str,
    body: bytes,
    access_key: str,
    secret_key: str,
    region: str = "auto",
    service: str = "s3",
    now: datetime | None = None,
) -> dict[str, str]:
    """Return the headers an S3-compatible store expects. Deterministic.

    Same inputs and the same clock give the same signature; that is what the
    test asserts, because a signature that changes between identical requests
    would make every retry fail on a real bucket.
    """
    parsed = urlsplit(url)
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    day = stamp[:8]
    payload_hash = _sha256(body)
    headers = {
        "host": parsed.netloc,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": stamp,
    }
    signed_headers = ";".join(sorted(headers))
    canonical_headers = "".join(f"{name}:{headers[name]}\n" for name in sorted(headers))
    canonical_query = "&".join(
        f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}"
        for k, v in sorted(parse_qsl(parsed.query, keep_blank_values=True))
    )
    canonical_request = "\n".join(
        [method.upper(), parsed.path or "/", canonical_query, canonical_headers, signed_headers, payload_hash]
    )
    scope = f"{day}/{region}/{service}/aws4_request"
    string_to_sign = "\n".join(
        ["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()]
    )
    key = _sign(_sign(_sign(_sign(("AWS4" + secret_key).encode("utf-8"), day), region), service), "aws4_request")
    signature = hmac.new(key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()
    headers["authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, "
        f"SignedHeaders={signed_headers}, Signature={signature}"
    )
    return headers


class R2Archive:
    """Cloudflare R2 through its S3-compatible endpoint. Not tested live."""

    name = "r2"

    def __init__(
        self,
        endpoint: str,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str = "auto",
        http: HttpCall | None = None,
    ) -> None:
        if not endpoint.startswith("https://"):
            raise ArchiveError("the R2 endpoint must be an https URL")
        self._endpoint = endpoint.rstrip("/")
        self._bucket = bucket
        self._access_key = access_key
        self._secret_key = secret_key
        self._region = region
        self._http = http or _urllib_http

    def _bucket_url(self, key: str = "") -> str:
        base = f"{self._endpoint}/{self._bucket}"
        return f"{base}/{quote(_safe_key(key), safe='/')}" if key else base

    def _call(self, method: str, url: str, data: bytes = b"") -> tuple[int, bytes]:
        headers = sigv4_headers(
            method, url, data, self._access_key, self._secret_key, region=self._region
        )
        return self._http(method, url, headers, data)

    def put(self, key: str, data: bytes) -> None:
        status, body = self._call("PUT", self._bucket_url(key), data)
        if status >= 300:
            raise ArchiveError(f"PUT {key} failed with {status}: {body[:200]!r}")

    def get(self, key: str) -> bytes:
        status, body = self._call("GET", self._bucket_url(key))
        if status >= 300:
            raise ArchiveError(f"GET {key} failed with {status}: {body[:200]!r}")
        return body

    def exists(self, key: str) -> bool:
        status, _ = self._call("HEAD", self._bucket_url(key))
        if status >= 500:
            raise ArchiveError(f"HEAD {key} failed with {status}")
        return status < 300

    def list(self, prefix: str = "") -> list[str]:
        url = f"{self._bucket_url()}?list-type=2&prefix={quote(prefix, safe='')}"
        status, body = self._call("GET", url)
        if status >= 300:
            raise ArchiveError(f"LIST {prefix} failed with {status}: {body[:200]!r}")
        try:
            root = ElementTree.fromstring(body)
        except ElementTree.ParseError as exc:
            raise ArchiveError(f"LIST {prefix} returned malformed XML: {exc}") from exc
        return sorted(
            element.text or ""
            for element in root.iter()
            if element.tag.endswith("Key") and element.text
        )


# --------------------------------------------------------------- the sync
@dataclass(frozen=True)
class SyncedFile:
    key: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True)
class SyncManifest:
    created_at: str
    backend: str
    prefix: str
    files: tuple[SyncedFile, ...]
    uploaded: int
    skipped: int

    def to_json(self) -> dict[str, object]:
        return {
            "created_at": self.created_at,
            "backend": self.backend,
            "prefix": self.prefix,
            "uploaded": self.uploaded,
            "skipped": self.skipped,
            "total_bytes": sum(f.size_bytes for f in self.files),
            "files": [
                {"key": f.key, "sha256": f.sha256, "size_bytes": f.size_bytes} for f in self.files
            ],
        }


@dataclass
class ArchiveSync:
    """Copy the artifact store, and the snapshots named by the caller, to a backend.

    Artifacts are read whole before upload. That is fine for the files this
    store holds today (reports, snapshots, audio) and it is the reason a large
    master upload needs the multipart path on the live bucket, which is not
    written yet.
    """

    store: ArtifactStore
    backend: ArchiveBackend
    prefix: str = "factory"
    uploaded: int = field(default=0, init=False)

    def sync(
        self, snapshots: Mapping[str, Path | str] | None = None, now: datetime | None = None
    ) -> SyncManifest:
        jobs: list[tuple[str, Path]] = []
        for path in sorted(self.store.root.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            relative = path.relative_to(self.store.root).as_posix()
            jobs.append((f"{self.prefix}/artifacts/{relative}", path))
        for name, source in sorted((snapshots or {}).items()):
            jobs.append((f"{self.prefix}/snapshots/{_safe_key(name)}", Path(source)))

        files: list[SyncedFile] = []
        uploaded = skipped = 0
        for key, path in jobs:
            if not path.is_file():
                raise ArchiveError(f"cannot sync {path}: it does not exist")
            data = path.read_bytes()
            digest = _sha256(data)
            if self.backend.exists(key):
                skipped += 1
            else:
                self.backend.put(key, data)
                uploaded += 1
            files.append(SyncedFile(key=key, sha256=digest, size_bytes=len(data)))

        self.uploaded = uploaded
        return SyncManifest(
            created_at=(now or datetime.now(timezone.utc)).isoformat(),
            backend=self.backend.name,
            prefix=self.prefix,
            files=tuple(files),
            uploaded=uploaded,
            skipped=skipped,
        )

    def verify(self, keys: Sequence[str] | None = None) -> dict[str, bool]:
        """Re-hash what the archive holds against the store. False, never a guess."""
        results: dict[str, bool] = {}
        for path in sorted(self.store.root.rglob("*")):
            if not path.is_file() or path.name.startswith("."):
                continue
            relative = path.relative_to(self.store.root).as_posix()
            key = f"{self.prefix}/artifacts/{relative}"
            if keys is not None and key not in keys:
                continue
            try:
                data = self.backend.get(key)
            except ArchiveError:
                results[key] = False
                continue
            results[key] = _sha256(data) == sha256_file(path)
        return results


# -------------------------------------------------------------- pruning
@dataclass(frozen=True)
class PruneReport:
    root: str
    retention_days: int
    removed: tuple[str, ...]
    kept: int
    bytes_freed: int
    dry_run: bool

    def to_json(self) -> dict[str, object]:
        return {
            "root": self.root,
            "retention_days": self.retention_days,
            "removed": list(self.removed),
            "kept": self.kept,
            "bytes_freed": self.bytes_freed,
            "dry_run": self.dry_run,
        }


class ScratchPruner:
    """Delete rebuildable scratch older than the window; never anything else."""

    def __init__(self, root: Path | str, retention_days: int = 7, repo_root: Path | str | None = None) -> None:
        if retention_days < 0:
            raise ScratchError("the retention window cannot be negative")
        path = Path(root)
        resolved = path.resolve()
        for part in resolved.parts:
            if part in PROTECTED_COMPONENTS:
                raise ScratchError(
                    f"{resolved} has a protected component {part!r}: pruning is for scratch only"
                )
        repo = Path(repo_root).resolve() if repo_root else Path(__file__).resolve().parents[3]
        if resolved == repo or resolved in repo.parents:
            raise ScratchError(f"{resolved} is the repository or above it: refusing to prune")
        self._root = path
        self._retention_days = retention_days
        self._repo = repo

    @property
    def root(self) -> Path:
        return self._root

    @property
    def retention_days(self) -> int:
        return self._retention_days

    def plan(self, now: datetime | None = None) -> list[Path]:
        if not self._root.exists():
            return []
        cutoff = (now or datetime.now(timezone.utc)).timestamp() - self._retention_days * 86_400
        stale: list[Path] = []
        for path in sorted(self._root.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_mtime < cutoff:
                stale.append(path)
        return stale

    def prune(self, dry_run: bool = False, now: datetime | None = None) -> PruneReport:
        stale = self.plan(now=now)
        removed: list[str] = []
        freed = 0
        for path in stale:
            freed += path.stat().st_size
            removed.append(path.relative_to(self._root).as_posix())
            if not dry_run:
                path.unlink()
        if not dry_run:
            self._remove_empty_dirs()
        kept = sum(1 for p in self._root.rglob("*") if p.is_file()) if self._root.exists() else 0
        return PruneReport(
            root=str(self._root),
            retention_days=self._retention_days,
            removed=tuple(removed),
            kept=kept,
            bytes_freed=freed,
            dry_run=dry_run,
        )

    def _remove_empty_dirs(self) -> None:
        for path in sorted(self._root.rglob("*"), key=lambda p: len(p.parts), reverse=True):
            if path.is_dir() and not path.is_symlink():
                try:
                    next(path.iterdir())
                except StopIteration:
                    path.rmdir()
                except OSError:
                    continue


def manifest_json(manifest: SyncManifest) -> str:
    return json.dumps(manifest.to_json(), indent=2, sort_keys=True) + "\n"
