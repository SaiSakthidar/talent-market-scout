"""Job-source interface, error type and a sliding-window rate limiter."""
from __future__ import annotations

import time
from collections import deque
from typing import Callable, Literal, Protocol


class SourceError(Exception):
    """A jobs-API failure the agent can report instead of crashing."""

    def __init__(self, kind: Literal["rate_limited", "timeout", "http", "budget"], message: str = ""):
        super().__init__(message or kind)
        self.kind = kind
        self.message = message or kind


class JobSource(Protocol):
    def search(
        self, *, title: str, country: str, where: str | None, page: int, max_days_old: int
    ) -> dict:
        """Return raw Adzuna-shaped JSON: {"count": int, "results": [...]}."""
        ...


class RateLimiter:
    """At most `per_minute` calls in any 60s window; sleeps when the window is full."""

    def __init__(
        self,
        per_minute: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.per_minute, self.clock, self.sleep = per_minute, clock, sleep
        self._calls: deque[float] = deque()

    def wait(self) -> None:
        now = self.clock()
        while self._calls and now - self._calls[0] >= 60:
            self._calls.popleft()
        if len(self._calls) >= self.per_minute:
            self.sleep(60 - (now - self._calls[0]))
            now = self.clock()
            while self._calls and now - self._calls[0] >= 60:
                self._calls.popleft()
        self._calls.append(self.clock())
