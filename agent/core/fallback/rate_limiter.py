"""
Simple in-memory rate limiter.

Per-user: max 5 messages per 60 seconds.
Toggle: ENABLE_RATE_LIMIT=true
"""

import os
import time
from collections import defaultdict

RATE_LIMIT_MSG = "您操作太频繁了，请稍后再试"
MAX_REQUESTS = 5
WINDOW_SECONDS = 60


class RateLimiter:
    """Per-user sliding window rate limiter."""

    def __init__(self, max_requests: int = MAX_REQUESTS, window_seconds: int = WINDOW_SECONDS):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, user_id: str) -> bool:
        """Check if user is within rate limit. Returns True if allowed."""
        enabled = os.getenv("ENABLE_RATE_LIMIT", "false").lower() == "true"
        if not enabled:
            return True

        now = time.time()
        bucket = self._buckets[user_id]

        # Remove expired entries
        cutoff = now - self.window_seconds
        self._buckets[user_id] = [t for t in bucket if t > cutoff]

        if len(self._buckets[user_id]) >= self.max_requests:
            return False

        self._buckets[user_id].append(now)
        return True

    def remaining(self, user_id: str) -> int:
        enabled = os.getenv("ENABLE_RATE_LIMIT", "false").lower() == "true"
        if not enabled:
            return 999
        now = time.time()
        bucket = self._buckets[user_id]
        cutoff = now - self.window_seconds
        self._buckets[user_id] = [t for t in bucket if t > cutoff]
        return max(0, self.max_requests - len(self._buckets[user_id]))


_limiter: RateLimiter = None


def get_rate_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter()
    return _limiter
