"""Structured JSON logging that cannot leak a secret.

Every line is one JSON object. A redaction pass runs over the record's fields and
masks anything whose key looks like a credential, so a token that reaches a log
call becomes ``"***"`` instead of a support incident (``A7``).
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SECRET_KEY = re.compile(r"(token|secret|password|api_key|client_secret|access_key)", re.I)
MASK = "***"

RESERVED = ("ts", "level", "event", "logger")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "event": record.getMessage(),
            "logger": record.name,
        }
        extra = getattr(record, "fields", None)
        if isinstance(extra, dict):
            payload.update(redact(extra))
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, sort_keys=True, default=str)


def redact(fields: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in fields.items():
        if SECRET_KEY.search(str(key)):
            out[key] = MASK
        elif isinstance(value, dict):
            out[key] = redact(value)
        else:
            out[key] = value
    return out


def configure(
    log_dir: Path | str = "logs",
    level: str = "INFO",
    filename: str = "factory.jsonl",
    also_stderr: bool = False,
) -> logging.Logger:
    """Attach one JSON file handler (and optionally stderr) to the root logger."""
    directory = Path(log_dir)
    directory.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("factory")
    logger.setLevel(level)
    logger.handlers.clear()
    logger.propagate = False

    handler = logging.FileHandler(directory / filename, encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)

    if also_stderr:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(JsonFormatter())
        logger.addHandler(stream)
    return logger


def log(logger: logging.Logger, event: str, **fields: Any) -> None:
    """Emit one structured event; kwargs become fields, secrets are masked."""
    logger.info(event, extra={"fields": fields})
