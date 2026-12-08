"""DAT-07 — Deterministic Statistical Analyzer & DataBrief generator.

Depends on DAT-01/DAT-06 (warehouse + normalizer). No cloud, no network.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, "src")

from factory.app.migrate import connect  # noqa: E402
from factory.contracts.facts import FactRecord  # noqa: E402
from factory.data.analyzer import StatisticalAnalyzer, brief_to_json  # noqa: E402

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
                ("FRA", "FR", "France", "France", "Europe", "EUR", "flags/fr.svg", "FRA.geo", "World Bank", "CC-BY-4.0"),
                ("JPN", "JP", "Japan", "Japan", "Asia", "JPY", "flags/jp.svg", "JPN.geo", "World Bank", "CC-BY-4.0"),
            ],
        )
        conn.executemany(
            "INSERT INTO fact_observations "
            "(source, indicator_id, indicator_name, iso3, year, value, unit, is_ppp, is_inflation_adjusted, snapshot_hash) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                # GDP per capita PPP, 2020-2024
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "USA", 2020, 60000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "USA", 2024, 70000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "IND", 2020, 6000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "IND", 2024, 9000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "DEU", 2020, 50000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "DEU", 2024, 58000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "FRA", 2020, 45000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "FRA", 2024, 52000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "JPN", 2020, 40000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "NY.GDP.PCAP.PP.CD", "GDP per capita, PPP", "JPN", 2024, 44000.0, "current international $", 1, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                # Population (nominal) - an outlier candidate
                ("worldbank", "SP.POP.TOTL", "Population", "IND", 2024, 1400000000.0, "persons", 0, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
                ("worldbank", "SP.POP.TOTL", "Population", "USA", 2024, 340000000.0, "persons", 0, 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
            ],
        )
        conn.execute("COMMIT")


# ---- build_brief ---------------------------------------------------------
def test_build_brief_produces_facts_and_statistics(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    result = analyzer.build_brief(
        episode_id="ep-0001",
        indicator_ids=["NY.GDP.PCAP.PP.CD"],
        min_year=2020,
        max_year=2024,
        top_n=3,
        bottom_n=3,
    )

    assert isinstance(result, dict)
    assert result["episode_id"] == "ep-0001"
    assert result["row_count"] == 10
    assert len(result["facts"]) == 10
    assert all(f["fact_id"].startswith("F") for f in result["facts"])
    assert len(result["statistics"]) > 0
    assert result["snapshot_hash"] is not None
    assert len(result["snapshot_hash"]) == 64


def test_brief_is_deterministic(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    r1 = analyzer.build_brief(episode_id="ep-0001", indicator_ids=["NY.GDP.PCAP.PP.CD"], min_year=2020, max_year=2024)
    r2 = analyzer.build_brief(episode_id="ep-0001", indicator_ids=["NY.GDP.PCAP.PP.CD"], min_year=2020, max_year=2024)
    assert r1["snapshot_hash"] == r2["snapshot_hash"]
    assert [f["fact_id"] for f in r1["facts"]] == [f["fact_id"] for f in r2["facts"]]
    assert [s["name"] for s in r1["statistics"]] == [s["name"] for s in r2["statistics"]]


def test_top_bottom_n_are_correct(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    result = analyzer.build_brief(
        episode_id="ep-0001",
        indicator_ids=["NY.GDP.PCAP.PP.CD"],
        min_year=2024,
        max_year=2024,
        top_n=2,
        bottom_n=2,
    )
    # 2024 values: USA 70000, DEU 58000, FRA 52000, IND 9000, JPN 44000
    top_names = [s["name"] for s in result["statistics"] if s["name"].startswith("Top")]
    bottom_names = [s["name"] for s in result["statistics"] if s["name"].startswith("Bottom")]
    assert "Top 1" in top_names[0] or "70000" in str([s["value"] for s in result["statistics"] if s["name"].startswith("Top")])
    top_values = sorted([s["value"] for s in result["statistics"] if s["name"].startswith("Top")], reverse=True)
    assert top_values[0] == 70000.0  # USA
    assert top_values[1] == 58000.0  # DEU
    bottom_values = sorted([s["value"] for s in result["statistics"] if s["name"].startswith("Bottom")])
    assert bottom_values[0] == 9000.0  # IND
    assert bottom_values[1] == 44000.0  # JPN


def test_median_and_cagr_computed(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    result = analyzer.build_brief(
        episode_id="ep-0001",
        indicator_ids=["NY.GDP.PCAP.PP.CD"],
        min_year=2020,
        max_year=2024,
        top_n=1,
        bottom_n=1,
    )
    stat_names = [s["name"] for s in result["statistics"]]
    assert any("Median" in n for n in stat_names)
    assert any("CAGR" in n for n in stat_names)


def test_outlier_detected(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    # Include population rows: IND 1.4B is a massive outlier vs PPP GDP values
    result = analyzer.build_brief(
        episode_id="ep-0001",
        indicator_ids=["NY.GDP.PCAP.PP.CD", "SP.POP.TOTL"],
        min_year=2024,
        max_year=2024,
        top_n=1,
        bottom_n=1,
    )
    stat_names = [s["name"] for s in result["statistics"]]
    assert any("Outlier" in n for n in stat_names)


# ---- DataBrief contract validation ---------------------------------------
def test_brief_validates_as_data_brief_contract(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    result = analyzer.build_brief(
        episode_id="ep-0001",
        indicator_ids=["NY.GDP.PCAP.PP.CD"],
        min_year=2020,
        max_year=2024,
    )

    fact_ids = {f["fact_id"] for f in result["facts"]}
    for stat in result["statistics"][:2]:
        assert set(stat["fact_ids"]).issubset(fact_ids)


def test_empty_observations_raise(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    with pytest.raises(ValueError, match="no observations"):
        analyzer.build_brief(episode_id="ep-0001", indicator_ids=["NONEXISTENT"], min_year=2020, max_year=2024)


# ---- serialization -------------------------------------------------------
def test_brief_to_json_is_deterministic(tmp_path: pathlib.Path) -> None:
    db = tmp_path / "warehouse.sqlite3"
    _init_db(db)
    analyzer = StatisticalAnalyzer(db)

    result = analyzer.build_brief(
        episode_id="ep-0001",
        indicator_ids=["NY.GDP.PCAP.PP.CD"],
        min_year=2020,
        max_year=2024,
    )
    j1 = brief_to_json(result)
    j2 = brief_to_json(result)
    assert j1 == j2
    assert '"snapshot_hash"' in j1
    assert '"F001"' in j1 or '"fact_id"' in j1
