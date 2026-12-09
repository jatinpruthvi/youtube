"""The YouTube credential: mint assertion, refresh, daily canary.

The module implements ``OAUTH_DESIGN.md`` §5 and nothing else. Three absences are
deliberate and load-bearing:

* there is **no consent function** — re-consent needs a browser and a human
  (``R25``), so code cannot do it;
* there is **no revoke call** — revoking one grant has been observed to kill the
  rest;
* there is **no retry loop** — a failed refresh marks the credential DEGRADED and
  alerts once.

``assert_durable`` is the check that matters: a token minted by a client whose
consent screen sits in ``Testing`` carries ``refresh_token_expires_in: 604800``
and dies a week later, so the payload is refused at mint rather than discovered
on a Sunday (``D-22``).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable

TOKEN_URL = "https://oauth2.googleapis.com/token"
CLOCK_LEEWAY = timedelta(seconds=60)
ALERT_INTERVAL = timedelta(hours=24)


class CredentialError(RuntimeError):
    """Base class for every credential fault."""


class SevenDayClock(CredentialError):
    """The project is in ``Testing`` status; the token dies in seven days."""


class NoRefreshToken(CredentialError):
    """The exchange returned no refresh token (missing offline access)."""


class CredentialDegraded(CredentialError):
    """A refresh returned ``invalid_grant`` — the operator must re-consent."""


class State(str, Enum):
    OK = "ok"
    DEGRADED = "degraded"


Http = Callable[[str, dict[str, str]], tuple[int, dict[str, Any]]]
Notifier = Callable[[str], None]
Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Tokens:
    refresh_token: str
    scopes: tuple[str, ...] = ()
    access_token: str | None = None
    access_expires_at: datetime | None = None
    minted_at: datetime = field(default_factory=_utc_now)
    refresh_expires_at: datetime | None = None  # must stay None (D-22)

    def to_record(self) -> dict[str, Any]:
        return {
            "refresh_token": self.refresh_token,
            "scopes": list(self.scopes),
            "access_token": self.access_token,
            "access_expires_at": self.access_expires_at.isoformat() if self.access_expires_at else None,
            "minted_at": self.minted_at.isoformat(),
            "refresh_expires_at": self.refresh_expires_at.isoformat() if self.refresh_expires_at else None,
        }

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "Tokens":
        def parse(key: str) -> datetime | None:
            raw = record.get(key)
            return datetime.fromisoformat(raw) if raw else None

        return cls(
            refresh_token=record["refresh_token"],
            scopes=tuple(record.get("scopes") or ()),
            access_token=record.get("access_token"),
            access_expires_at=parse("access_expires_at"),
            minted_at=parse("minted_at") or _utc_now(),
            refresh_expires_at=parse("refresh_expires_at"),
        )


def assert_durable(exchange: dict[str, Any], now: Clock = _utc_now) -> Tokens:
    """Refuse anything but a token with no time-based expiry."""
    if "error" in exchange:
        raise CredentialError(f"token exchange failed: {exchange.get('error')} {exchange.get('error_description', '')}".strip())
    lifetime = exchange.get("refresh_token_expires_in")
    if lifetime not in (None, 0):
        days = float(lifetime) / 86400
        raise SevenDayClock(
            f"refresh_token_expires_in={lifetime} (~{days:.1f} days): the OAuth project is in "
            "Testing status. Set the user type to Personal or publish the app (D-22), then "
            "re-consent by hand — this token cannot be made durable (OAUTH_DESIGN.md §4)."
        )
    token = exchange.get("refresh_token")
    if not token:
        raise NoRefreshToken(
            "no refresh_token in the exchange: send access_type=offline and prompt=consent "
            "on this one run (OAUTH_DESIGN.md §4)"
        )
    expires_at = None
    if exchange.get("refresh_token_expires_in") == 0:
        expires_at = now()
    return Tokens(
        refresh_token=token,
        scopes=tuple((exchange.get("scope") or "").split()),
        access_token=exchange.get("access_token"),
        access_expires_at=(
            now() + timedelta(seconds=int(exchange["expires_in"]))
            if exchange.get("expires_in")
            else None
        ),
        minted_at=now(),
        refresh_expires_at=expires_at,
    )


class TokenStore:
    """A JSON file holding the token, mode 0600, never logged."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def load(self) -> Tokens:
        if not self.path.exists():
            raise CredentialDegraded(
                f"no credential at {self.path}: run the mint procedure (OAUTH_DESIGN.md §4)"
            )
        return Tokens.from_record(json.loads(self.path.read_text(encoding="utf-8")))

    def save(self, tokens: Tokens) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(tokens.to_record(), indent=2), encoding="utf-8")
        os.chmod(tmp, 0o600)
        tmp.replace(self.path)


class Credential:
    """Refresh-on-demand with a daily canary and a one-alert-per-day rule."""

    def __init__(
        self,
        store: TokenStore,
        client_id: str,
        client_secret: str,
        http: Http,
        notify: Notifier,
        clock: Clock = _utc_now,
    ) -> None:
        self._store = store
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http
        self._notify = notify
        self._clock = clock
        self._last_alert: datetime | None = None

    @property
    def state(self) -> State:
        token = self._store.load()
        return State.DEGRADED if token.refresh_expires_at else State.OK

    def access_token(self, force: bool = False) -> str:
        tokens = self._store.load()
        if tokens.refresh_expires_at is not None:
            raise CredentialDegraded(
                "the stored token carries an expiry: it was minted in Testing status (D-22)"
            )
        if not force and tokens.access_token and tokens.access_expires_at:
            if tokens.access_expires_at - CLOCK_LEEWAY > self._clock():
                return tokens.access_token
        return self._refresh(tokens)

    def _refresh(self, tokens: Tokens) -> str:
        status, payload = self._http(
            TOKEN_URL,
            {
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "refresh_token": tokens.refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if status >= 400 or "access_token" not in payload:
            code = payload.get("error", f"http {status}")
            raise CredentialDegraded(
                f"refresh failed ({code}): the grant is expired or revoked. Re-consent by hand "
                "— OAUTH_DESIGN.md §4 — code never re-consents (R25)."
            )
        updated = Tokens(
            refresh_token=tokens.refresh_token,
            scopes=tokens.scopes,
            access_token=payload["access_token"],
            access_expires_at=self._clock() + timedelta(seconds=int(payload.get("expires_in", 3599))),
            minted_at=tokens.minted_at,
        )
        self._store.save(updated)
        assert updated.access_token is not None  # every refresh returns one
        return updated.access_token

    def canary(self) -> State:
        """Daily: prove the grant still works. One alert per day, never a retry loop."""
        try:
            self.access_token(force=True)
        except CredentialDegraded as exc:
            now = self._clock()
            if self._last_alert is None or now - self._last_alert >= ALERT_INTERVAL:
                self._notify(f"[DEGRADED] YouTube credential: {exc}")
                self._last_alert = now
            return State.DEGRADED
        return State.OK


def post_form(url: str, data: dict[str, str]) -> tuple[int, dict[str, Any]]:
    """The default :data:`Http`: a single form POST, no retries, no redirects."""
    import urllib.error
    import urllib.parse
    import urllib.request

    body = urllib.parse.urlencode(data).encode("utf-8")
    request = urllib.request.Request(url, data=body, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:  # 4xx carries the OAuth error body
        try:
            return exc.code, json.loads(exc.read() or b"{}")
        except json.JSONDecodeError:
            return exc.code, {}
