"""Limit on failed password sign-ins, per username (as in Station Bar).

After MAX_FAILED_LOGINS failures within WINDOW_SECONDS, further password
attempts for that username are refused with 429 until the window ends, even
with the right password. A successful sign-in clears the count. Passkey
sign-in is not affected: it has no password to guess.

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


def _key(username: str) -> str:
    return username.strip().lower()


@dataclass(frozen=True)
class LoginAttempts:
    """An immutable snapshot: username -> (failures, end of the window)."""

    failures: Mapping[str, tuple[int, float]] = field(default_factory=lambda: MappingProxyType({}))
    clock: Callable[[], float] = time.monotonic

    def blocked(self, username: str) -> bool:
        count, window_end = self.failures.get(_key(username), (0, 0.0))
        return count >= MAX_FAILED_LOGINS and window_end > self.clock()

    def with_failure(self, username: str) -> "LoginAttempts":
        now = self.clock()
        current = {k: v for k, v in self.failures.items() if v[1] > now}
        key = _key(username)
        if key not in current and len(current) >= MAX_TRACKED_USERNAMES:
            current.pop(next(iter(current)))
        count, window_end = current.get(key, (0, now + WINDOW_SECONDS))
        return LoginAttempts({**current, key: (count + 1, window_end)}, self.clock)

    def without(self, username: str) -> "LoginAttempts":
        key = _key(username)
        return LoginAttempts({k: v for k, v in self.failures.items() if k != key}, self.clock)


class LoginLimiter:
    """Holds the current snapshot for this process and swaps it under a lock."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._attempts = LoginAttempts(clock=clock)
        self._lock = Lock()

    def blocked(self, username: str) -> bool:
        return self._attempts.blocked(username)

    def record_failure(self, username: str) -> None:
        with self._lock:
            self._attempts = self._attempts.with_failure(username)

    def record_success(self, username: str) -> None:
        with self._lock:
            self._attempts = self._attempts.without(username)
