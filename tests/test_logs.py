"""INF-03 — structured logs, and the redaction that keeps them safe."""

from __future__ import annotations

import json
import logging
import pathlib

from factory.logs import JsonFormatter, configure, log, redact


def _record(event: str, **fields) -> logging.LogRecord:
    record = logging.LogRecord("factory", logging.INFO, __file__, 1, event, None, None)
    record.fields = fields
    return record


def test_one_line_of_json_per_event() -> None:
    line = JsonFormatter().format(_record("stage.done", episode="ep-01", stage="render"))
    payload = json.loads(line)
    assert payload["event"] == "stage.done"
    assert payload["episode"] == "ep-01"
    assert payload["level"] == "INFO"
    assert line.count("\n") == 0


def test_a_token_never_reaches_the_log() -> None:
    line = JsonFormatter().format(
        _record("auth.refresh", refresh_token="rt-SECRET", access_token="at-SECRET", ok=True)
    )
    assert "SECRET" not in line
    payload = json.loads(line)
    assert payload["refresh_token"] == "***"
    assert payload["access_token"] == "***"


def test_redaction_is_recursive_and_case_insensitive() -> None:
    cleaned = redact({"R2": {"Secret_Access_Key": "abc"}, "SPEND_CAP_USD": 100.0})
    assert cleaned["R2"]["Secret_Access_Key"] == "***"
    assert cleaned["SPEND_CAP_USD"] == 100.0


def test_configure_writes_jsonl_to_the_log_dir(tmp_path: pathlib.Path) -> None:
    logger = configure(log_dir=tmp_path, level="INFO")
    log(logger, "canary.ok", credential="durable")
    for handler in logger.handlers:
        handler.flush()
    written = (tmp_path / "factory.jsonl").read_text(encoding="utf-8").strip()
    assert json.loads(written)["event"] == "canary.ok"
    assert written.startswith("{")
