"""DAT-03 — FRED API connector.

``api.stlouisfed.org``: high-frequency US & global macro series (housing
prices, interest rates, wages, CPI, M2 money supply, ...).

Requires an API key (``FRED_API_KEY`` env var). Series observations are cached
by series ID and date range (`DAT-09` cassettes).
"""

from __future__ import annotations

import os
from typing import Any

from .base import BaseConnector, ConnectorError


class FREDConnector(BaseConnector):
    """Thin client for the FRED API."""

    def __init__(self, api_key: str | None = None, **kwargs: Any) -> None:
        self.api_key = api_key or os.environ.get("FRED_API_KEY", "")
        if not self.api_key:
            raise ConnectorError("FRED_API_KEY is required (set the env var or pass api_key)")
        super().__init__("fred", "https://api.stlouisfed.org/fred", **kwargs)

    def fetch_series(
        self,
        series_id: str,
        start: str | None = None,
        end: str | None = None,
        frequency: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return observations for one series, paginated to completion.

        Returns the ``observations`` array from the FRED response.
        """
        params: dict[str, object] = {
            "api_key": self.api_key,
            "file_type": "json",
            "series_id": series_id,
        }
        if start:
            params["observation_start"] = start
        if end:
            params["observation_end"] = end
        if frequency:
            params["frequency"] = frequency

        envelope = self.get("/series/observations", params=params)
        obs = envelope.get("observations", []) if isinstance(envelope, dict) else []
        return [
            {
                "series_id": series_id,
                "date": o.get("date"),
                "value": o.get("value"),
                "realtime_start": o.get("realtime_start"),
                "realtime_end": o.get("realtime_end"),
            }
            for o in obs
        ]

    def series_info(self, series_id: str) -> dict[str, Any] | None:
        """Metadata for one series, or ``None`` if it does not exist."""
        params: dict[str, object] = {
            "api_key": self.api_key,
            "file_type": "json",
            "series_id": series_id,
        }
        envelope = self.get("/series", params=params)
        series = envelope.get("seriess", []) if isinstance(envelope, dict) else []
        return series[0] if series else None
