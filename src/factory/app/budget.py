"""INF-08 — the money gate: reserve before spending, refuse to overdraw.

``IMPLEMENTATION_READINESS.md`` §7.1, made mechanical. The rule that gives this
module its shape is the order of operations: **estimate, reserve, then start**.
Nothing expensive may begin unless a hold has already been written to the ledger,
so a GPU that dies mid-render still cannot have spent money nobody accounted for.

Three things are load-bearing:

* the ledger is a file, not memory — a restart does not forget today's holds;
* a reservation that would breach the **day** or the **month** is refused, and a
  day breach is **not** covered out of the month's slack (``SYSTEM_DESIGN.md``
  §"budget reservation fails": never borrow from tomorrow's cap silently);
* caps arrive from :class:`factory.config.Settings`, which comes from ``.env``.
  There is no method on :class:`Budget` that changes one, so an agent driving the
  orchestrator cannot raise its own ceiling (``INF-08`` acceptance criterion).

Settlement is one-sided on purpose: a completed charge is recorded even when it
overruns the estimate, because refusing to write down money already spent is how
budgets lie. An overrun alerts instead of raising.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable, NoReturn, Sequence

from ..contracts.cost import Charge, CostEvent

EPSILON = 1e-9
USD_PLACES = 6

SCHEMA = """
CREATE TABLE IF NOT EXISTS ledger (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    reservation_id TEXT    NOT NULL,
    kind           TEXT    NOT NULL CHECK (kind IN ('reserve', 'settle', 'release')),
    usd            REAL    NOT NULL,
    episode_id     TEXT    NOT NULL,
    stage          TEXT    NOT NULL,
    provider       TEXT    NOT NULL,
    created_at     TEXT    NOT NULL,
    day            TEXT    NOT NULL,
    month          TEXT    NOT NULL,
    detail         TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ledger_day ON ledger (day);
CREATE INDEX IF NOT EXISTS ledger_month ON ledger (month);
CREATE INDEX IF NOT EXISTS ledger_reservation ON ledger (reservation_id);

CREATE TABLE IF NOT EXISTS alert_sent (
    key     TEXT PRIMARY KEY,
    sent_at TEXT NOT NULL
);
"""

Notifier = Callable[[str], None]
Clock = Callable[[], datetime]


class BudgetError(RuntimeError):
    """Base class for a refused reservation."""


class BudgetExceeded(BudgetError):
    """The spend would breach a cap. Carries the numbers needed to act."""

    def __init__(self, *, period: str, cap_usd: float, spent_usd: float, needed_usd: float) -> None:
        self.period = period
        self.cap_usd = cap_usd
        self.spent_usd = spent_usd
        self.needed_usd = needed_usd
        self.remaining_usd = round(cap_usd - spent_usd, USD_PLACES)
        super().__init__(
            f"needs ${needed_usd:.4f} but the {period} cap ${cap_usd:.2f} has "
            f"${self.remaining_usd:.4f} left (${spent_usd:.4f} committed); "
            "the stage may not start (INF-08)"
        )


class Overrun(BudgetError):
    """A settled charge exceeded its reservation by more than the tolerance."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Caps:
    """Immutable ceilings. Built from settings, never adjusted at runtime."""

    monthly_usd: float          # the envelope (R21)
    daily_usd: float            # the day's share
    reservation_usd: float      # what may be committed per month
    warn_at: float = 0.80       # fraction of a cap that fires the warning

    def __post_init__(self) -> None:
        for name in ("monthly_usd", "daily_usd", "reservation_usd"):
            if getattr(self, name) <= 0:
                raise BudgetError(f"Caps.{name} must be positive")
        if self.reservation_usd > self.monthly_usd + EPSILON:
            raise BudgetError(
                f"the reservation ceiling (${self.reservation_usd:.2f}) cannot exceed the "
                f"envelope (${self.monthly_usd:.2f}) — R21"
            )
        if self.daily_usd > self.monthly_usd + EPSILON:
            raise BudgetError("the daily cap cannot exceed the monthly envelope")
        if not 0.0 < self.warn_at <= 1.0:
            raise BudgetError("Caps.warn_at must be a fraction in (0, 1]")

    @classmethod
    def from_settings(cls, settings) -> "Caps":
        """The only production constructor: caps come from ``.env``."""
        return cls(
            monthly_usd=float(settings.spend_cap_usd),
            daily_usd=float(settings.daily_cap_usd),
            reservation_usd=float(settings.reservation_cap_usd),
            warn_at=float(settings.budget_warn_at),
        )


@dataclass(frozen=True)
class Preset:
    """A cheaper way to do the same stage, priced up front."""

    name: str
    usd: float


@dataclass(frozen=True)
class Reservation:
    """A written hold. ``estimate_usd`` is what will be charged against the cap."""

    id: str
    episode_id: str
    stage: str
    provider: str
    estimate_usd: float
    requested_usd: float
    preset: str
    downgraded_from: str | None = None

    @property
    def downgraded(self) -> bool:
        return self.downgraded_from is not None

    def to_json(self) -> dict[str, object]:
        return {
            "reservation_id": self.id,
            "episode_id": self.episode_id,
            "stage": self.stage,
            "provider": self.provider,
            "estimate_usd": self.estimate_usd,
            "requested_usd": self.requested_usd,
            "preset": self.preset,
            "downgraded_from": self.downgraded_from,
        }


class Budget:
    """A SQLite ledger plus the rules that read it."""

    def __init__(
        self,
        path: Path | str,
        caps: Caps,
        notify: Notifier | None = None,
        clock: Clock = _utc_now,
        operator_minute_usd: float = 0.0,
        journal: object | None = None,
    ) -> None:
        self._path = Path(path)
        self._caps = caps
        self._notify = notify or (lambda message: None)
        self._clock = clock
        self._operator_minute_usd = operator_minute_usd
        self._journal = journal
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(SCHEMA)

    # ---- plumbing ------------------------------------------------------
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    @property
    def caps(self) -> Caps:
        """Read-only: there is deliberately no ``set_caps``."""
        return self._caps

    @property
    def path(self) -> Path:
        return self._path

    def _periods(self) -> tuple[str, str]:
        now = self._clock().astimezone(timezone.utc)
        return now.date().isoformat(), now.strftime("%Y-%m")

    def _event(self, event: str, **fields) -> None:
        if self._journal is not None:
            try:
                from ..logs import log

                log(self._journal, event, **fields)  # type: ignore[arg-type]
            except Exception:  # logging must never break the money path
                pass

    def _alert_once(self, conn: sqlite3.Connection, key: str, message: str) -> bool:
        try:
            conn.execute(
                "INSERT INTO alert_sent (key, sent_at) VALUES (?, ?)",
                (key, self._clock().isoformat()),
            )
        except sqlite3.IntegrityError:
            return False
        self._notify(message)
        self._event("budget.alert", key=key, message=message)
        return True

    # ---- reading -------------------------------------------------------
    def spent(self, *, day: str | None = None, month: str | None = None) -> float:
        """Committed money: settled actuals plus holds that have not settled."""
        today, this_month = self._periods()
        if month is not None:
            clause, param = "month = ?", month
        else:
            clause, param = "day = ?", day or today
        with self._connect() as conn:
            row = conn.execute(f"SELECT COALESCE(SUM(usd), 0.0) AS total FROM ledger WHERE {clause}", (param,))
            return round(float(row.fetchone()["total"]), USD_PLACES)

    def remaining(self, *, period: str = "day") -> float:
        """How much may still be reserved in ``period`` (``day`` or ``month``)."""
        if period == "day":
            return round(self._caps.daily_usd - self.spent(), USD_PLACES)
        if period == "month":
            return round(self._caps.monthly_usd - self.spent(month=self._periods()[1]), USD_PLACES)
        if period == "reservation":
            return round(self._caps.reservation_usd - self.spent(month=self._periods()[1]), USD_PLACES)
        raise ValueError(f"unknown period {period!r}")

    def is_open(self, reservation_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM ledger WHERE reservation_id = ? AND kind IN ('settle', 'release')",
                (reservation_id,),
            ).fetchone()
        return row is None

    def _assert_open(self, conn: sqlite3.Connection, reservation_id: str) -> None:
        row = conn.execute(
            "SELECT kind FROM ledger WHERE reservation_id = ? AND kind IN ('settle', 'release')",
            (reservation_id,),
        ).fetchone()
        if row is not None:
            raise BudgetError(
                f"reservation {reservation_id} is already {row['kind']}d: settling twice "
                "would charge the episode twice and release the hold twice"
            )

    def open_reservations(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT DISTINCT reservation_id FROM ledger WHERE kind = 'reserve' "
                "AND reservation_id NOT IN "
                "(SELECT reservation_id FROM ledger WHERE kind IN ('settle', 'release'))"
            ).fetchall()
        return [r["reservation_id"] for r in rows]

    def snapshot(self) -> dict[str, object]:
        day, month = self._periods()
        return {
            "day": day,
            "month": month,
            "caps": {
                "monthly_usd": self._caps.monthly_usd,
                "daily_usd": self._caps.daily_usd,
                "reservation_usd": self._caps.reservation_usd,
                "warn_at": self._caps.warn_at,
            },
            "spent": {"day_usd": self.spent(day=day), "month_usd": self.spent(month=month)},
            "open_reservations": self.open_reservations(),
        }

    # ---- the gate ------------------------------------------------------
    def reserve(
        self,
        estimate_usd: float,
        *,
        episode_id: str,
        stage: str,
        provider: str,
        preset: str = "default",
        alternatives: Sequence[Preset] = (),
    ) -> Reservation:
        """Hold ``estimate_usd`` or refuse. Cheaper presets may be taken instead.

        ``alternatives`` are tried in the order given (typically most expensive
        first); the first that fits wins and the downgrade is recorded on the
        returned reservation and in the ledger.
        """
        if estimate_usd < 0:
            raise ValueError("an estimate cannot be negative")

        chosen, chosen_preset, downgraded_from = self._select(estimate_usd, preset, alternatives)

        day, month = self._periods()
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            if not self._fits(chosen):  # re-check while holding the write lock
                self._raise_exceeded(chosen)
            reservation = self._write_reserve(conn, chosen, estimate_usd, chosen_preset, downgraded_from,
                                              episode_id=episode_id, stage=stage, provider=provider,
                                              day=day, month=month)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

        self._event("budget.reserve", **reservation.to_json())
        if downgraded_from is not None:
            self._event(
                "budget.downgrade",
                episode_id=episode_id,
                stage=stage,
                requested_usd=estimate_usd,
                chosen_usd=chosen,
                downgraded_from=downgraded_from,
                preset=chosen_preset,
            )
        return reservation

    def _select(
        self, estimate_usd: float, preset: str, alternatives: Sequence[Preset]
    ) -> tuple[float, str, str | None]:
        if self._fits(estimate_usd):
            return estimate_usd, preset, None
        for option in alternatives:
            if option.usd >= estimate_usd:
                continue  # a "cheaper" option that is not cheaper
            if self._fits(option.usd):
                return option.usd, option.name, preset
        # Nothing fits: raise with the numbers of the *requested* estimate so the
        # message talks about what the stage actually asked for.
        self._raise_exceeded(estimate_usd)

    def _fits(self, usd: float) -> bool:
        day, month = self._periods()
        day_spent = self.spent(day=day)
        month_spent = self.spent(month=month)
        return (
            day_spent + usd <= self._caps.daily_usd + EPSILON
            and month_spent + usd <= self._caps.monthly_usd + EPSILON
            and month_spent + usd <= self._caps.reservation_usd + EPSILON
        )

    def _raise_exceeded(self, usd: float) -> NoReturn:
        day, month = self._periods()
        day_spent = self.spent(day=day)
        month_spent = self.spent(month=month)
        checks = (
            ("day", self._caps.daily_usd, day_spent),
            ("month", self._caps.monthly_usd, month_spent),
            ("reservation", self._caps.reservation_usd, month_spent),
        )
        for period, cap, spent in checks:
            if spent + usd > cap + EPSILON:
                raise BudgetExceeded(period=period, cap_usd=cap, spent_usd=spent, needed_usd=usd)
        raise BudgetExceeded(period="day", cap_usd=self._caps.daily_usd, spent_usd=day_spent, needed_usd=usd)

    def _write_reserve(
        self,
        conn: sqlite3.Connection,
        chosen: float,
        requested: float,
        preset: str,
        downgraded_from: str | None,
        *,
        episode_id: str,
        stage: str,
        provider: str,
        day: str,
        month: str,
    ) -> Reservation:
        reservation_id = f"rsv-{uuid.uuid4().hex[:12]}"
        conn.execute(
            "INSERT INTO ledger (reservation_id, kind, usd, episode_id, stage, provider, "
            "created_at, day, month, detail) VALUES (?, 'reserve', ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                reservation_id,
                chosen,
                episode_id,
                stage,
                provider,
                self._clock().isoformat(),
                day,
                month,
                json.dumps({"requested_usd": requested, "preset": preset,
                            "downgraded_from": downgraded_from}),
            ),
        )
        return Reservation(
            id=reservation_id,
            episode_id=episode_id,
            stage=stage,
            provider=provider,
            estimate_usd=round(chosen, USD_PLACES),
            requested_usd=round(requested, USD_PLACES),
            preset=preset,
            downgraded_from=downgraded_from,
        )

    # ---- after the fact ------------------------------------------------
    def settle(
        self,
        reservation: Reservation,
        charges: Iterable[Charge],
        *,
        operator_minutes: float = 0.0,
        provider: str | None = None,
    ) -> CostEvent:
        """Write the real cost back. Overruns are recorded and alerted, not refused."""
        charge_list = list(charges)
        if operator_minutes:
            charge_list.append(
                Charge(
                    attempt_no=len(charge_list) + 1,
                    succeeded=True,
                    usd=round(operator_minutes * self._operator_minute_usd, USD_PLACES),
                    resource_minutes=operator_minutes,
                )
            )
        if not charge_list:
            raise ValueError("a settlement needs at least one charge")

        event = CostEvent(
            episode_id=reservation.episode_id,
            stage=reservation.stage,
            provider=provider or reservation.provider,
            estimated_usd=reservation.estimate_usd,
            charges=charge_list,
        )
        actual = event.actual_usd
        day, month = self._periods()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_open(conn, reservation.id)
            conn.execute(
                "INSERT INTO ledger (reservation_id, kind, usd, episode_id, stage, provider, "
                "created_at, day, month, detail) VALUES (?, 'settle', ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    reservation.id,
                    round(actual - reservation.estimate_usd, USD_PLACES),
                    reservation.episode_id,
                    reservation.stage,
                    event.provider,
                    self._clock().isoformat(),
                    day,
                    month,
                    json.dumps({"estimate_usd": reservation.estimate_usd, "actual_usd": actual,
                                "failed_attempts": event.failed_attempts,
                                "resource_minutes": event.resource_minutes}),
                ),
            )
            overrun = round(actual - reservation.estimate_usd, USD_PLACES)
            if overrun > 0.01:
                self._alert_once(
                    conn,
                    f"overrun:{reservation.id}",
                    f"[OVERRUN] {reservation.episode_id}/{reservation.stage} cost ${actual:.4f}, "
                    f"reserved ${reservation.estimate_usd:.4f} (+${overrun:.4f})",
                )
            self._warn_if_near(conn)
            conn.execute("COMMIT")
        self._event("budget.settle", reservation_id=reservation.id, actual_usd=actual,
                    estimate_usd=reservation.estimate_usd, failed_attempts=event.failed_attempts)
        return event

    def release(self, reservation: Reservation, reason: str = "") -> None:
        """Give a hold back when the stage never ran (crash before start)."""
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._assert_open(conn, reservation.id)
            conn.execute(
                "INSERT INTO ledger (reservation_id, kind, usd, episode_id, stage, provider, "
                "created_at, day, month, detail) VALUES (?, 'release', ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    reservation.id,
                    -reservation.estimate_usd,
                    reservation.episode_id,
                    reservation.stage,
                    reservation.provider,
                    self._clock().isoformat(),
                    *self._periods(),
                    json.dumps({"reason": reason}),
                ),
            )
            conn.execute("COMMIT")
        self._event("budget.release", reservation_id=reservation.id, reason=reason)

    def _warn_if_near(self, conn: sqlite3.Connection) -> None:
        day, month = self._periods()
        day_spent, month_spent = self.spent(day=day), self.spent(month=month)
        for period, spent, cap in (
            ("day", day_spent, self._caps.daily_usd),
            ("month", month_spent, self._caps.monthly_usd),
        ):
            if cap and spent / cap >= self._caps.warn_at:
                self._alert_once(
                    conn,
                    f"warn:{period}:{day if period == 'day' else month}",
                    f"[BUDGET] {period} spend ${spent:.2f} of ${cap:.2f} "
                    f"({spent / cap:.0%}) — at or past the {self._caps.warn_at:.0%} warning line",
                )
