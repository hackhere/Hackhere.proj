"""Request limits per caller, kept in this process's memory.

Each limit counts calls in a sliding window, such as 10 a minute. Counts are lost on
restart and aren't shared between server processes: enough for one server, and to be
replaced by a shared store (such as Redis) before running several.
"""

import math
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request

from app.core.errors import ApiError


@dataclass(frozen=True)
class Limit:
    calls: int
    seconds: int


class RateLimiter:
    def __init__(
        self,
        limits: tuple[Limit, ...],
        message: str,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limits = limits
        self._message = message
        self._clock = clock
        self._window = max(limit.seconds for limit in limits)
        self._calls: dict[str, deque[float]] = {}

    def hit(self, key: str) -> None:
        """Count one call for `key`, or raise 429 with `retryAfter` if it's over a limit.
        Refused calls aren't counted."""
        now = self._clock()
        calls = self._calls.setdefault(key, deque())
        while calls and calls[0] <= now - self._window:
            calls.popleft()

        wait = 0.0
        for limit in self._limits:
            recent = [t for t in calls if t > now - limit.seconds]
            if len(recent) >= limit.calls:
                # Free again when the oldest call that still counts leaves the window.
                oldest = recent[-limit.calls]
                wait = max(wait, oldest + limit.seconds - now)
        if wait > 0:
            raise ApiError(
                429, "too_many_attempts", self._message, retry_after=max(1, math.ceil(wait))
            )
        calls.append(now)
        self._forget_idle(now)

    def _forget_idle(self, now: float) -> None:
        # Keep memory bounded: drop callers with no call inside the longest window.
        if len(self._calls) < 10_000:
            return
        for key in [k for k, v in self._calls.items() if not v or v[-1] <= now - self._window]:
            del self._calls[key]


def client_key(request: Request) -> str:
    """Who is calling: the client's IP address. Behind a proxy this needs the proxy's
    forwarded address instead (uvicorn's --proxy-headers)."""
    return request.client.host if request.client else "unknown"
