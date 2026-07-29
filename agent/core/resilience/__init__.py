"""
Lightweight resilience: rate limiting, circuit breaking, degradation.

Non-invasive: decorators + FastAPI middleware, zero Agent code changes.
Redis-backed with local LRU fallback.
"""
from .rate_limiter import RateLimiter, rate_limit
from .circuit_breaker import circuit_breaker, get_breaker, get_all_breaker_status, CircuitBreakerError
from .degrade_handler import DegradeHandler, degrade_response

__all__ = [
    "RateLimiter", "rate_limit",
    "circuit_breaker", "get_breaker", "get_all_breaker_status", "CircuitBreakerError",
    "DegradeHandler", "degrade_response",
]
