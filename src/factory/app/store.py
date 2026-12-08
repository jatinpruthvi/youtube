"""INF-07 — the content-addressed artifact store.

Every artifact the factory produces — a render, a master, a QC report, a
frozen snapshot — is written to a path derived from its own content hash:
``<root>/<kind>/<first two hex chars>/<sha256>``. Three consequences, all
load-bearing:

* **a rebuilt input or config version creates a new artifact, never an
  overwrite.** Different content hashes to a different address, so the old
  artifact is still there and still addressable. "Which render did episode 12
  use?" becomes a question with a permanent answer;
* **the same content is the same artifact.** Putting identical bytes twice is
  idempotent — the second put finds the file, checks its hash, and returns
  the same reference without rewriting anything;
* **deletion is refused by the writer.** There is no ``delete`` on this class
  and there will not be one: an artifact that a published episode points at
  must not be removable by the code that wrote it. Pruning is a separate,
  deliberate policy (INF-04), not a method on the store.

Reads verify the hash. An artifact whose bytes no longer match its address is
corruption, and the store says so instead of handing the bytes back.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

SHARD_CHARS = 2  # one directory per 256 possible first bytes


class StoreError(RuntimeError):
    """An artifact could not be written, read, or verified."""


@dataclass(frozen=True)
class ArtifactRef:
    """Where an artifact lives. The hash *is* the identity."""

    kind: str
    sha256: str
    size_bytes: int
    rel_path: str  # relative to the store root

    def to_json(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
            "rel_path": self.rel_path,
        }


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ArtifactStore:
    """Hash-addressed, write-once, no delete."""

    def __init__(self, root: Path | str) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        return self._root

    # ---- addressing ----------------------------------------------------
    @staticmethod
    def _check_kind(kind: str) -> None:
        if not kind or kind in (".", "..") or "/" in kind or "\\" in kind or "\x00" in kind:
            raise StoreError(f"invalid artifact kind {kind!r}: a kind is one path component")

    def _path_for(self, kind: str, sha256: str) -> Path:
        return self._root / kind / sha256[:SHARD_CHARS] / sha256

    def ref_for(self, kind: str, data: bytes) -> ArtifactRef:
        self._check_kind(kind)
        digest = sha256_bytes(data)
        return ArtifactRef(kind=kind, sha256=digest, size_bytes=len(data),
                           rel_path=str(Path(kind) / digest[:SHARD_CHARS] / digest))

    # ---- writing -------------------------------------------------------
    def put(self, data: bytes, kind: str) -> ArtifactRef:
        """Write ``data`` at its hash address, or return the existing artifact.

        Never overwrites: if a file already sits at the address, its hash is
        checked and the existing reference returned. A file whose bytes do not
        match its address is corruption and is reported, not silently fixed.
        """
        ref = self.ref_for(kind, data)
        target = self._path_for(kind, ref.sha256)
        if target.exists():
            if sha256_file(target) != ref.sha256:
                raise StoreError(
                    f"{target} exists but its bytes do not hash to its address: "
                    "the store is corrupted, refusing to overwrite it"
                )
            return ref
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".put-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, target)  # atomic: a crash never leaves a half artifact
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return ref

    # ---- reading -------------------------------------------------------
    def exists(self, ref: ArtifactRef) -> bool:
        return self._path_for(ref.kind, ref.sha256).exists()

    def verify(self, ref: ArtifactRef) -> bool:
        """Re-hash the file and compare with its address."""
        target = self._path_for(ref.kind, ref.sha256)
        return target.exists() and sha256_file(target) == ref.sha256

    def get(self, ref: ArtifactRef) -> bytes:
        """Read the artifact, verifying its hash on the way out."""
        target = self._path_for(ref.kind, ref.sha256)
        if not target.exists():
            raise StoreError(f"artifact {ref.kind}/{ref.sha256} is not in the store")
        data = target.read_bytes()
        if sha256_bytes(data) != ref.sha256:
            raise StoreError(
                f"artifact {ref.kind}/{ref.sha256} no longer hashes to its address: "
                "refusing to hand back corrupted bytes"
            )
        return data

    # Deliberately absent: delete, remove, unlink, prune. An artifact a
    # published episode points at must not be removable by its writer.
