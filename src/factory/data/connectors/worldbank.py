"""DAT-02 — World Bank API v2 connector.

``api.worldbank.org/v2``: 16,000+ indicators across 217 economies (GDP per
capita PPP, Gini, poverty, inflation, life expectancy, ...).

Pagination is handled transparently; responses are retried with backoff and
served from cassettes in replay mode (`DAT-09`). Results are returned as raw
API payloads — normalization to ``FactRecord`` happens in the facts layer
(`DAT-06`), never here.
"""

from __future__ import annotations

from typing import Any

from .base import BaseConnector


class WorldBankConnector(BaseConnector):
    """Thin client for the World Bank API v2."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__("worldbank", "https://api.worldbank.org/v2", **kwargs)

    def fetch_indicator(
        self,
        indicator: str,
        iso3: str | None = None,
        year: str | int | None = None,
        per_page: int = 500,
    ) -> list[dict[str, Any]]:
        """Return all rows for one indicator, paginated to completion.

        ``iso3`` filters to one country (ISO-3); ``year`` can be a single year
        or a range like ``2020:2026``. Returns the data array (the second
        element of the World Bank envelope).
        """
        params: dict[str, object] = {
            "format": "json",
            "per_page": per_page,
            "page": 1,
        }
        if iso3:
            params["country"] = iso3
        if year is not None:
            params["date"] = str(year)

        rows: list[dict[str, Any]] = []
        page = 1
        while True:
            params["page"] = page
            envelope = self.get(f"/country/{iso3 or 'all'}/indicator/{indicator}", params=params)
            # World Bank returns [metadata, data]
            data: list[dict[str, Any]]
            page_info: dict[str, Any]
            if isinstance(envelope, list) and len(envelope) == 2:
                page_info, data = envelope[0], envelope[1]
            else:
                page_info, data = {}, []
            rows.extend(data)
            total_pages = int(page_info.get("pages", 1)) if page_info else 1
            if page >= total_pages:
                break
            page += 1
        return rows

    def fetch_indicator_summary(
        self, indicator: str, iso3: str, year: str | int
    ) -> dict[str, Any] | None:
        """One observation for a country/indicator/year, or ``None``."""
        rows = self.fetch_indicator(indicator, iso3=iso3, year=year)
        for row in rows:
            if row.get("date") == str(year):
                return row
        return None
