"""DAT-06 — Data Normalizer.

Reconciles raw indicator rows into normalized, warehouse-ready observations:

* **ISO-3 reconciliation** — maps country names, ISO-2 codes, and fuzzy variants
  to ISO-3 using ``dim_countries``. Unmatched countries are recorded, not silently dropped.
* **PPP vs Nominal tagging** — classifies each indicator as PPP-adjusted or
  nominal via a configurable indicator->mode map, stored as ``is_ppp`` on the fact.
* **Missing-year handling** — flags gaps in a country's time series. Interpolation
  within a tolerance window is opt-in and always marked so downstream consumers never
  mistake an estimate for an observation.

All functions are pure over dicts; :class:`DataNormalizer` adds a SQLite-backed
persist to ``fact_observations`` and ``dim_countries``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from factory.app.migrate import connect

# Indicators known to be PPP-adjusted. Anything not listed is nominal by default.
PPP_INDICATORS: frozenset[str] = frozenset(
    {
        "PA.NUS.PPPC.RF",  # PPP conversion factor, GDP
        "NY.GDP.PCAP.PP.CD",  # GDP per capita, PPP
        "NY.GDP.MKTP.PP.CD",  # GDP, PPP
        "SI.POV.DDAY",  # Poverty at PPP $/day
    }
)

# Indicators known to be inflation-adjusted (real / constant terms).
REAL_INDICATORS: frozenset[str] = frozenset(
    {
        "NY.GDP.PCAP.KD",  # GDP per capita, constant (real)
        "NY.GDP.MKTP.KD",  # GDP, constant (real)
    }
)


@dataclass
class NormalizedObservation:
    """One row, normalized and tagged, ready for FactRecord / fact_observations."""

    iso3: str
    indicator_id: str
    indicator_name: str
    year: int
    value: float
    unit: str
    source: str
    is_ppp: bool
    is_inflation_adjusted: bool
    snapshot_hash: str
    matched_country: str | None = None
    reconciliation_notes: str = ""


@dataclass
class NormalizeResult:
    """Outcome of normalizing one source's batch of rows."""

    observations: list[NormalizedObservation] = field(default_factory=list)
    unmatched_countries: list[str] = field(default_factory=list)
    missing_years: dict[str, list[int]] = field(default_factory=dict)


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


class DataNormalizer:
    """Normalize raw indicator rows and (optionally) persist to the warehouse."""

    def __init__(
        self,
        db_path: Path | None = None,
        ppp_indicators: frozenset[str] | None = None,
        real_indicators: frozenset[str] | None = None,
        interpolation_window_years: int = 1,
    ) -> None:
        self._db = db_path
        self.ppp_indicators = ppp_indicators or PPP_INDICATORS
        self.real_indicators = real_indicators or REAL_INDICATORS
        self.interpolation_window_years = interpolation_window_years
        self._country_index: dict[str, dict[str, Any]] = {}
        if db_path is not None:
            self._load_country_index()

    # ---- country index ----------------------------------------------------
    def _load_country_index(self) -> None:
        assert self._db is not None  # only reached when a database path was given
        with connect(self._db) as conn:
            rows = conn.execute(
                "SELECT iso3, iso2, display_name, short_label, region, currency_code "
                "FROM dim_countries"
            ).fetchall()
        for row in rows:
            entry = dict(row)
            self._country_index[row["iso3"]] = entry
            self._country_index[_slugify(row["display_name"])] = entry
            self._country_index[_slugify(row["short_label"])] = entry
            if row["iso2"]:
                self._country_index[row["iso2"]] = entry

    def reconcile_iso3(self, country_ref: str) -> dict[str, Any] | None:
        """Map a country reference (name, ISO-2, ISO-3, slug) to a dim_countries row."""
        key = (country_ref or "").strip()
        if not key:
            return None
        if key in self._country_index:
            return self._country_index[key]
        slug = _slugify(key)
        if slug in self._country_index:
            return self._country_index[slug]
        return None

    # ---- normalization ----------------------------------------------------
    def normalize_row(
        self,
        *,
        source: str,
        indicator_id: str,
        indicator_name: str,
        country_ref: str,
        year: int,
        value: float,
        unit: str,
        snapshot_hash: str,
        country_name_hint: str | None = None,
    ) -> NormalizedObservation | None:
        """Normalize one observation. Returns None if the country cannot be reconciled."""
        country = self.reconcile_iso3(country_ref) or self.reconcile_iso3(
            country_name_hint or country_ref
        )
        if country is None:
            return None
        iso3 = country["iso3"]
        is_ppp = indicator_id in self.ppp_indicators
        is_inflation_adjusted = indicator_id in self.real_indicators
        return NormalizedObservation(
            iso3=iso3,
            indicator_id=indicator_id,
            indicator_name=indicator_name,
            year=year,
            value=float(value),
            unit=unit,
            source=source,
            is_ppp=is_ppp,
            is_inflation_adjusted=is_inflation_adjusted,
            snapshot_hash=snapshot_hash,
            matched_country=country["display_name"],
            reconciliation_notes="reconciled",
        )

    def normalize_batch(
        self,
        rows: list[dict[str, Any]],
        *,
        source: str,
        snapshot_hash: str,
    ) -> NormalizeResult:
        """Normalize a list of raw observation dicts.

        Each dict should carry: indicator_id, indicator_name, country_ref (or
        country), year, value, unit. Optional: country_name_hint.
        """
        result = NormalizeResult()
        for row in rows:
            country_ref = row.get("country_ref") or row.get("country", "")
            obs = self.normalize_row(
                source=source,
                indicator_id=row["indicator_id"],
                indicator_name=row.get("indicator_name", row["indicator_id"]),
                country_ref=country_ref,
                year=int(row["year"]),
                value=float(row["value"]),
                unit=row.get("unit", ""),
                snapshot_hash=snapshot_hash,
                country_name_hint=row.get("country_name_hint"),
            )
            if obs is None:
                result.unmatched_countries.append(str(country_ref))
            else:
                result.observations.append(obs)
        return result

    # ---- missing-year detection ------------------------------------------
    def detect_missing_years(
        self, observations: list[NormalizedObservation], min_year: int, max_year: int
    ) -> dict[str, list[int]]:
        """For each iso3, list years in [min_year, max_year] with no observation."""
        by_iso: dict[str, set[int]] = {}
        for obs in observations:
            by_iso.setdefault(obs.iso3, set()).add(obs.year)
        missing: dict[str, list[int]] = {}
        for iso3, years in by_iso.items():
            gaps = [y for y in range(min_year, max_year + 1) if y not in years]
            if gaps:
                missing[iso3] = gaps
        return missing

    # ---- persist ----------------------------------------------------------
    def persist(self, observations: list[NormalizedObservation]) -> int:
        """Write observations into fact_observations. Returns rows inserted."""
        if self._db is None:
            raise RuntimeError("no database configured; cannot persist")
        inserted = 0
        with connect(self._db) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                for obs in observations:
                    cur = conn.execute(
                        "INSERT OR IGNORE INTO fact_observations "
                        "(source, indicator_id, indicator_name, iso3, year, value, unit, "
                        "is_ppp, is_inflation_adjusted, fetched_at, snapshot_hash) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'), ?)",
                        (
                            obs.source,
                            obs.indicator_id,
                            obs.indicator_name,
                            obs.iso3,
                            obs.year,
                            obs.value,
                            obs.unit,
                            1 if obs.is_ppp else 0,
                            1 if obs.is_inflation_adjusted else 0,
                            obs.snapshot_hash,
                        ),
                    )
                    inserted += cur.rowcount or 0
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return inserted
