"""Limits on failed attempts, counted per key (as in Station Bar).

Sign-in: after MAX_FAILED_LOGINS failures within WINDOW_SECONDS, further
password attempts for that username are refused with 429 until the window
ends, even with the right password. A successful sign-in clears the count.
Passkey sign-in is not affected: it has no password to guess.

Customer status page: the same mechanism with its own limiter and stricter
numbers (STATUS_MAX_FAILURES within STATUS_WINDOW_SECONDS), counted per
rental number and per last name; see app/routers/views.py.

The counts live in memory, in this one process. That fits the single Railway
instance; several instances would need a shared store.
"""

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from threading import Lock
from types import MappingProxyType

MAX_FAILED_LOGINS = 5
WINDOW_SECONDS = 60
MAX_TRACKED_USERNAMES = 1000  # bounds memory if someone tries many usernames
TOO_MANY_ATTEMPTS = "Too many attempts. Wait one minute and try again."

# A customer who mistypes needs only a few tries; someone guessing needs many.
STATUS_MAX_FAILURES = 5
STATUS_WINDOW_SECONDS = 15 * 60


def _key(username: str) -> str:
    return username.strip().lower()


@dataclass(frozen=True)
class LoginAttempts:
    """An immutable snapshot: key -> (failures, end of the window)."""

    failures: Mapping[str, tuple[int, float]] = field(default_factory=lambda: MappingProxyType({}))
    clock: Callable[[], float] = time.monotonic
    max_failures: int = MAX_FAILED_LOGINS
    window_seconds: float = WINDOW_SECONDS

    def _next(self, failures: Mapping[str, tuple[int, float]]) -> "LoginAttempts":
        return LoginAttempts(failures, self.clock, self.max_failures, self.window_seconds)

    def blocked(self, username: str) -> bool:
        count, window_end = self.failures.get(_key(username), (0, 0.0))
        return count >= self.max_failures and window_end > self.clock()

    def with_failure(self, username: str) -> "LoginAttempts":
        now = self.clock()
        current = {k: v for k, v in self.failures.items() if v[1] > now}
        key = _key(username)
        if key not in current and len(current) >= MAX_TRACKED_USERNAMES:
            current.pop(next(iter(current)))
        count, window_end = current.get(key, (0, now + self.window_seconds))
        return self._next({**current, key: (count + 1, window_end)})

    def without(self, username: str) -> "LoginAttempts":
        key = _key(username)
        return self._next({k: v for k, v in self.failures.items() if k != key})


class LoginLimiter:
    """Holds the current snapshot for this process and swaps it under a lock."""

    def __init__(self, clock: Callable[[], float] = time.monotonic,
                 max_failures: int = MAX_FAILED_LOGINS,
                 window_seconds: float = WINDOW_SECONDS):
        self._attempts = LoginAttempts(clock=clock, max_failures=max_failures,
                                       window_seconds=window_seconds)
        self._lock = Lock()

    def blocked(self, username: str) -> bool:
        return self._attempts.blocked(username)

    def record_failure(self, username: str) -> None:
        with self._lock:
            self._attempts = self._attempts.with_failure(username)

    def record_success(self, username: str) -> None:
        with self._lock:
            self._attempts = self._attempts.without(username)


def status_limiter(clock: Callable[[], float] = time.monotonic) -> LoginLimiter:
    """The limiter for failed lookups on the customer status page."""
    return LoginLimiter(clock, STATUS_MAX_FAILURES, STATUS_WINDOW_SECONDS)
