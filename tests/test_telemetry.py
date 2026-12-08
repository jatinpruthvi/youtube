"""INF-05 — daily source/LLM/GPU/storage/transfer costs, logged and alerted.

The gate (INF-08) refuses work that would breach a cap. This is the ledger
behind it: what the money actually went on, per category, per day.
"""

from __future__ import annotations

import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from factory.app.telemetry import Category, Telemetry, TelemetryError
from factory.contracts.cost import Charge, CostEvent

T0 = datetime(2026, 11, 24, 9, 0, tzinfo=timezone.utc)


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


def store(tmp_path: pathlib.Path, clock: Clock | None = None,
          alert_usd: float = 1.0, notify: Notifier | None = None) -> Telemetry:
    return Telemetry(tmp_path / "telemetry.sqlite3", alert_usd=alert_usd,
                     notify=notify or Notifier(), clock=clock or Clock())


# ---- the ledger --------------------------------------------------------
def test_every_category_is_recorded_and_totalled(tmp_path: pathlib.Path) -> None:
    t = store(tmp_path)
    t.record(Category.SOURCE, 0.05)
    t.record(Category.LLM, 0.30)
    t.record(Category.GPU, 2.10)
    t.record(Category.STORAGE, 0.02)
    t.record(Category.TRANSFER, 0.11)
    daily = t.daily()
    assert daily["gpu"] == pytest.approx(2.10)
    assert daily["llm"] == pytest.approx(0.30)
    assert t.total() == pytest.approx(2.58)


def test_categories_accept_plain_strings_and_reject_unknown_ones(tmp_path: pathlib.Path) -> None:
    t = store(tmp_path)
    t.record("gpu", 0.50)
    assert t.total(category="gpu") == pytest.approx(0.50)
    with pytest.raises(TelemetryError, match="unknown cost category"):
        t.record("moonlight", 0.50)


def test_a_negative_cost_is_refused(tmp_path: pathlib.Path) -> None:
    t = store(tmp_path)
    with pytest.raises(TelemetryError, match="negative"):
        t.record(Category.GPU, -0.50)
    assert t.total() == pytest.approx(0.0)


def test_monthly_totals_span_days(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    t = store(tmp_path, clock)
    t.record(Category.GPU, 1.00)
    clock.advance(days=1)
    t.record(Category.GPU, 2.00)
    t.record(Category.LLM, 0.25)
    assert t.daily() == {"source": 0.0, "llm": 0.25, "gpu": 2.0, "storage": 0.0,
                         "transfer": 0.0, "operator": 0.0}
    monthly = t.monthly()
    assert monthly["gpu"] == pytest.approx(3.00)
    assert monthly["llm"] == pytest.approx(0.25)
    assert t.total(month="2026-11") == pytest.approx(3.25)


def test_records_survive_a_restart(tmp_path: pathlib.Path) -> None:
    first = store(tmp_path)
    first.record(Category.GPU, 1.75, episode_id="ep-0001")
    reopened = store(tmp_path)
    assert reopened.total(category=Category.GPU) == pytest.approx(1.75)


def test_a_settled_cost_event_is_recorded_as_one_line(tmp_path: pathlib.Path) -> None:
    t = store(tmp_path)
    event = CostEvent(
        episode_id="ep-0001", stage="render", provider="runpod", estimated_usd=2.0,
        charges=[Charge(attempt_no=1, succeeded=False, usd=0.60, resource_minutes=10.0),
                 Charge(attempt_no=2, succeeded=True, usd=0.90, resource_minutes=12.0)],
    )
    total = t.record_cost_event(event, Category.GPU)
    assert total == pytest.approx(1.50), "failed attempts are inside the episode cost"
    assert t.total(category="gpu") == pytest.approx(1.50)


# ---- the alert ---------------------------------------------------------
def test_the_alert_fires_once_per_day_per_category(tmp_path: pathlib.Path) -> None:
    notify = Notifier()
    t = store(tmp_path, alert_usd=1.0, notify=notify)
    t.record(Category.GPU, 0.60)
    assert notify.messages == []
    t.record(Category.GPU, 0.50)   # crosses $1.00
    assert len(notify.messages) == 1
    assert "gpu" in notify.messages[0]
    t.record(Category.GPU, 0.50)   # still over, same day: no second alert
    assert len(notify.messages) == 1
    t.record(Category.LLM, 2.00)   # a different category has its own alert
    assert len(notify.messages) == 2


def test_the_alert_fires_again_tomorrow(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    notify = Notifier()
    t = store(tmp_path, clock, alert_usd=1.0, notify=notify)
    t.record(Category.GPU, 1.50)
    assert len(notify.messages) == 1
    clock.advance(days=1)
    t.record(Category.GPU, 1.50)
    assert len(notify.messages) == 2


def test_a_large_cost_is_recorded_not_refused(tmp_path: pathlib.Path) -> None:
    """Recording is unconditional; the alert is the response, not a refusal."""
    t = store(tmp_path, alert_usd=0.10)
    t.record(Category.GPU, 50.0)
    assert t.total(category="gpu") == pytest.approx(50.0)


# ---- the report --------------------------------------------------------
def test_the_summary_carries_the_daily_picture(tmp_path: pathlib.Path) -> None:
    t = store(tmp_path)
    t.record(Category.GPU, 2.10)
    t.record(Category.LLM, 0.30)
    summary = t.summary()
    assert summary["day"] == "2026-11-24"
    assert summary["month"] == "2026-11"
    assert summary["daily_total_usd"] == pytest.approx(2.40)
    assert summary["monthly_total_usd"] == pytest.approx(2.40)
    assert summary["alert_usd"] == pytest.approx(1.0)
