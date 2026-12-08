"""INF-05 — provider spend and total operating-cost telemetry.

``INF-08`` (``factory.app.budget``) is the *gate*: it refuses work that would
breach a cap. This module is the *ledger behind the gate*: every dollar the
factory spends, classified by where it went — **source, LLM, GPU, storage,
transfer** (plus operator time) — so the daily picture exists before anyone
asks for it.

Two rules give it shape:

* recording is append-only and unconditional. A cost that already happened is
  written down even when it overran an estimate, because refusing to record
  spent money is how budgets lie (the same one-sided settlement as
  ``budget.settle``);
* an alert fires **once per day per category** when that category's daily total
  crosses the configured line — never once per stage, which would be a
  notification per cron tick and would be ignored within a week.

The store is a SQLite file, not memory: a restart must not forget what today
already cost, and a month-end question ("what did GPU cost in November?") must
be answerable from the file alone.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Callable

from ..contracts.cost import CostEvent

EPSILON = 1e-9
USD_PLACES = 6

SCHEMA = """
CREATE TABLE IF NOT EXISTS cost_events (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category    TEXT    NOT NULL,
    usd         REAL    NOT NULL,
    episode_id  TEXT    NOT NULL DEFAULT '',
    detail      TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL,
    day         TEXT    NOT NULL,
    month       TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS cost_events_day ON cost_events (day);
CREATE INDEX IF NOT EXISTS cost_events_month ON cost_events (month);
CREATE INDEX IF NOT EXISTS cost_events_category ON cost_events (category);

CREATE TABLE IF NOT EXISTS alert_sent (
    key     TEXT PRIMARY KEY,
    sent_at TEXT NOT NULL
);
"""

Notifier = Callable[[str], None]
Clock = Callable[[], datetime]


class TelemetryError(RuntimeError):
    """A cost record was refused (unknown category, negative amount)."""


class Category(str, Enum):
    """Where the money went. The first five are the INF-05 acceptance list."""

    SOURCE = "source"
    LLM = "llm"
    GPU = "gpu"
    STORAGE = "storage"
    TRANSFER = "transfer"
    OPERATOR = "operator"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Telemetry:
    """Append-only cost records plus the once-a-day-per-category alert."""

    def __init__(
        self,
        path: Path | str,
        alert_usd: float = 1.0,
        notify: Notifier | None = None,
        clock: Clock = _utc_now,
        journal: object | None = None,
    ) -> None:
        if alert_usd <= 0:
            raise TelemetryError("the alert line must be a positive amount of dollars")
        self._path = Path(path)
        self._alert_usd = float(alert_usd)
        self._notify = notify or (lambda message: None)
        self._clock = clock
        self._journal = journal
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    # ---- plumbing ------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    @property
    def path(self) -> Path:
        return self._path

    @property
    def alert_usd(self) -> float:
        return self._alert_usd

    def _periods(self) -> tuple[str, str]:
        now = self._clock().astimezone(timezone.utc)
        return now.date().isoformat(), now.strftime("%Y-%m")

    def _event(self, event: str, **fields) -> None:
        if self._journal is not None:
            try:
                from ..logs import log

                log(self._journal, event, **fields)  # type: ignore[arg-type]
            except Exception:  # telemetry must never break the money path
                pass

    @staticmethod
    def _category(category: Category | str) -> Category:
        try:
            return Category(category)
        except ValueError:
            known = ", ".join(c.value for c in Category)
            raise TelemetryError(f"unknown cost category {category!r}; known: {known}") from None

    # ---- writing -------------------------------------------------------
    def record(
        self,
        category: Category | str,
        usd: float,
        *,
        episode_id: str = "",
        detail: str = "",
    ) -> float:
        """Write one cost down and return the category's new daily total.

        Unconditional: a cost that happened is recorded even if it is large.
        The alert is the response to a large cost, not a refusal to record it.
        """
        cat = self._category(category)
        if usd < 0:
            raise TelemetryError(f"a cost cannot be negative (${usd}); refunds are out of scope")
        day, month = self._periods()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO cost_events (category, usd, episode_id, detail, created_at, day, month) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (cat.value, round(float(usd), USD_PLACES), episode_id, detail,
                 self._clock().isoformat(), day, month),
            )
            total = self._daily_total(conn, cat.value, day)
            if total > self._alert_usd + EPSILON:
                self._alert_once(
                    conn,
                    f"telemetry:{cat.value}:{day}",
                    f"[TELEMETRY] {cat.value} spend ${total:.2f} today exceeds the "
                    f"${self._alert_usd:.2f} alert line",
                )
            conn.execute("COMMIT")
        self._event("telemetry.record", category=cat.value, usd=usd,
                    episode_id=episode_id, day=day)
        return total

    def record_cost_event(self, event: CostEvent, category: Category | str) -> float:
        """Bridge from a settled :class:`CostEvent` (``budget.settle``) to telemetry."""
        return self.record(
            category,
            event.actual_usd,
            episode_id=event.episode_id,
            detail=f"{event.stage}/{event.provider}",
        )

    def _alert_once(self, conn: sqlite3.Connection, key: str, message: str) -> bool:
        try:
            conn.execute(
                "INSERT INTO alert_sent (key, sent_at) VALUES (?, ?)",
                (key, self._clock().isoformat()),
            )
        except sqlite3.IntegrityError:
            return False
        self._notify(message)
        self._event("telemetry.alert", key=key, message=message)
        return True

    # ---- reading -------------------------------------------------------
    @staticmethod
    def _daily_total(conn: sqlite3.Connection, category: str, day: str) -> float:
        row = conn.execute(
            "SELECT COALESCE(SUM(usd), 0.0) AS total FROM cost_events "
            "WHERE category = ? AND day = ?",
            (category, day),
        )
        return round(float(row.fetchone()["total"]), USD_PLACES)

    def daily(self, day: str | None = None) -> dict[str, float]:
        """Per-category totals for one day; every category is present."""
        today, _ = self._periods()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, COALESCE(SUM(usd), 0.0) AS total FROM cost_events "
                "WHERE day = ? GROUP BY category",
                (day or today,),
            ).fetchall()
        totals = {c.value: 0.0 for c in Category}
        for row in rows:
            totals[row["category"]] = round(float(row["total"]), USD_PLACES)
        return totals

    def monthly(self, month: str | None = None) -> dict[str, float]:
        """Per-category totals for one month; every category is present."""
        _, this_month = self._periods()
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT category, COALESCE(SUM(usd), 0.0) AS total FROM cost_events "
                "WHERE month = ? GROUP BY category",
                (month or this_month,),
            ).fetchall()
        totals = {c.value: 0.0 for c in Category}
        for row in rows:
            totals[row["category"]] = round(float(row["total"]), USD_PLACES)
        return totals

    def total(self, *, day: str | None = None, month: str | None = None,
              category: Category | str | None = None) -> float:
        """One number: everything, or one category, for a day or a month."""
        today, this_month = self._periods()
        if month is not None:
            clause, param = "month = ?", month
        else:
            clause, param = "day = ?", day or today
        sql = f"SELECT COALESCE(SUM(usd), 0.0) AS total FROM cost_events WHERE {clause}"
        params: list[object] = [param]
        if category is not None:
            sql += " AND category = ?"
            params.append(self._category(category).value)
        with self._connect() as conn:
            row = conn.execute(sql, params)
            return round(float(row.fetchone()["total"]), USD_PLACES)

    def summary(self) -> dict[str, object]:
        """The daily picture a cron job or a dashboard asks for."""
        day, month = self._periods()
        daily = self.daily(day=day)
        monthly = self.monthly(month=month)
        return {
            "day": day,
            "month": month,
            "alert_usd": self._alert_usd,
            "daily_usd": daily,
            "daily_total_usd": round(sum(daily.values()), USD_PLACES),
            "monthly_usd": monthly,
            "monthly_total_usd": round(sum(monthly.values()), USD_PLACES),
        }
