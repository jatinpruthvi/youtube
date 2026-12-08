"""DAT-08 — FastMCP data-grounding server.

Every tool returns only warehouse-backed rows with Fact IDs. No cloud, no
network — tests use a local SQLite warehouse seeded with fixture rows.
"""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

sys.path.insert(0, "src")

from factory.app.migrate import connect  # noqa: E402
from factory.data.mcp_server import get_indicator, rank_countries, get_series, search_datasets  # noqa: E402

SCHEMA_PATH = pathlib.Path("data/schema.sql")


def _init_db(db: pathlib.Path) -> None:
    with connect(db) as conn:
        conn.executescript(SCHEMA_PATH.read_text())
    with connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany(
            "INSERT INTO dim_countries "
            "(iso3, iso2, display_name, short_label, region, currency_code, flag_svg_path, geojson_id, source, license) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("USA", "US", "United States", "USA", "North America", "USD", "flags/us.svg", "USA.geo", "World Bank", "CC-BY-4.0"),
                ("IND", "IN", "India", "India", "South Asia", "INR", "flags/in.svg", "IND.geo", "World Bank", "CC-BY-4.0"),
                ("DEU", "DE", "Germany", "Germany", "Europe", "EUR", "flags/de.svg", "DEU.geo", "World Bank", "CC-BY-4.0"),
            ],
        )
        conn.executemany(
            "INSERT INTO fact_observations "
            "(source, indicator_id, indicator_name, iso3, year, value, unit, is_ppp, is_inflation_adjusted, snapshot_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "USA", 2024, 70000.0, "current international $", 1, 0, "a" * 64),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "IND", 2024, 9000.0, "current international $", 1, 0, "b" * 64),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "DEU", 2024, 58000.0, "current international $", 1, 0, "c" * 64),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "USA", 2020, 60000.0, "current international $", 1, 0, "d" * 64),
                ("worldbank", "SP.POP.TOTL", "Population", "IND", 2024, 1400000000.0, "persons", 0, 0, "e" * 64),
            ],
        )
        conn.execute("COMMIT")


# ---- get_indicator -------------------------------------------------------
def test_get_indicator_returns_fact_row(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(get_indicator("worldbank", "NY.GDP.PCAP.PP.CD", "USA", 2024, db_path=str(db)))
    assert result["fact_id"].startswith("F")
    assert result["iso3"] == "USA"
    assert result["value"] == 70000.0
    assert result["unit"] == "current international $"
    assert result["source"] == "worldbank"


def test_get_indicator_not_found_returns_error(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(get_indicator("worldbank", "NONEXISTENT", "USA", 2024, db_path=str(db)))
    assert result["error"] == "not_found"


# ---- rank_countries ------------------------------------------------------
def test_rank_countries_returns_ranked_list(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(rank_countries("NY.GDP.PCAP.PP.CD", 2024, n=5, order="desc", db_path=str(db)))
    countries = result["countries"]
    assert len(countries) == 3
    assert countries[0]["iso3"] == "USA"   # 70000
    assert countries[0]["value"] == 70000.0
    assert countries[1]["iso3"] == "DEU"   # 58000
    assert countries[2]["iso3"] == "IND"   # 9000
    assert all(c["fact_id"].startswith("F") for c in countries)


def test_rank_countries_ascending(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(rank_countries("NY.GDP.PCAP.PP.CD", 2024, n=5, order="asc", db_path=str(db)))
    countries = result["countries"]
    assert countries[0]["iso3"] == "IND"   # 9000 (lowest)


def test_rank_countries_not_found(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(rank_countries("NONEXISTENT", 2024, db_path=str(db)))
    assert result["error"] == "not_found"


# ---- get_series ----------------------------------------------------------
def test_get_series_returns_time_series(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(get_series("worldbank", "NY.GDP.PCAP.PP.CD", "USA", db_path=str(db)))
    assert result["iso3"] == "USA"
    assert len(result["points"]) == 2
    years = {p["year"] for p in result["points"]}
    assert years == {2020, 2024}
    assert all(p["fact_id"].startswith("F") for p in result["points"])


def test_get_series_with_year_range(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(
        get_series("worldbank", "NY.GDP.PCAP.PP.CD", "USA", start_year=2021, end_year=2023, db_path=str(db))
    )
    assert result["error"] == "not_found"  # USA only has 2020 and 2024


def test_get_series_not_found(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(get_series("worldbank", "NONEXISTENT", "USA", db_path=str(db)))
    assert result["error"] == "not_found"


# ---- search_datasets -----------------------------------------------------
def test_search_datasets_returns_indicators(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(search_datasets(db_path=str(db)))
    indicators = result["indicators"]
    assert len(indicators) == 2  # NY.GDP.PCAP.PP.CD and SP.POP.TOTL
    gdp = [i for i in indicators if i["indicator_id"] == "NY.GDP.PCAP.PP.CD"][0]
    assert gdp["observations"] == 4
    assert gdp["country_count"] == 3
    assert gdp["first_year"] == 2020
    assert gdp["last_year"] == 2024


def test_search_datasets_with_query(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "production.db"
    _init_db(db)

    result = json.loads(search_datasets(query="GDP", db_path=str(db)))
    indicators = result["indicators"]
    assert len(indicators) == 1
    assert indicators[0]["indicator_id"] == "NY.GDP.PCAP.PP.CD"


# ---- grounding guarantee: no number absent from warehouse ----------------
def test_no_fabricated_numbers(tmp_path: pathlib.Path) -> None:
    """Every number returned by any tool traces to a warehouse row."""
    db = tmp_path / "production.db"
    _init_db(db)

    # get_indicator
    ind = json.loads(get_indicator("worldbank", "NY.GDP.PCAP.PP.CD", "USA", 2024, db_path=str(db)))
    assert ind["value"] == 70000.0

    # rank_countries - all values must be real
    ranks = json.loads(rank_countries("NY.GDP.PCAP.PP.CD", 2024, n=10, db_path=str(db)))
    real_values = {70000.0, 58000.0, 9000.0}
    for c in ranks["countries"]:
        assert c["value"] in real_values

    # get_series - all points must be real
    series = json.loads(get_series("worldbank", "NY.GDP.PCAP.PP.CD", "USA", db_path=str(db)))
    series_values = {p["value"] for p in series["points"]}
    assert series_values == {70000.0, 60000.0}
