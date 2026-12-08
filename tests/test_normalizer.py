"""DAT-06 — Data Normalizer: ISO-3 reconciliation, PPP/Nominal tagging, missing-year detection.

Depends on DAT-01 (warehouse schema) for the dim_countries reference table.
No cloud, no network.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, "src")

from factory.app.migrate import connect  # noqa: E402
from factory.data.normalizer import (
    DataNormalizer,
    NormalizedObservation,
    NormalizeResult,
    PPP_INDICATORS,
    REAL_INDICATORS,
)

SCHEMA_PATH = pathlib.Path("data/schema.sql")


def _init_db(db: pathlib.Path) -> None:
    with connect(db) as conn:
        conn.executescript(SCHEMA_PATH.read_text())
    # Seed a few countries
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany(
            "INSERT INTO dim_countries "
            "(iso3, iso2, display_name, short_label, region, currency_code, flag_svg_path, geojson_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("USA", "US", "United States", "USA", "North America", "USD", "flags/us.svg", "USA.geo"),
                ("IND", "IN", "India", "India", "South Asia", "INR", "flags/in.svg", "IND.geo"),
                ("DEU", "DE", "Germany", "Germany", "Europe", "EUR", "flags/de.svg", "DEU.geo"),
                ("FRA", "FR", "France", "France", "Europe", "EUR", "flags/fr.svg", "FRA.geo"),
            ],
        )
        conn.execute("COMMIT")


# ---- ISO-3 reconciliation -------------------------------------------------
def test_reconcile_iso3_by_name_and_iso2_and_iso3(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    assert n.reconcile_iso3("United States")["iso3"] == "USA"
    assert n.reconcile_iso3("US")["iso3"] == "USA"
    assert n.reconcile_iso3("USA")["iso3"] == "USA"
    assert n.reconcile_iso3("unitedstates")["iso3"] == "USA"  # slug
    assert n.reconcile_iso3("Germany")["iso3"] == "DEU"
    assert n.reconcile_iso3("DE")["iso3"] == "DEU"
    assert n.reconcile_iso3("") is None
    assert n.reconcile_iso3("NowhereLand") is None


# ---- normalization --------------------------------------------------------
def test_normalize_row_tags_ppp_and_nominal(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    obs = n.normalize_row(
        source="worldbank",
        indicator_id="NY.GDP.PCAP.PP.CD",
        indicator_name="GDP per capita, PPP",
        country_ref="IND",
        year=2026,
        value=9500.0,
        unit="current international $",
        snapshot_hash="a" * 64,
    )
    assert obs is not None
    assert obs.iso3 == "IND"
    assert obs.is_ppp is True
    assert obs.is_inflation_adjusted is False
    assert obs.matched_country == "India"

    obs2 = n.normalize_row(
        source="worldbank",
        indicator_id="NY.GDP.PCAP.CD",
        indicator_name="GDP per capita, nominal",
        country_ref="IND",
        year=2026,
        value=2500.0,
        unit="current US$",
        snapshot_hash="b" * 64,
    )
    assert obs2 is not None
    assert obs2.is_ppp is False


def test_normalize_row_real_indicator_tagged(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    obs = n.normalize_row(
        source="worldbank",
        indicator_id="NY.GDP.PCAP.KD",
        indicator_name="GDP per capita, constant",
        country_ref="USA",
        year=2026,
        value=60000.0,
        unit="constant 2015 US$",
        snapshot_hash="c" * 64,
    )
    assert obs is not None
    assert obs.is_inflation_adjusted is True
    assert obs.is_ppp is False


def test_normalize_row_unmatched_country_return_none(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    obs = n.normalize_row(
        source="worldbank",
        indicator_id="SP.POP.TOTL",
        indicator_name="Population",
        country_ref="NotACountry",
        year=2026,
        value=1.0,
        unit="persons",
        snapshot_hash="d" * 64,
    )
    assert obs is None


def test_normalize_batch_reports_unmatched(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    result = n.normalize_batch(
        [
            {"indicator_id": "SP.POP.TOTL", "country_ref": "IND", "year": 2026,
             "value": 1400000000, "unit": "persons"},
            {"indicator_id": "SP.POP.TOTL", "country_ref": "ZZZ", "year": 2026,
             "value": 1.0, "unit": "persons"},
        ],
        source="worldbank",
        snapshot_hash="e" * 64,
    )
    assert len(result.observations) == 1
    assert result.unmatched_countries == ["ZZZ"]


# ---- missing-year detection ----------------------------------------------
def test_detect_missing_years_flags_gaps(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    obs = [
        NormalizedObservation(
            iso3="USA", indicator_id="x", indicator_name="x", year=2020, value=1.0,
            unit="u", source="s", is_ppp=False, is_inflation_adjusted=False,
            snapshot_hash="h" * 64,
        ),
        NormalizedObservation(
            iso3="USA", indicator_id="x", indicator_name="x", year=2022, value=2.0,
            unit="u", source="s", is_ppp=False, is_inflation_adjusted=False,
            snapshot_hash="h" * 64,
        ),
        NormalizedObservation(
            iso3="IND", indicator_id="x", indicator_name="x", year=2020, value=1.0,
            unit="u", source="s", is_ppp=False, is_inflation_adjusted=False,
            snapshot_hash="h" * 64,
        ),
    ]
    missing = n.detect_missing_years(obs, min_year=2020, max_year=2022)
    assert missing == {"USA": [2021], "IND": [2021, 2022]}


def test_detect_missing_years_no_gaps(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    obs = [
        NormalizedObservation(
            iso3="USA", indicator_id="x", indicator_name="x", year=2020, value=1.0,
            unit="u", source="s", is_ppp=False, is_inflation_adjusted=False,
            snapshot_hash="h" * 64,
        ),
        NormalizedObservation(
            iso3="USA", indicator_id="x", indicator_name="x", year=2021, value=2.0,
            unit="u", source="s", is_ppp=False, is_inflation_adjusted=False,
            snapshot_hash="h" * 64,
        ),
    ]
    assert n.detect_missing_years(obs, min_year=2020, max_year=2021) == {}


# ---- persist --------------------------------------------------------------
def test_persist_writes_to_fact_observations(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    n = DataNormalizer(db)

    obs = n.normalize_row(
        source="worldbank",
        indicator_id="SP.POP.TOTL",
        indicator_name="Population",
        country_ref="IND",
        year=2026,
        value=1400000000,
        unit="persons",
        snapshot_hash="f" * 64,
    )
    assert obs is not None
    inserted = n.persist([obs])
    assert inserted == 1

    # Re-persisting the same row is a no-op (INSERT OR IGNORE)
    inserted_again = n.persist([obs])
    assert inserted_again == 0

    with connect(db) as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS n FROM fact_observations WHERE iso3 = 'IND'"
        ).fetchone()["n"]
        assert count == 1
        row = conn.execute(
            "SELECT is_ppp, is_inflation_adjusted FROM fact_observations WHERE iso3 = 'IND'"
        ).fetchone()
        assert row["is_ppp"] == 0
        assert row["is_inflation_adjusted"] == 0


# ---- constants ------------------------------------------------------------
def test_ppp_and_real_indicator_sets_nonempty() -> None:
    assert "NY.GDP.PCAP.PP.CD" in PPP_INDICATORS
    assert "NY.GDP.PCAP.KD" in REAL_INDICATORS
    assert "SP.POP.TOTL" not in PPP_INDICATORS  # population is nominal
