"""INF-03 — settings load strictly and fail by naming the variable."""

from __future__ import annotations

import pathlib

import pytest

from factory.config import ConfigError, Settings, load_settings, parse_dotenv

BASE = {
    "HETZNER_HOST": "control.example.net",
    "R2_ACCOUNT_ID": "acct",
    "R2_BUCKET": "factory-archive",
    "R2_ACCESS_KEY_ID": "id",
    "R2_SECRET_ACCESS_KEY": "secret",
    "LLM_PROVIDER": "front-tier",
    "LLM_API_KEY": "key",
    "GOOGLE_CLIENT_ID": "cid",
    "GOOGLE_CLIENT_SECRET": "csecret",
}


def test_minimal_environment_loads_with_defaults() -> None:
    settings = load_settings(environ=BASE)
    assert isinstance(settings, Settings)
    assert settings.control_plane_timezone == "UTC"
    assert settings.llm_monthly_unit_cost_usd == pytest.approx(0.30)
    assert str(settings.google_token_path) == "secrets/youtube-token.json"


def test_missing_variables_are_named_one_by_one() -> None:
    env = dict(BASE)
    del env["R2_BUCKET"], env["LLM_API_KEY"]
    with pytest.raises(ConfigError) as exc:
        load_settings(environ=env)
    assert "R2_BUCKET is required" in str(exc.value)
    assert "LLM_API_KEY is required" in str(exc.value)
    assert len(exc.value.problems) == 2


def test_malformed_number_names_the_variable() -> None:
    env = dict(BASE, SPEND_CAP_USD="a hundred")
    with pytest.raises(ConfigError) as exc:
        load_settings(environ=env)
    assert "SPEND_CAP_USD must be a number" in str(exc.value)


def test_non_utc_clock_is_refused() -> None:
    env = dict(BASE, CONTROL_PLANE_TIMEZONE="Asia/Kolkata")
    with pytest.raises(ConfigError, match="UTC"):
        load_settings(environ=env)


def test_environment_beats_dotenv(tmp_path: pathlib.Path) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text("R2_BUCKET=from-file\nSPEND_CAP_USD=10\n", encoding="utf-8")
    settings = load_settings(environ=dict(BASE, R2_BUCKET="from-env"), dotenv_path=dotenv)
    assert settings.r2_bucket == "from-env"
    assert settings.spend_cap_usd == pytest.approx(10.0)


def test_the_reservation_ceiling_clamps_to_a_small_envelope() -> None:
    settings = load_settings(environ=dict(BASE, SPEND_CAP_USD="10"))
    assert settings.reservation_cap_usd == pytest.approx(10.0)
    assert settings.daily_cap_usd == pytest.approx(10 / 30, rel=1e-6)


def test_the_reservation_ceiling_defaults_to_the_r21_number() -> None:
    settings = load_settings(environ=BASE)
    assert settings.spend_cap_usd == pytest.approx(100.0)
    assert settings.reservation_cap_usd == pytest.approx(65.0)


def test_a_reservation_ceiling_above_the_envelope_is_refused_by_name() -> None:
    env = dict(BASE, SPEND_CAP_USD="20", RESERVATION_CAP_USD="40")
    with pytest.raises(ConfigError) as exc:
        load_settings(environ=env)
    assert "RESERVATION_CAP_USD" in str(exc.value)
    assert "R21" in str(exc.value)


def test_a_warning_fraction_outside_zero_to_one_is_refused_by_name() -> None:
    with pytest.raises(ConfigError) as exc:
        load_settings(environ=dict(BASE, BUDGET_WARN_AT="1.5"))
    assert "BUDGET_WARN_AT" in str(exc.value)


def test_dotenv_parser_handles_comments_and_quotes() -> None:
    parsed = parse_dotenv(
        "# comment\n\nA=1\nB=\"two\"  # trailing\nC='three'\n"
    )
    assert parsed == {"A": "1", "B": "two", "C": "three"}


def test_dotenv_parser_rejects_a_malformed_line() -> None:
    with pytest.raises(ConfigError, match="line 1"):
        parse_dotenv("NOT_A_ASSIGNMENT\n")


def test_settings_are_frozen() -> None:
    settings = load_settings(environ=BASE)
    with pytest.raises(Exception):
        settings.spend_cap_usd = 1.0  # type: ignore[misc]
