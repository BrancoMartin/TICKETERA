"""In-memory request counters (T054; contracts.md §1.6).

One window per ``(bucket, key)`` that starts with its first request. The counters live
in each process: with N workers the effective limit is at most N times the configured
one, which is enough to stop abuse without Redis or a gateway. Keys are kept only in
memory, never logged, and their number is bounded.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable


class RateLimiter:
    def __init__(
        self,
        *,
        window_seconds: float = 60,
        max_keys: int = 20_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._window = window_seconds
        self._max_keys = max_keys
        self._clock = clock
        self._lock = threading.Lock()
        self._windows: dict[tuple[str, str], tuple[float, int]] = {}

    def __len__(self) -> int:
        return len(self._windows)

    def hit(self, bucket: str, key: str, limit: int) -> int | None:
        """Count one request. Returns the seconds to wait when it exceeds ``limit``."""
        now = self._clock()
        with self._lock:
            started, count = self._windows.get((bucket, key), (now, 0))
            if now - started >= self._window:
                started, count = now, 0
            if count >= limit:
                return max(1, math.ceil(self._window - (now - started)))
            if count == 0:
                # Re-insert so the dictionary stays ordered by window start.
                self._windows.pop((bucket, key), None)
                self._make_room(now)
            self._windows[(bucket, key)] = (started, count + 1)
            return None

    def _make_room(self, now: float) -> None:
        """Drop finished windows first, then the oldest ones (insertion order)."""
        while self._windows:
            oldest = next(iter(self._windows))
            expired = now - self._windows[oldest][0] >= self._window
            if not expired and len(self._windows) < self._max_keys:
                return
            del self._windows[oldest]
