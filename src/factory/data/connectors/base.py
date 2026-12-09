"""DAT-09 — record/replay HTTP fixture harness plus the connector base.

Every connector test runs offline: the first run against a live API records a
cassette (``FACTORY_CASSETTE_MODE=record``); every run after that replays from
the cassette (``FACTORY_CASSETTE_MODE=replay``, the default). No connector
test ever touches the network (`ARCHITECTURE.md` A8).

Cassettes live under ``tests/fixtures/cassettes/`` and are named by a hash of
``(connector, method, url, params)`` so the same request always maps to the
same file, regardless of parameter order.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from enum import Enum
from pathlib import Path
from typing import Any, cast

import httpx

CASSETTE_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "cassettes"


class CassetteMode(str, Enum):
    RECORD = "record"   # hit the live API, write the cassette
    REPLAY = "replay"   # read the cassette, never touch the network


def _mode() -> CassetteMode:
    return CassetteMode(os.environ.get("FACTORY_CASSETTE_MODE", "replay"))


def _request_key(connector: str, method: str, url: str, params: dict[str, object] | None) -> str:
    """Deterministic cassette key: connector + method + url + params (order-free)."""
    payload = {
        "connector": connector,
        "method": method.upper(),
        "url": url,
        "params": params or {},
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


class Cassette:
    """One recorded HTTP exchange: request key -> response body + status."""

    def __init__(self, connector: str, mode: CassetteMode | None = None) -> None:
        self.connector = connector
        self.mode = mode or _mode()
        CASSETTE_DIR.mkdir(parents=True, exist_ok=True)

    def path_for(self, method: str, url: str, params: dict[str, object] | None) -> Path:
        return CASSETTE_DIR / f"{self.connector}_{_request_key(self.connector, method, url, params)}.json"

    def read(self, method: str, url: str, params: dict[str, object] | None) -> dict[str, Any] | None:
        path = self.path_for(method, url, params)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def write(self, method: str, url: str, params: dict[str, object] | None, response: dict[str, Any]) -> None:
        path = self.path_for(method, url, params)
        path.write_text(json.dumps(response, indent=2, sort_keys=True), encoding="utf-8")


class ConnectorError(RuntimeError):
    """A connector call failed after all retries."""


class BaseConnector:
    """Minimal HTTP client with retries, backoff, and cassette record/replay.

    Subclasses implement domain methods on top of :meth:`get`; they never call
    ``httpx`` directly, which keeps the replay seam in one place.
    """

    def __init__(
        self,
        connector: str,
        base_url: str,
        *,
        timeout: float = 10.0,
        max_retries: int = 3,
        backoff_base: float = 0.5,
        mode: CassetteMode | None = None,
    ) -> None:
        self.connector = connector
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.mode = mode or _mode()
        self._cassette = Cassette(connector, self.mode)
        self._client = httpx.Client(timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "BaseConnector":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ---- the single network seam --------------------------------------
    def get(
        self,
        path: str,
        params: dict[str, object] | None = None,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """GET ``base_url + path`` with retries and cassette record/replay.

        In REPLAY mode a missing cassette is a hard failure — a connector test
        that needs a cassette it does not have is a broken test, not a live call.
        """
        url = f"{self.base_url}{path}"

        cached = self._cassette.read("GET", url, params)
        if cached is not None:
            return cached

        if self.mode == CassetteMode.REPLAY:
            raise ConnectorError(
                f"no cassette for {self.connector} GET {url}?{params} "
                f"(expected {self._cassette.path_for('GET', url, params)}); "
                "run once with FACTORY_CASSETTE_MODE=record"
            )

        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                # httpx takes scalar params; `object` is what the cassette layer stores.
                resp = self._client.get(
                    url, params=cast(dict[str, Any], params or {}), headers=headers
                )
                resp.raise_for_status()
                body = resp.json()
                self._cassette.write("GET", url, params, body)
                return body
            except Exception as exc:
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(self.backoff_base * (2 ** (attempt - 1)))
        raise ConnectorError(f"{self.connector} GET {url} failed after {self.max_retries} retries: {last_error}")
