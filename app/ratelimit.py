import threading
import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Per-client sliding-window limiter (in-memory; single process)."""

    def __init__(self, limit: int, window_s: float = 60.0):
        self.limit = limit
        self.window_s = window_s
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, client_id: str):
        """Returns (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[client_id]
            while q and now - q[0] >= self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                return False, 0, max(1, int(self.window_s - (now - q[0])) + 1)
            q.append(now)
            return True, self.limit - len(q), 0

    def reset(self):
        with self._lock:
            self._hits.clear()
