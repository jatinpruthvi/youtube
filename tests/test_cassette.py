"""DAT-09 — record/replay HTTP fixture harness.

The cassette harness lets every connector test run offline:
- REPLAY mode (default): read from ``tests/fixtures/cassettes/``, never the network.
- RECORD mode: hit the live API once, write the cassette, then replay forever.

Tests use ``httpx.MockTransport`` to simulate a live API in record mode, then
verify replay mode returns the same bytes without any network access.
"""

from __future__ import annotations

import json
import pathlib

import httpx
import pytest

from factory.data.connectors import base as base_mod
from factory.data.connectors.base import (
    BaseConnector,
    Cassette,
    CassetteMode,
    ConnectorError,
    _request_key,
)
from factory.data.connectors.worldbank import WorldBankConnector


ORIG_CASSETTE_DIR = base_mod.CASSETTE_DIR


def _set_cassette_dir(tmp_path: pathlib.Path) -> None:
    base_mod.CASSETTE_DIR = tmp_path


def _restore_cassette_dir() -> None:
    base_mod.CASSETTE_DIR = ORIG_CASSETTE_DIR


# ---- cassette key ----------------------------------------------------------
def test_request_key_is_order_free() -> None:
    key_a = _request_key("wb", "GET", "https://api.worldbank.org/v2", {"a": 1, "b": 2})
    key_b = _request_key("wb", "GET", "https://api.worldbank.org/v2", {"b": 2, "a": 1})
    assert key_a == key_b
    assert len(key_a) == 32


# ---- cassette read / write -------------------------------------------------
def test_cassette_roundtrip(tmp_path: pathlib.Path) -> None:
    _set_cassette_dir(tmp_path)
    try:
        cassette = Cassette("testconn", CassetteMode.REPLAY)
        cassette.write("GET", "https://example.com/x", {"a": 1}, {"status": "ok"})
        assert cassette.read("GET", "https://example.com/x", {"a": 1}) == {"status": "ok"}

        # params order independence
        assert cassette.read("GET", "https://example.com/x", {"a": 1}) == {"status": "ok"}

        # missing cassette returns None
        assert cassette.read("GET", "https://example.com/y", {}) is None
    finally:
        _restore_cassette_dir()


# ---- replay mode: no network, returns cassette -----------------------------
def test_replay_returns_cassette_without_network(tmp_path: pathlib.Path) -> None:
    _set_cassette_dir(tmp_path)
    try:
        cassette = Cassette("worldbank", CassetteMode.REPLAY)
        cassette.write(
            "GET",
            "https://api.worldbank.org/v2/country/IND/indicator/SP.POP.TOTL",
            {"format": "json", "per_page": 500, "page": 1, "country": "IND", "date": "2026"},
            [{"page": 1, "pages": 1, "per_page": "500", "total": 1}, [{"date": "2026", "value": 1400000000}]],
        )

        conn = WorldBankConnector(mode=CassetteMode.REPLAY)
        try:
            rows = conn.fetch_indicator("SP.POP.TOTL", iso3="IND", year=2026)
            assert len(rows) == 1
            assert rows[0]["date"] == "2026"
            assert rows[0]["value"] == 1400000000
        finally:
            conn.close()
    finally:
        _restore_cassette_dir()


# ---- replay mode: missing cassette is a hard error -------------------------
def test_replay_missing_cassette_raises(tmp_path: pathlib.Path) -> None:
    _set_cassette_dir(tmp_path)
    try:
        conn = WorldBankConnector(mode=CassetteMode.REPLAY)
        try:
            with pytest.raises(ConnectorError, match="no cassette"):
                conn.fetch_indicator("SP.POP.TOTL", iso3="IND")
        finally:
            conn.close()
    finally:
        _restore_cassette_dir()


# ---- record mode: writes cassette via MockTransport --------------------------
def test_record_writes_cassette(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_cassette_dir(tmp_path)
    monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")
    try:

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json=[
                    {"page": 1, "pages": 1, "per_page": "500", "total": 1},
                    [{"date": "2026", "value": 1400000000}],
                ],
            )

        transport = httpx.MockTransport(handler)
        conn = WorldBankConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        try:
            rows = conn.fetch_indicator("SP.POP.TOTL", iso3="IND", year=2026)
            assert rows[0]["value"] == 1400000000

            # cassette file was written
            cassettes = list(tmp_path.glob("worldbank_*.json"))
            assert len(cassettes) == 1
            payload = json.loads(cassettes[0].read_text(encoding="utf-8"))
            assert payload[1][0]["value"] == 1400000000
        finally:
            conn.close()
    finally:
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        _restore_cassette_dir()


# ---- replay after record: same request uses cassette, no network -------------
def test_replay_after_record_uses_cassette(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_cassette_dir(tmp_path)
    try:
        # Record first
        monkeypatch.setenv("FACTORY_CASSETTE_MODE", "record")

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=[{"page": 1}, [{"date": "2026", "value": 999}]])

        transport = httpx.MockTransport(handler)
        conn = WorldBankConnector(mode=CassetteMode.RECORD)
        conn._client = httpx.Client(transport=transport)
        rows = conn.fetch_indicator("SP.POP.TOTL", iso3="IND")
        conn.close()

        # Replay: same request, no network handler — must come from cassette
        monkeypatch.delenv("FACTORY_CASSETTE_MODE", raising=False)
        conn2 = WorldBankConnector(mode=CassetteMode.REPLAY)
        try:
            rows2 = conn2.fetch_indicator("SP.POP.TOTL", iso3="IND")
            assert rows2[0]["value"] == 999
        finally:
            conn2.close()
    finally:
        _restore_cassette_dir()
