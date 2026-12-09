"""INF-03 — `factory doctor`: the startup check a cron job can run."""

from __future__ import annotations

import json
import pathlib

from factory.credentials import Tokens, TokenStore, assert_durable
from factory.interfaces.cli import EXIT_CONFIG, EXIT_CREDENTIAL, EXIT_OK, doctor, main

ENV = {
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


def test_missing_settings_exit_2_and_name_the_variable() -> None:
    env = dict(ENV)
    del env["R2_BUCKET"]
    code, report = doctor(env=env)
    assert code == EXIT_CONFIG
    assert report["ok"] is False
    assert any("R2_BUCKET" in p for p in report["problems"])


def test_absent_credential_exits_3_without_leaking_anything(tmp_path: pathlib.Path) -> None:
    env = dict(ENV, GOOGLE_TOKEN_PATH=str(tmp_path / "tok.json"))
    code, report = doctor(env=env)
    assert code == EXIT_CREDENTIAL
    assert report["credential"] == "missing"
    assert "rt-" not in json.dumps(report)


def test_a_durable_credential_is_ok(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "tok.json"
    store = TokenStore(path)
    store.save(assert_durable({"access_token": "at", "expires_in": 3599, "refresh_token": "rt"}))
    # the path is derived from settings, so point the settings at it
    env = dict(ENV, GOOGLE_TOKEN_PATH=str(path))
    code, report = doctor(env=env)
    assert code == EXIT_OK, report
    assert report["credential"] == "durable"
    assert "rt" not in json.dumps(report).replace(str(path), "")


def test_a_seven_day_token_is_reported_as_such(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "tok.json"
    TokenStore(path).save(
        Tokens(refresh_token="rt", refresh_expires_at=assert_durable({"refresh_token": "x"}).minted_at)
    )
    code, report = doctor(env=dict(ENV, GOOGLE_TOKEN_PATH=str(path)))
    assert code == EXIT_CREDENTIAL
    assert report["credential"] == "seven-day-clock"


def test_unknown_command_is_refused() -> None:
    assert main(["nope"]) == EXIT_CONFIG


def test_render_episode_passes_every_gate_on_the_contract_fixtures(tmp_path: pathlib.Path) -> None:
    from factory.interfaces.cli import render_episode

    code, report = render_episode(output_dir=str(tmp_path))
    assert code == EXIT_OK, report
    assert report["ok"] is True
    stages = report["stages"]
    assert set(stages) == {
        "script",
        "fact_audit",
        "retention_pacing",
        "thumbnails",
        "policy_gate",
    }
    assert stages["script"]["word_count"] > 0
    assert stages["script"]["model"]
    assert stages["fact_audit"]["ok"] is True
    assert stages["retention_pacing"]["passed"] is True
    assert stages["policy_gate"]["passed"] is True
    assert len(stages["thumbnails"]["variants"]) == 3
    assert (tmp_path / "episode_report.json").is_file()


def test_budget_report_shows_caps_and_spend(tmp_path: pathlib.Path) -> None:
    from factory.interfaces.cli import budget_report

    env = dict(ENV, BUDGET_LEDGER_PATH=str(tmp_path / "ledger.sqlite3"))
    code, report = budget_report(env=env)
    assert code == EXIT_OK
    assert report["spent"]["day_usd"] == 0.0
    assert report["caps"]["monthly_usd"] == 100.0


def test_budget_report_refuses_a_cap_set_that_breaks_r21(tmp_path: pathlib.Path) -> None:
    from factory.interfaces.cli import budget_report

    env = dict(ENV, SPEND_CAP_USD="5", RESERVATION_CAP_USD="65",
               BUDGET_LEDGER_PATH=str(tmp_path / "ledger.sqlite3"))
    code, report = budget_report(env=env)
    assert code == EXIT_CONFIG
    assert any("RESERVATION_CAP_USD" in p for p in report["problems"])


def test_telemetry_report_shows_todays_costs_by_category(tmp_path: pathlib.Path) -> None:
    from factory.interfaces.cli import telemetry_report

    env = dict(ENV, TELEMETRY_DB_PATH=str(tmp_path / "telemetry.sqlite3"))
    code, report = telemetry_report(env=env)
    assert code == EXIT_OK
    assert report["daily_total_usd"] == 0.0
    assert report["daily_usd"]["gpu"] == 0.0
    assert report["alert_usd"] == 1.0


def test_telemetry_report_names_a_bad_alert_line(tmp_path: pathlib.Path) -> None:
    from factory.interfaces.cli import telemetry_report

    env = dict(ENV, TELEMETRY_ALERT_USD="0",
               TELEMETRY_DB_PATH=str(tmp_path / "telemetry.sqlite3"))
    code, report = telemetry_report(env=env)
    assert code == EXIT_CONFIG
    assert any("TELEMETRY_ALERT_USD" in p for p in report["problems"])


def test_archive_sync_then_prune_scratch_through_the_cli(tmp_path: pathlib.Path) -> None:
    from factory.app.store import ArtifactStore
    from factory.interfaces.cli import archive_sync, prune_scratch

    env = dict(
        ENV,
        ARTIFACT_STORE_PATH=str(tmp_path / "artifacts"),
        ARCHIVE_LOCAL_PATH=str(tmp_path / "archive"),
        SCRATCH_PATH=str(tmp_path / "scratch"),
    )
    ArtifactStore(tmp_path / "artifacts").put(b"report", "reports")
    (tmp_path / "scratch").mkdir()

    code, report = archive_sync(env=env)
    assert code == EXIT_OK, report
    assert report["uploaded"] == 1
    assert (tmp_path / "archive" / str(report["files"][0]["key"])).is_file()

    code, report = prune_scratch(env=env, apply=True)
    assert code == EXIT_OK, report
    assert report["dry_run"] is False


def test_archive_sync_names_a_missing_snapshot(tmp_path: pathlib.Path) -> None:
    from factory.interfaces.cli import EXIT_FAIL, archive_sync

    env = dict(ENV, ARCHIVE_LOCAL_PATH=str(tmp_path / "archive"))
    code, report = archive_sync(snapshot_paths=[str(tmp_path / "gone.json")], env=env)
    assert code == EXIT_FAIL
    assert "does not exist" in str(report["error"])
