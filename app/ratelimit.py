"""In-memory sliding-window rate limiter (single API process). Keys are client IPs."""
import math
import threading
import time
from collections import deque


def client_ip(request) -> str:
    """The direct peer address. X-Forwarded-For is ignored on purpose: nothing trusted sits in front of the API."""
    return request.client.host if request.client else "unknown"


class RateLimiter:
    def __init__(self, limit: int, window: float = 60.0, clock=time.monotonic, max_keys: int = 10_000):
        self.limit, self.window, self._clock, self._max_keys = limit, window, clock, max_keys
        self._events: dict[str, deque] = {}
        self._lock = threading.Lock()

    def _wait(self, key: str, now: float) -> int:
        q = self._events.get(key)
        if q is None:
            return 0
        while q and q[0] <= now - self.window:
            q.popleft()
        if len(q) < self.limit:
            return 0
        return max(1, math.ceil(q[0] + self.window - now))

    def _add(self, key: str, now: float) -> None:
        if len(self._events) >= self._max_keys:
            for k in [k for k in self._events if self._wait(k, now) == 0 and not self._events[k]]:
                del self._events[k]
        self._events.setdefault(key, deque()).append(now)

    def check(self, key: str) -> int:
        """Seconds to wait before the key may act again (0 = allowed). Records nothing."""
        if self.limit <= 0:
            return 0
        with self._lock:
            return self._wait(key, self._clock())

    def record(self, key: str) -> None:
        if self.limit <= 0:
            return
        with self._lock:
            self._add(key, self._clock())

    def hit(self, key: str) -> int:
        """Atomic check-and-record: 0 if allowed (and counted), otherwise the seconds to wait."""
        if self.limit <= 0:
            return 0
        with self._lock:
            now = self._clock()
            wait = self._wait(key, now)
            if wait == 0:
                self._add(key, now)
            return wait
