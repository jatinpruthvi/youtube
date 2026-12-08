"""DAT-05 — secondary connectors: DBnomics, UN Data, IMF DataMapper, OWID.

Each is a thin wrapper over its public API, all sharing the `BaseConnector`
retry/backoff/cassette machinery. Raw payloads are returned; normalization to
`FactRecord` happens in the facts layer (`DAT-06`).
"""

from __future__ import annotations

from typing import Any

from .base import BaseConnector


class DBnomicsConnector(BaseConnector):
    """db.nomics.world — single aggregation point for OECD/Eurostat/IMF/BIS series."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__("dbnomics", "https://api.db.nomics.world/v2", **kwargs)

    def fetch_series(
        self, provider_code: str, dataset_code: str, series_code: str
    ) -> dict[str, Any]:
        """Return one series' observations as parsed JSON."""
        return self.get(
            f"/series/{provider_code}/{dataset_code}/{series_code}",
            params={"format": "json"},
        )


class UNDataConnector(BaseConnector):
    """data.un.org — population, migration, education and labour series."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__("undata", "https://data.un.org/Handlers/DownloadHandler.ashx", **kwargs)

    def query(
        self,
        datafilter: str,
        format_type: str = "json",
        lang: str = "en",
    ) -> dict[str, Any]:
        """Run a UN Data query and return parsed results."""
        return self.get(
            "",
            params={"DataFilter": datafilter, "format": format_type, "lang": lang},
        )


class IMFConnector(BaseConnector):
    """imf.org/external/datamapper — debt-to-GDP, real GDP forecasts, inflation projections."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__("imf", "https://www.imf.org/external/datamapper/api/v1", **kwargs)

    def fetch_indicator(self, indicator: str, iso3s: str | None = None) -> dict[str, Any]:
        """Return one indicator for all countries, or for the listed ISO-3s."""
        params: dict[str, object] = {}
        if iso3s:
            params["iso3s"] = iso3s
        return self.get(f"/{indicator}", params=params)


class OWIDConnector(BaseConnector):
    """Our World in Data Grapher — clean long-run historical datasets (1800–present)."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__("owid", "https://ourworldindata.org/grapher", **kwargs)

    def fetch_dataset(self, dataset: str, iso3s: str | None = None) -> dict[str, Any]:
        """Return a Grapher dataset as CSV-parsed JSON via the OWID endpoint."""
        params: dict[str, object] = {"format": "csv"}
        if iso3s:
            params["iso3s"] = iso3s
        return self.get(f"/{dataset}", params=params)
