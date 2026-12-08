"""DAT-04 — OECD SDMX API connector.

``sdmx.oecd.org``: gold-standard Tier-1 data — average annual wages, tax wedge,
housing affordability, hours worked, household debt.

SDMX responses are XML by default; we request JSON (``format=json`` or the
JSON endpoint) and return the raw parsed structure. Dimension handling is kept
thin here — the normalizer (`DAT-06`) turns it into `FactRecord`s.
"""

from __future__ import annotations

from typing import Any

from .base import BaseConnector


class OECDConnector(BaseConnector):
    """Thin client for the OECD SDMX API (JSON form)."""

    def __init__(self, **kwargs: object) -> None:
        super().__init__("oecd", "https://sdmx.oecd.org/public/rest/data", **kwargs)

    def fetch_dataset(
        self,
        dataset: str,
        dimensions: str | None = None,
        start_period: str | None = None,
        end_period: str | None = None,
    ) -> dict[str, Any]:
        """Return one dataset slice as parsed JSON.

        ``dimensions`` is an SDMX dimension key like ``.AUS+AUT...``. Period
        filters narrow the time range. Returns the raw SDMX-JSON structure.
        """
        params: dict[str, object] = {"format": "json", "detail": "full"}
        if start_period:
            params["startPeriod"] = start_period
        if end_period:
            params["endPeriod"] = end_period

        path = f"/{dataset}/{dimensions}" if dimensions else f"/{dataset}"
        return self.get(path, params=params)

    def dataflow(self, dataset_id: str | None = None) -> dict[str, Any]:
        """List available datasets, or one dataset's structure."""
        path = f"/dataflow/{dataset_id}" if dataset_id else "/dataflow"
        return self.get(path, params={"format": "json"})
