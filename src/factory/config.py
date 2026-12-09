"""Typed settings, loaded strictly, failing loudly.

Two rules from the design, made mechanical:

* secrets come from ``.env`` or the process environment and nowhere else
  (``A7``: the token lives on the control plane, never in an image or a repo);
* a missing or malformed variable fails at startup **naming the variable**, not
  at 03:00 inside a retry loop.

The environment wins over ``.env`` so a container or CI job can override without
editing a file.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

DOTENV = Path(".env")


class ConfigError(RuntimeError):
    """One or more settings are missing or malformed.

    ``problems`` names each variable and what was wrong with it, because the
    point of the check is that a human can fix it from the message alone.
    """

    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


@dataclass(frozen=True)
class Spec:
    env: str
    kind: type
    required: bool
    help: str


SPEC: tuple[Spec, ...] = (
    Spec("HETZNER_HOST", str, True, "the control plane's hostname"),
    Spec("R2_ACCOUNT_ID", str, True, "Cloudflare R2 account id"),
    Spec("R2_BUCKET", str, True, "the bucket that holds masters and snapshots"),
    Spec("R2_ACCESS_KEY_ID", str, True, "R2 access key"),
    Spec("R2_SECRET_ACCESS_KEY", str, True, "R2 secret"),
    Spec("LLM_PROVIDER", str, True, "the adapter name, never a model id (D-07)"),
    Spec("LLM_API_KEY", str, True, "the model provider key"),
    Spec("GOOGLE_CLIENT_ID", str, True, "OAuth client id (D-22: Personal-mode project)"),
    Spec("GOOGLE_CLIENT_SECRET", str, True, "OAuth client secret"),
    Spec("GOOGLE_TOKEN_PATH", str, False, "where the refresh token is stored"),
    Spec("CONTROL_PLANE_TIMEZONE", str, False, "must be UTC (A9)"),
    Spec("TELEGRAM_BOT_TOKEN", str, False, "alert channel"),
    Spec("TELEGRAM_CHAT_ID", str, False, "alert channel"),
    Spec("SPEND_CAP_USD", float, False, "hard spend cap (INF-08)"),
    Spec("RESERVATION_CAP_USD", float, False, "the reserve ceiling inside the envelope (R21)"),
    Spec("DAILY_CAP_USD", float, False, "per-UTC-day spend cap; defaults to the monthly cap / 30"),
    Spec("BUDGET_WARN_AT", float, False, "fraction of a cap that fires the warning alert"),
    Spec("OPERATOR_MINUTE_USD", float, False, "the price of one review minute (INF-08)"),
    Spec("BUDGET_LEDGER_PATH", str, False, "the SQLite ledger every hold is written to"),
    Spec("TELEMETRY_DB_PATH", str, False, "the SQLite store of daily costs by category (INF-05)"),
    Spec("TELEMETRY_ALERT_USD", float, False, "daily per-category spend that fires the alert (INF-05)"),
    Spec("ARTIFACT_STORE_PATH", str, False, "the content-addressed artifact store root (INF-07)"),
    Spec("ARCHIVE_LOCAL_PATH", str, False, "the local archive the sync writes to (INF-04)"),
    Spec("SCRATCH_PATH", str, False, "the scratch cache the prune policy cleans (INF-04)"),
    Spec("SCRATCH_RETENTION_DAYS", float, False, "days a scratch file may stay (INF-04)"),
    Spec("LLM_MONTHLY_UNIT_COST_USD", float, False, "per-episode cost, not an allowance (R21)"),
    Spec("LOG_LEVEL", str, False, "DEBUG/INFO/WARNING/ERROR"),
)

RESERVATION_CEILING_USD = 65.0  # R21: what may be committed monthly, inside the envelope

DEFAULTS: dict[str, Any] = {
    "GOOGLE_TOKEN_PATH": "secrets/youtube-token.json",
    "CONTROL_PLANE_TIMEZONE": "UTC",
    "SPEND_CAP_USD": 100.0,
    "DAILY_CAP_DIVISOR": 30,
    "BUDGET_WARN_AT": 0.80,
    "OPERATOR_MINUTE_USD": 0.50,
    "BUDGET_LEDGER_PATH": "data/budget.sqlite3",
    "TELEMETRY_DB_PATH": "data/telemetry.sqlite3",
    "TELEMETRY_ALERT_USD": 1.0,
    "ARTIFACT_STORE_PATH": "data/artifacts",
    "ARCHIVE_LOCAL_PATH": "data/archive",
    "SCRATCH_PATH": "data/scratch",
    "SCRATCH_RETENTION_DAYS": 7.0,
    "LLM_MONTHLY_UNIT_COST_USD": 0.30,
    "LOG_LEVEL": "INFO",
}


class Settings(BaseModel):
    """The validated configuration. Frozen: settings do not change mid-run."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    hetzner_host: str
    r2_account_id: str
    r2_bucket: str
    r2_access_key_id: str
    r2_secret_access_key: str
    llm_provider: str
    llm_api_key: str
    google_client_id: str
    google_client_secret: str
    google_token_path: Path
    control_plane_timezone: str
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    spend_cap_usd: float
    reservation_cap_usd: float
    daily_cap_usd: float
    budget_warn_at: float
    operator_minute_usd: float
    budget_ledger_path: Path
    telemetry_db_path: Path
    telemetry_alert_usd: float
    artifact_store_path: Path
    archive_local_path: Path
    scratch_path: Path
    scratch_retention_days: int
    llm_monthly_unit_cost_usd: float
    log_level: str

    @field_validator("control_plane_timezone")
    @classmethod
    def _utc_only(cls, v: str) -> str:
        if v.upper() != "UTC":
            raise ValueError("must be UTC — A9 pins every clock to it")
        return "UTC"

    @field_validator("reservation_cap_usd")
    @classmethod
    def _reservation_inside_envelope(cls, v: float, info) -> float:
        cap = info.data.get("spend_cap_usd")
        if cap is not None and v > cap:
            raise ValueError(
                f"must not exceed SPEND_CAP_USD ({cap}): the reservation ceiling lives "
                "inside the envelope, it cannot raise it (R21)"
            )
        return v

    @field_validator("daily_cap_usd")
    @classmethod
    def _daily_inside_envelope(cls, v: float, info) -> float:
        cap = info.data.get("spend_cap_usd")
        if cap is not None and v > cap:
            raise ValueError(f"must not exceed SPEND_CAP_USD ({cap})")
        return v

    @field_validator("budget_warn_at")
    @classmethod
    def _warn_fraction(cls, v: float) -> float:
        if not 0.0 < v <= 1.0:
            raise ValueError("must be a fraction in (0, 1]")
        return v

    @field_validator("telemetry_alert_usd")
    @classmethod
    def _alert_line_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("must be a positive number of dollars")
        return v

    @field_validator("scratch_retention_days")
    @classmethod
    def _retention_window(cls, v: int) -> int:
        if v < 0:
            raise ValueError("must be zero or more days")
        return v

    @field_validator("log_level")
    @classmethod
    def _level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR"}
        if v.upper() not in allowed:
            raise ValueError(f"must be one of {sorted(allowed)}")
        return v.upper()


def parse_dotenv(text: str) -> dict[str, str]:
    """Minimal ``.env`` reader: KEY=VALUE, ``#`` comments, optional quotes."""
    out: dict[str, str] = {}
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = line.split(" #", 1)[0].strip()
        if "=" not in line:
            raise ConfigError([f".env line {lineno}: expected KEY=VALUE"])
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or not key.replace("_", "").isalnum():
            raise ConfigError([f".env line {lineno}: {key!r} is not a variable name"])
        out[key] = value.strip().strip('"').strip("'")
    return out


def load_settings(
    environ: dict[str, str] | None = None,
    dotenv_path: Path | None = None,
) -> Settings:
    """Load and validate. Raises :class:`ConfigError` naming every bad variable."""
    env = dict(os.environ if environ is None else environ)
    path = DOTENV if dotenv_path is None else dotenv_path
    if path.exists():
        file_values = parse_dotenv(path.read_text(encoding="utf-8"))
        merged = {**file_values, **env}  # the environment wins
    else:
        merged = env

    problems: list[str] = []
    values: dict[str, Any] = {}
    for spec in SPEC:
        raw = merged.get(spec.env)
        if raw is None or raw == "":
            if spec.required:
                problems.append(f"{spec.env} is required ({spec.help})")
            else:
                values[spec.env] = DEFAULTS.get(spec.env)
            continue
        if spec.kind is float:
            try:
                values[spec.env] = float(raw)
            except ValueError:
                problems.append(f"{spec.env} must be a number, got {raw!r} ({spec.help})")
        else:
            values[spec.env] = raw

    if problems:
        raise ConfigError(problems)

    # Two caps are not in DEFAULTS because their defaults are derived, not fixed.
    # RESERVATION_CAP_USD defaults to the R21 ceiling, clamped to the envelope: a
    # smaller envelope must not require editing a second variable, and an explicit
    # value above the envelope is still an error (it cannot raise the cap).
    if values.get("RESERVATION_CAP_USD") is None:
        monthly = values["SPEND_CAP_USD"]
        values["RESERVATION_CAP_USD"] = (
            min(RESERVATION_CEILING_USD, monthly) if monthly is not None else RESERVATION_CEILING_USD
        )
    # DAILY_CAP_USD: the monthly envelope spread evenly over a 30-day month.
    if values.get("DAILY_CAP_USD") is None:
        monthly = values["SPEND_CAP_USD"]
        values["DAILY_CAP_USD"] = (
            monthly / DEFAULTS["DAILY_CAP_DIVISOR"] if monthly is not None else None
        )

    try:
        settings = Settings(
            hetzner_host=values["HETZNER_HOST"],
            r2_account_id=values["R2_ACCOUNT_ID"],
            r2_bucket=values["R2_BUCKET"],
            r2_access_key_id=values["R2_ACCESS_KEY_ID"],
            r2_secret_access_key=values["R2_SECRET_ACCESS_KEY"],
            llm_provider=values["LLM_PROVIDER"],
            llm_api_key=values["LLM_API_KEY"],
            google_client_id=values["GOOGLE_CLIENT_ID"],
            google_client_secret=values["GOOGLE_CLIENT_SECRET"],
            google_token_path=Path(values["GOOGLE_TOKEN_PATH"]),
            control_plane_timezone=values["CONTROL_PLANE_TIMEZONE"],
            telegram_bot_token=values.get("TELEGRAM_BOT_TOKEN"),
            telegram_chat_id=values.get("TELEGRAM_CHAT_ID"),
            spend_cap_usd=values["SPEND_CAP_USD"],
            reservation_cap_usd=values["RESERVATION_CAP_USD"],
            daily_cap_usd=values["DAILY_CAP_USD"],
            budget_warn_at=values["BUDGET_WARN_AT"],
            operator_minute_usd=values["OPERATOR_MINUTE_USD"],
            budget_ledger_path=Path(values["BUDGET_LEDGER_PATH"]),
            telemetry_db_path=Path(values["TELEMETRY_DB_PATH"]),
            telemetry_alert_usd=values["TELEMETRY_ALERT_USD"],
            artifact_store_path=Path(values["ARTIFACT_STORE_PATH"]),
            archive_local_path=Path(values["ARCHIVE_LOCAL_PATH"]),
            scratch_path=Path(values["SCRATCH_PATH"]),
            scratch_retention_days=int(values["SCRATCH_RETENTION_DAYS"]),
            llm_monthly_unit_cost_usd=values["LLM_MONTHLY_UNIT_COST_USD"],
            log_level=values["LOG_LEVEL"],
        )
    except ValidationError as exc:
        # Re-base pydantic's message onto the variable name, the whole point of
        # this loader: "RESERVATION_CAP_USD must not exceed SPEND_CAP_USD (100)".
        raise ConfigError(_name_problems(exc)) from exc
    return settings


def _name_problems(exc: ValidationError) -> list[str]:
    """Turn a pydantic error into ``VARIABLE ...`` lines a human can act on."""
    by_field = {spec.env.lower(): spec for spec in SPEC}
    problems: list[str] = []
    for error in exc.errors():
        field = str(error["loc"][0]) if error.get("loc") else "settings"
        spec = by_field.get(field)
        name = spec.env if spec else field.upper()
        message = error["msg"].removeprefix("Value error, ")
        problems.append(f"{name} is invalid: {message}")
    return problems


def check_settings(loader: Callable[..., Settings] = load_settings) -> Settings:
    """The startup assertion: load or die, with the reason."""
    return loader()
