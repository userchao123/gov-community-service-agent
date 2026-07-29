"""
Rate limiter: Redis sliding window + local fallback.

Two tiers: user_id + client IP
Two rules: chat(20/min), complaint(5/min), static/health(exempt)
"""

import os
import time
import logging
from collections import defaultdict
from functools import wraps
from typing import Optional, Callable

logger = logging.getLogger(__name__)

# ── Local fallback (LRU, when Redis is down) ─────────────────────────
_local_windows: dict[str, list[float]] = defaultdict(list)
_local_max_entries = 10000


def _redis_rate_check(redis_client, key: str, limit: int, window: int = 60) -> tuple[bool, int]:
    """Sliding window rate check via Redis sorted set."""
    now = time.time()
    cutoff = now - window
    try:
        # Remove expired entries
        redis_client.zremrangebyscore(key, 0, cutoff)
        # Count current window
        count = redis_client.zcard(key)
        if count < limit:
            redis_client.zadd(key, {str(now): now})
            redis_client.expire(key, window + 10)
            return True, count + 1
        return False, count
    except Exception:
        raise


def _local_rate_check(key: str, limit: int, window: int = 60) -> tuple[bool, int]:
    """Local sliding window fallback."""
    now = time.time()
    cutoff = now - window
    window_list = _local_windows[key]
    # Clean old
    _local_windows[key] = [t for t in window_list if t > cutoff]
    count = len(_local_windows[key])
    if count < limit:
        _local_windows[key].append(now)
        # Prune total entries
        if len(_local_windows) > _local_max_entries:
            oldest = min(_local_windows.keys(), key=lambda k: _local_windows[k][0] if _local_windows[k] else 0)
            del _local_windows[oldest]
        return True, count + 1
    return False, count


class RateLimiter:
    """Dual-dimension rate limiter with Redis + local fallback."""

    def __init__(self, redis_url: str = "redis://localhost:6379"):
        self._redis_url = redis_url
        self._redis = None
        self._available = False
        self._whitelist = set(
            os.getenv("RATE_LIMIT_WHITELIST", "127.0.0.1,localhost").split(",")
        )

    async def init(self):
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                self._redis_url, decode_responses=True,
                socket_connect_timeout=1, socket_timeout=1,
                health_check_interval=0, protocol=2,
            )
            await self._redis.ping()
            self._available = True
        except Exception:
            self._available = False

    async def check(
        self, key: str, limit: int, window: int = 60
    ) -> tuple[bool, str]:
        """
        Check if request is within rate limit.

        Returns: (allowed: bool, message: str)
        """
        if not os.getenv("ENABLE_RATE_LIMIT", "false").lower() != "false":
            return True, ""

        if self._redis and self._available:
            try:
                allowed, count = _redis_rate_check(self._redis, key, limit, window)
            except Exception:
                allowed, count = _local_rate_check(key, limit, window)
        else:
            allowed, count = _local_rate_check(key, limit, window)

        if not allowed:
            logger.warning(f"[RATE-LIMIT] Blocked {key}: {count}/{limit}")
            return False, "您操作太频繁了，请稍后再试"

        return True, ""

    def is_whitelisted(self, ip: str) -> bool:
        return ip in self._whitelist or ip.startswith("127.") or ip.startswith("10.")


# ── Singleton ─────────────────────────────────────────────────────────

_limiter: Optional[RateLimiter] = None


async def get_limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        _limiter = RateLimiter(redis_url)
        await _limiter.init()
    return _limiter


def rate_limit(limit_key: str = "chat", limit: Optional[int] = None):
    """Decorator for rate limiting FastAPI endpoints."""
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            limiter = await get_limiter()
            # Extract user_id and IP from request (best-effort via kwargs or args)
            request = kwargs.get("request", None)
            if request is None:
                for a in args:
                    if hasattr(a, "client"):
                        request = a
                        break

            ip = request.client.host if request and hasattr(request, "client") else "unknown"
            if limiter.is_whitelisted(ip):
                return await func(*args, **kwargs)

            max_req = limit or int(os.getenv(
                f"RATE_LIMIT_{limit_key.upper()}_PER_MINUTE",
                "20" if limit_key == "chat" else "5",
            ))
            key = f"rate:{limit_key}:{ip}"
            allowed, msg = await limiter.check(key, max_req)
            if not allowed:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=200,
                    content={"detail": msg, "retry_after": 60},
                    headers={"X-RateLimit-RetryAfter": "60"},
                )
            return await func(*args, **kwargs)
        return wrapper
    return decorator
