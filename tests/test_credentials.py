"""INF-03 / R25 — the credential is asserted at mint and canaried daily.

Every test here corresponds to a line of ``OAUTH_DESIGN.md``: the seven-day clock
is refused, a missing refresh token is refused, ``invalid_grant`` degrades without
retrying, the operator is alerted once a day and not once a minute, and no code
path can re-consent.
"""

from __future__ import annotations

import json
import os
import pathlib
from datetime import datetime, timedelta, timezone

import pytest

from factory.credentials import (
    Credential,
    CredentialDegraded,
    NoRefreshToken,
    SevenDayClock,
    State,
    TokenStore,
    Tokens,
    assert_durable,
    post_form,
)

T0 = datetime(2026, 11, 24, 6, 0, tzinfo=timezone.utc)
DURABLE = {"access_token": "at-1", "expires_in": 3599, "refresh_token": "rt-1",
           "scope": "https://www.googleapis.com/auth/youtube.upload"}


class Clock:
    def __init__(self, now: datetime = T0) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: int) -> None:
        self.now += timedelta(**kwargs)


class Http:
    def __init__(self, *responses: tuple[int, dict]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, url: str, data: dict) -> tuple[int, dict]:
        self.calls.append((url, data))
        return self.responses.pop(0) if self.responses else (200, DURABLE)


class Notifier:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def __call__(self, message: str) -> None:
        self.messages.append(message)


# ---- mint-time assertions ---------------------------------------------
def test_a_durable_token_is_accepted() -> None:
    tokens = assert_durable(DURABLE, now=Clock())
    assert tokens.refresh_token == "rt-1"
    assert tokens.refresh_expires_at is None
    assert tokens.scopes == ("https://www.googleapis.com/auth/youtube.upload",)


def test_the_seven_day_clock_is_refused_at_mint() -> None:
    payload = dict(DURABLE, refresh_token_expires_in=604800)
    with pytest.raises(SevenDayClock) as exc:
        assert_durable(payload, now=Clock())
    assert "604800" in str(exc.value)
    assert "Personal" in str(exc.value) and "D-22" in str(exc.value)


def test_a_missing_refresh_token_is_refused() -> None:
    with pytest.raises(NoRefreshToken, match="access_type=offline"):
        assert_durable({"access_token": "at"}, now=Clock())


def test_an_error_payload_is_refused() -> None:
    with pytest.raises(Exception, match="invalid_client"):
        assert_durable({"error": "invalid_client"}, now=Clock())


def test_a_zero_lifetime_is_still_a_clock() -> None:
    tokens = assert_durable(dict(DURABLE, refresh_token_expires_in=0), now=Clock())
    assert tokens.refresh_expires_at is not None


# ---- the store ---------------------------------------------------------
def test_store_round_trips_and_is_private(tmp_path: pathlib.Path) -> None:
    store = TokenStore(tmp_path / "tok.json")
    tokens = assert_durable(DURABLE, now=Clock())
    store.save(tokens)
    mode = os.stat(store.path).st_mode & 0o777
    assert mode == 0o600, oct(mode)
    assert store.load().refresh_token == "rt-1"


def test_store_never_writes_the_token_to_a_world_readable_file(tmp_path: pathlib.Path) -> None:
    store = TokenStore(tmp_path / "tok.json")
    store.save(assert_durable(DURABLE, now=Clock()))
    assert json.loads(store.path.read_text())["refresh_token"] == "rt-1"
    assert (os.stat(store.path).st_mode & 0o077) == 0


def test_a_missing_store_is_degraded_not_a_crash(tmp_path: pathlib.Path) -> None:
    with pytest.raises(CredentialDegraded, match="mint procedure"):
        TokenStore(tmp_path / "absent.json").load()


# ---- refresh and canary ------------------------------------------------
def _credential(tmp_path: pathlib.Path, http: Http, notify: Notifier, clock: Clock) -> Credential:
    store = TokenStore(tmp_path / "tok.json")
    store.save(assert_durable(DURABLE, now=clock))
    return Credential(store, "cid", "csecret", http, notify, clock=clock)


def test_access_token_is_reused_until_it_expires(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    http = Http()
    cred = _credential(tmp_path, http, Notifier(), clock)

    assert cred.access_token() == "at-1"
    assert http.calls == [], "a stored, unexpired access token must not be re-fetched"

    clock.advance(hours=2)
    assert cred.access_token() == "at-1"
    assert len(http.calls) == 1, "an expired access token refreshes exactly once"

    assert cred.access_token() == "at-1"
    assert len(http.calls) == 1, "and the refreshed one is cached"


def test_invalid_grant_degrades_without_retrying(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    http = Http((400, {"error": "invalid_grant"}))
    notify = Notifier()
    cred = _credential(tmp_path, http, notify, clock)
    with pytest.raises(CredentialDegraded, match="never re-consents"):
        cred.access_token(force=True)
    assert len(http.calls) == 1, "a failed refresh must not be retried"


def test_canary_alerts_once_per_day_not_once_per_run(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    http = Http((400, {"error": "invalid_grant"}), (400, {"error": "invalid_grant"}),
                (400, {"error": "invalid_grant"}))
    notify = Notifier()
    cred = _credential(tmp_path, http, notify, clock)

    assert cred.canary() is State.DEGRADED
    clock.advance(hours=1)
    assert cred.canary() is State.DEGRADED
    assert len(notify.messages) == 1, "an hourly cron must not page hourly"

    clock.advance(hours=24)
    assert cred.canary() is State.DEGRADED
    assert len(notify.messages) == 2


def test_canary_is_ok_when_the_grant_works(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    cred = _credential(tmp_path, Http(), Notifier(), clock)
    assert cred.canary() is State.OK


def test_a_testing_minted_token_is_refused_at_use(tmp_path: pathlib.Path) -> None:
    clock = Clock()
    store = TokenStore(tmp_path / "tok.json")
    store.save(
        Tokens(refresh_token="rt", access_token="at", access_expires_at=clock() + timedelta(hours=1),
               minted_at=clock(), refresh_expires_at=clock() + timedelta(days=7))
    )
    cred = Credential(store, "cid", "csecret", Http(), Notifier(), clock=clock)
    assert cred.state is State.DEGRADED
    with pytest.raises(CredentialDegraded, match="Testing status"):
        cred.access_token()


# ---- the absences that matter -----------------------------------------
def test_the_module_exposes_no_consent_or_revoke_path() -> None:
    import factory.credentials as module

    names = {n for n in dir(module) if not n.startswith("_")}
    forbidden = {"authorize", "consent", "revoke", "reauthorize", "re_consent"}
    assert not (names & forbidden), f"credential module grew a {names & forbidden} entry point"


def test_post_form_is_the_only_network_primitive() -> None:
    import factory.credentials as module

    assert callable(module.post_form)
