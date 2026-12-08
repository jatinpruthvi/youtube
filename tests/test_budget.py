"""INF-08 — the money gate. Each test is one line of IMPLEMENTATION_READINESS §7.1.

The interesting ones are the refusals: a day breach that must not be covered out
of the month's slack, an agent-facing object with no way to raise a cap, and a
hold that survives a process restart.
"""

from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from factory.app.budget import Budget, BudgetError, BudgetExceeded, Caps, Preset, Reservation
from factory.config import load_settings
from factory.contracts.cost import Charge

T0 = datetime(2026, 11, 24, 9, 0, tzinfo=timezone.utc)
CAPS = Caps(monthly_usd=100.0, daily_usd=3.0, reservation_usd=65.0, warn_at=0.80)


class Clock:
    def __init__(self, now: datetime = T0) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: int) -> None:
        self.now += timedelta(**kwargs)


class Notifier:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def __call__(self, message: str) -> None:
        self.messages.append(message)


def budget(tmp_path: pathlib.Path, clock: Clock | None = None, caps: Caps = CAPS,
           notify: Notifier | None = None) -> Budget:
    return Budget(tmp_path / "ledger.sqlite3", caps, notify=notify or Notifier(),
                  clock=clock or Clock(), operator_minute_usd=0.5)


def charge(usd: float, attempt: int = 1, succeeded: bool = True, minutes: float = 1.0) -> Charge:
    return Charge(attempt_no=attempt, succeeded=succeeded, usd=usd, resource_minutes=minutes)


# ---- the gate ----------------------------------------------------------
def test_a_reservation_is_written_before_the_work_starts(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(1.20, episode_id="ep-0001", stage="render", provider="runpod")
    assert res.estimate_usd == pytest.approx(1.20)
    assert res.id in b.open_reservations()
    assert b.spent() == pytest.approx(1.20), "a hold counts against today, not just settlements"
    assert b.remaining() == pytest.approx(1.80)


def test_a_reservation_over_the_daily_cap_is_refused(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    with pytest.raises(BudgetExceeded) as exc:
        b.reserve(3.50, episode_id="ep-0001", stage="render", provider="runpod")
    assert exc.value.period == "day"
    assert "may not start" in str(exc.value)
    assert b.open_reservations() == [], "a refused reservation leaves no hold behind"


def test_a_day_breach_is_not_covered_out_of_the_month_slack(tmp_path: pathlib.Path) -> None:
    """$3/day inside a $100/month envelope: spend day 1, then day 2 is a new day."""
    clock = Clock()
    b = budget(tmp_path, clock)
    first = b.reserve(2.90, episode_id="ep-0001", stage="render", provider="runpod")
    b.settle(first, [charge(2.90)])
    assert b.remaining(period="month") > 90, "the month still has room"

    with pytest.raises(BudgetExceeded) as exc:
        b.reserve(1.00, episode_id="ep-0002", stage="render", provider="runpod")
    assert exc.value.period == "day", "today's cap binds even though the month is open"

    clock.advance(days=1)
    assert b.remaining() == pytest.approx(3.0), "and tomorrow is tomorrow"


def test_the_monthly_envelope_binds_across_days(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    caps = Caps(monthly_usd=2.0, daily_usd=2.0, reservation_usd=2.0)
    b = budget(tmp_path, clock, caps)
    for day in range(2):
        res = b.reserve(1.0, episode_id=f"ep-000{day}", stage="render", provider="runpod")
        b.settle(res, [charge(1.0)])
        clock.advance(days=1)
    with pytest.raises(BudgetExceeded) as exc:
        b.reserve(0.10, episode_id="ep-0003", stage="render", provider="runpod")
    assert exc.value.period in {"month", "reservation"}


def test_a_hold_survives_a_restart(tmp_path: pathlib.Path) -> None:
    first = budget(tmp_path)
    res = first.reserve(2.00, episode_id="ep-0001", stage="render", provider="runpod")
    reopened = budget(tmp_path)
    assert res.id in reopened.open_reservations()
    assert reopened.spent() == pytest.approx(2.00), "a restart must not forget a hold"


# ---- downgrade, not block ---------------------------------------------
def test_a_cheaper_preset_is_taken_and_the_downgrade_is_recorded(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(
        5.00,
        episode_id="ep-0001",
        stage="render",
        provider="runpod",
        preset="1440p60",
        alternatives=(Preset("1440p60", 5.00), Preset("1080p60", 2.50), Preset("720p30", 1.00)),
    )
    assert res.preset == "1080p60"
    assert res.downgraded_from == "1440p60"
    assert res.downgraded is True
    assert res.requested_usd == pytest.approx(5.00)
    assert res.estimate_usd == pytest.approx(2.50)


def test_the_cheapest_preset_can_still_be_too_dear(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    with pytest.raises(BudgetExceeded):
        b.reserve(5.00, episode_id="ep-0001", stage="render", provider="runpod",
                  alternatives=(Preset("720p30", 4.00),))


def test_a_preset_that_is_not_cheaper_is_skipped(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(5.00, episode_id="ep-0001", stage="render", provider="runpod",
                    alternatives=(Preset("same", 5.00), Preset("cheap", 1.50)))
    assert res.preset == "cheap"


# ---- settlement --------------------------------------------------------
def test_settlement_replaces_the_hold_with_the_actual(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(2.00, episode_id="ep-0001", stage="render", provider="runpod")
    event = b.settle(res, [charge(0.80, 1, False), charge(0.90, 2, True)])
    assert event.actual_usd == pytest.approx(1.70)
    assert event.failed_attempts == 1
    assert b.spent() == pytest.approx(1.70), "the hold is gone, the actual stands"

    with pytest.raises(BudgetError):  # a settled hold cannot be settled twice
        b.settle(res, [charge(0.10)])


def test_failed_attempts_are_part_of_the_episode_cost(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(1.00, episode_id="ep-0001", stage="render", provider="runpod")
    event = b.settle(res, [charge(0.60, 1, False), charge(0.60, 2, False), charge(0.60, 3, True)])
    assert event.actual_usd == pytest.approx(1.80)
    assert event.actual_usd > res.estimate_usd


def test_operator_minutes_are_charged_at_the_configured_rate(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(1.00, episode_id="ep-0001", stage="qa", provider="operator")
    event = b.settle(res, [charge(0.20)], operator_minutes=12.0)
    assert event.actual_usd == pytest.approx(6.20), "12 minutes at $0.50"
    assert event.resource_minutes == pytest.approx(13.0)


def test_an_overrun_is_recorded_and_alerted_not_refused(tmp_path: pathlib.Path) -> None:
    notify = Notifier()
    b = budget(tmp_path, notify=notify)
    res = b.reserve(1.00, episode_id="ep-0001", stage="render", provider="runpod")
    b.settle(res, [charge(2.50)])
    assert b.spent() == pytest.approx(2.50)
    assert any("OVERRUN" in m for m in notify.messages)


def test_release_returns_the_hold(tmp_path: pathlib.Path) -> None:
    b = budget(tmp_path)
    res = b.reserve(2.00, episode_id="ep-0001", stage="render", provider="runpod")
    b.release(res, "worker never started")
    assert b.spent() == pytest.approx(0.0)
    assert b.open_reservations() == []


# ---- alerts ------------------------------------------------------------
def test_the_warning_fires_once_at_the_threshold(tmp_path: pathlib.Path) -> None:
    notify = Notifier()
    caps = Caps(monthly_usd=100.0, daily_usd=10.0, reservation_usd=65.0, warn_at=0.80)
    b = budget(tmp_path, notify=notify, caps=caps)
    first = b.reserve(4.00, episode_id="ep-0001", stage="render", provider="runpod")
    b.settle(first, [charge(4.00)])
    assert notify.messages == [], "40% is not yet a warning"
    second = b.reserve(5.00, episode_id="ep-0002", stage="render", provider="runpod")
    b.settle(second, [charge(5.00)])
    assert len([m for m in notify.messages if "BUDGET" in m]) == 1
    third = b.reserve(0.90, episode_id="ep-0003", stage="render", provider="runpod")
    b.settle(third, [charge(0.90)])
    assert len([m for m in notify.messages if "BUDGET" in m]) == 1, "once per day, not per stage"


# ---- caps cannot be raised --------------------------------------------
def test_caps_come_from_settings_and_not_from_the_caller(tmp_path: pathlib.Path) -> None:
    settings = load_settings(environ={
        "HETZNER_HOST": "h", "R2_ACCOUNT_ID": "a", "R2_BUCKET": "b",
        "R2_ACCESS_KEY_ID": "k", "R2_SECRET_ACCESS_KEY": "s", "LLM_PROVIDER": "p",
        "LLM_API_KEY": "x", "GOOGLE_CLIENT_ID": "c", "GOOGLE_CLIENT_SECRET": "y",
    })
    caps = Caps.from_settings(settings)
    assert caps.monthly_usd == pytest.approx(100.0)
    assert caps.daily_usd == pytest.approx(100 / 30)
    assert caps.reservation_usd == pytest.approx(65.0)


def test_the_budget_offers_no_way_to_raise_a_cap() -> None:
    forbidden = {"set_caps", "raise_cap", "configure", "set_cap", "override_caps"}
    assert not (forbidden & set(dir(Budget)))
    with pytest.raises(Exception):
        CAPS.monthly_usd = 1000.0  # type: ignore[misc]


def test_an_inconsistent_cap_set_is_refused_at_construction() -> None:
    with pytest.raises(BudgetError, match="R21"):
        Caps(monthly_usd=10.0, daily_usd=5.0, reservation_usd=65.0)
    with pytest.raises(BudgetError):
        Caps(monthly_usd=100.0, daily_usd=500.0, reservation_usd=65.0)


def test_there_is_no_free_reservation_path(tmp_path: pathlib.Path) -> None:
    """Every expensive stage must be able to point at a hold (INF-08)."""
    b = budget(tmp_path)
    res = b.reserve(0.0, episode_id="ep-0001", stage="topic", provider="cheap-model")
    assert isinstance(res, Reservation)
    assert b.spent() == pytest.approx(0.0)
