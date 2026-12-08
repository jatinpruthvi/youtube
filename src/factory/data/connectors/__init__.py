"""Data connectors — World Bank, FRED, OECD, IMF, OWID, DBnomics, UN Data.

Every connector extends :class:`BaseConnector` and speaks through the
record/replay cassette harness (``DAT-09``), so every connector test runs
offline with no network (`ARCHITECTURE.md` A8). Connectors are adapters: they
import only ``contracts`` and stdlib, never the orchestrator or the store.
"""

from __future__ import annotations

from .base import BaseConnector, Cassette, CassetteMode

__all__ = ["BaseConnector", "Cassette", "CassetteMode"]
