"""Versioned prompt registry (SCR-02).

Prompts are versioned files so a retired model or prompt change is a config
edit, not a release (DECISIONS.md D-07). The registry tracks cache hits/misses
to verify the >70% cache-hit-rate target.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class PromptEntry:
    version: str
    template: str
    variables: list[str]
    cacheable_prefix: str  # the leading portion eligible for prompt caching


class PromptRegistry:
    """Versioned prompt store with cache hit/miss accounting."""

    def __init__(self, prompts_dir: Path | str) -> None:
        self._dir = Path(prompts_dir)
        self._prompts: dict[str, PromptEntry] = {}
        self._cache_hits = 0
        self._cache_misses = 0
        self._load()

    def _load(self) -> None:
        if not self._dir.exists():
            return
        for path in sorted(self._dir.glob("*.json")):
            payload = json.loads(path.read_text(encoding="utf-8"))
            self._prompts[payload["name"]] = PromptEntry(
                version=payload["version"],
                template=payload.get("template") or payload.get("cacheable_prefix", ""),
                variables=payload.get("variables", []),
                cacheable_prefix=payload.get("cacheable_prefix", ""),
            )

    def get(self, name: str, version: str | None = None) -> PromptEntry:
        entry = self._prompts.get(name)
        if entry is None:
            raise KeyError(f"prompt {name!r} not found in registry")
        if version is not None and entry.version != version:
            raise KeyError(
                f"prompt {name!r} version {entry.version} does not match requested {version}"
            )
        return entry

    def versions(self, name: str) -> list[str]:
        entry = self._prompts.get(name)
        return [entry.version] if entry else []

    # ---- cache accounting ------------------------------------------------
    def record_cache_hit(self) -> None:
        self._cache_hits += 1

    def record_cache_miss(self) -> None:
        self._cache_misses += 1

    def cache_hit_rate(self) -> float:
        total = self._cache_hits + self._cache_misses
        if total == 0:
            return 0.0
        return self._cache_hits / total

    def stats(self) -> dict[str, object]:
        return {
            "cache_hits": self._cache_hits,
            "cache_misses": self._cache_misses,
            "cache_hit_rate": round(self.cache_hit_rate(), 4),
        }
