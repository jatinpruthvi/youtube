"""DAT-02/03/04/05 — World Bank, FRED, OECD, and secondary connectors.

Every connector test runs offline: record mode writes a cassette via
``httpx.MockTransport``, replay mode reads it back. No network is ever used
(`ARCHITECTURE.md` A8).
"""

from __future__ import annotations

import json
import pathlib

import httpx
import pytest

from factory.data.connectors.base import Cassette, CassetteMode, ConnectorError
from factory.data.connectors.fred import FREDConnector
from factory.data.connectors.oecd import OECDConnector
from factory.data.connectors.secondary import (
    DBnomicsConnector,
    IMFConnector,
    OWIDConnector,
    UNDataConnector,
)
from factory.data.connectors.worldbank import WorldBankConnector


ORIG_CASSETTE_DIR = None


def setup_module() -> None:
    from factory.data.connectors import base as base_mod

    global ORIG_CASSETTE_DIR
    ORIG_CASSETTE_DIR = base_mod.CASSETTE_DIR


def _set_dir(tmp_path: pathlib.Path) -> None:
    from factory.data.connectors import base as base_mod

    base_mod.CASSETTE_DIR = tmp_path


def _restore_dir() -> None:
    from factory.data.connectors import base as base_mod

    base_mod.CASSETTE_DIR = ORIG_CASSETTE_DIR


# ============================================================================
# DAT-02 — World Bank
# ============================================================================
def test_worldbank_fetch_indicator_paginates_and_returns_rows(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            page = int(request.url.params.get("page", "1"))
            if page == 1:
                return httpx.Response(
                    200,
                    json=[
                        {"page": 1, "pages": 2, "per_page": "500", "total": 750},
                        [{"date": "2026", "value": 1400000000, "country": {"id": "IND", "value": "India"}}],
                    ],
                )
            # page 2: last page
            return httpx.Response(
                200,
                json=[
                    {"page": 2, "pages": 2, "per_page": "500", "total": 750},
                    [{"date": "2025", "value": 1390000000, "country": {"id": "IND", "value": "India"}}],
                ],
            )

        transport = httpx.MockTransport(handler)
        conn = WorldBankConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            rows = conn.fetch_indicator("SP.POP.TOTL", iso3="IND")
            assert len(rows) == 2
            assert rows[0]["date"] == "2026"
            assert rows[0]["value"] == 1400000000
            assert rows[1]["date"] == "2025"
            assert rows[1]["value"] == 1390000000

            # two cassette files written (one per page)
            cassettes = list(tmp_path.glob("worldbank_*.json"))
            assert len(cassettes) == 2
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_dir()


def test_worldbank_replay_uses_cassette(tmp_path: pathlib.Path) -> None:
    _set_dir(tmp_path)
    try:
        from factory.data.connectors.base import _request_key

        cassette = Cassette("worldbank", CassetteMode.REPLAY)
        cassette.write(
            "GET",
            "https://api.worldbank.org/v2/country/IND/indicator/SP.POP.TOTL",
            {
                "format": "json",
                "per_page": 500,
                "page": 1,
                "country": "IND",
                "date": "2026",
            },
            [
                {"page": 1, "pages": 1, "per_page": "500", "total": 1},
                [{"date": "2026", "value": 1400000000}],
            ],
        )

        conn = WorldBankConnector(mode=CassetteMode.REPLAY)
        try:
            rows = conn.fetch_indicator("SP.POP.TOTL", iso3="IND", year=2026)
            assert len(rows) == 1
            assert rows[0]["value"] == 1400000000
        finally:
            conn.close()
    finally:
        _restore_dir()


# ============================================================================
# DAT-03 — FRED
# ============================================================================
def test_fred_fetch_series_returns_observations(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    monkeypatch.setenv("FRED_API_KEY", "test-key-123")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "observations": [
                        {"date": "2026-01-01", "value": "1400.50"},
                        {"date": "2026-02-01", "value": "1410.25"},
                    ],
                    "observation_start": "2026-01-01",
                    "observation_end": "2026-02-01",
                },
            )

        transport = httpx.MockTransport(handler)
        conn = FREDConnector(api_key="test-key-123", mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            obs = conn.fetch_series("GDP", start="2026-01-01", end="2026-02-01")
            assert len(obs) == 2
            assert obs[0]["series_id"] == "GDP"
            assert obs[0]["date"] == "2026-01-01"
            assert obs[0]["value"] == "1400.50"
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        monkeypatch.delenv("FRED_API_KEY", raising=False)
        _restore_dir()


def test_fred_requires_api_key() -> None:
    with pytest.raises(ConnectorError, match="FRED_API_KEY"):
        FREDConnector(api_key="")


# ============================================================================
# DAT-04 — OECD SDMX
# ============================================================================
def test_oecd_fetch_dataset_returns_parsed_json(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"structure": {"dimensions": [{"name": "REF_AREA"}]}, "dataSets": []},
            )

        transport = httpx.MockTransport(handler)
        conn = OECDConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            data = conn.fetch_dataset("EARNT_FULL", dimensions=".AUS", start_period="2020")
            assert data["structure"]["dimensions"][0]["name"] == "REF_AREA"
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_dir()


# ============================================================================
# DAT-05 — secondary connectors
# ============================================================================
def test_dbnomics_fetch_series(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"series": {"code": "SP.POP.TOTL", "period": "2026", "value": 1400000000}},
            )

        transport = httpx.MockTransport(handler)
        conn = DBnomicsConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            data = conn.fetch_series("WB", "SP_POP_TOTL", "SP.POP.TOTL")
            assert data["series"]["code"] == "SP.POP.TOTL"
            assert data["series"]["value"] == 1400000000
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_dir()


def test_imf_fetch_indicator(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"indicator": "NGDP_RPCH", "values": {"IND": 7.2, "USA": 2.5}},
            )

        transport = httpx.MockTransport(handler)
        conn = IMFConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            data = conn.fetch_indicator("NGDP_RPCH", iso3s="IND,USA")
            assert data["values"]["IND"] == 7.2
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_dir()


def test_owid_fetch_dataset(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"dataset": "gdp-per-capita", "rows": [{"entity": "India", "year": 2026, "value": 2500.0}]},
            )

        transport = httpx.MockTransport(handler)
        conn = OWIDConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            data = conn.fetch_dataset("gdp-per-capita", iso3s="IND")
            assert data["dataset"] == "gdp-per-capita"
            assert data["rows"][0]["entity"] == "India"
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_dir()


def test_undata_query(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"data": [{"country": "India", "value": 1400000000}]})

        transport = httpx.MockTransport(handler)
        conn = UNDataConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            data = conn.query(datafilter="population")
            assert data["data"][0]["country"] == "India"
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_dir()


# ============================================================================
# replay mode for all connectors: no network
# ============================================================================
def test_all_connectors_replay_without_network(tmp_path: pathlib.Path) -> None:
    _set_dir(tmp_path)
    try:
        # Pre-populate cassettes for each connector
        cassettes = {
            "worldbank": (
                "https://api.worldbank.org/v2/country/IND/indicator/SP.POP.TOTL",
                {"format": "json", "per_page": 500, "page": 1, "country": "IND", "date": "2026"},
                [
                    {"page": 1, "pages": 1, "per_page": "500", "total": 1},
                    [{"date": "2026", "value": 1400000000}],
                ],
            ),
            "fred": (
                "https://api.stlouisfed.org/fred/series/observations",
                {"api_key": "k", "file_type": "json", "series_id": "GDP"},
                {"observations": [{"date": "2026-01-01", "value": "1.0"}]},
            ),
            "oecd": (
                "https://sdmx.oecd.org/public/rest/data/EARNT_FULL/.AUS",
                {"format": "json", "detail": "full"},
                {"structure": {}},
            ),
            "dbnomics": (
                "https://api.db.nomics.world/v2/series/WB/SP_POP_TOTL/SP.POP.TOTL",
                {"format": "json"},
                {"series": {}},
            ),
            "imf": (
                "https://www.imf.org/external/datamapper/api/v1/NGDP_RPCH",
                {"iso3s": "IND"},
                {"indicator": "NGDP_RPCH"},
            ),
            "owid": (
                "https://ourworldindata.org/grapher/gdp-per-capita",
                {"format": "csv", "iso3s": "IND"},
                {"dataset": "gdp-per-capita"},
            ),
            "undata": (
                "https://data.un.org/Handlers/DownloadHandler.ashx",
                {"DataFilter": "pop", "format": "json", "lang": "en"},
                {"data": []},
            ),
        }

        for connector, (url, params, body) in cassettes.items():
            Cassette(connector, CassetteMode.REPLAY).write("GET", url, params, body)

        # World Bank replay
        conn = WorldBankConnector(mode=CassetteMode.REPLAY)
        rows = conn.fetch_indicator("SP.POP.TOTL", iso3="IND", year=2026)
        assert rows[0]["value"] == 1400000000
        conn.close()

        # FRED replay
        conn = FREDConnector(api_key="k", mode=CassetteMode.REPLAY)
        obs = conn.fetch_series("GDP")
        assert obs[0]["value"] == "1.0"
        conn.close()

        # OECD replay
        conn = OECDConnector(mode=CassetteMode.REPLAY)
        data = conn.fetch_dataset("EARNT_FULL", dimensions=".AUS")
        assert data["structure"] == {}
        conn.close()

        # DBnomics replay
        conn = DBnomicsConnector(mode=CassetteMode.REPLAY)
        data = conn.fetch_series("WB", "SP_POP_TOTL", "SP.POP.TOTL")
        assert data["series"] == {}
        conn.close()

        # IMF replay
        conn = IMFConnector(mode=CassetteMode.REPLAY)
        data = conn.fetch_indicator("NGDP_RPCH", iso3s="IND")
        assert data["indicator"] == "NGDP_RPCH"
        conn.close()

        # OWID replay
        conn = OWIDConnector(mode=CassetteMode.REPLAY)
        data = conn.fetch_dataset("gdp-per-capita", iso3s="IND")
        assert data["dataset"] == "gdp-per-capita"
        conn.close()

        # UN Data replay
        conn = UNDataConnector(mode=CassetteMode.REPLAY)
        data = conn.query(datafilter="pop")
        assert data["data"] == []
        conn.close()
    finally:
        _restore_dir()
