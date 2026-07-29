"""
Fallback & resilience — retry, degrade, rate-limit.

Non-invasive: function decorators + simple middleware.
Toggles: ENABLE_FALLBACK=true, ENABLE_RATE_LIMIT=true
"""
from .retry import retry_tool_call
from .rate_limiter import RateLimiter, get_rate_limiter

__all__ = ["retry_tool_call", "RateLimiter", "get_rate_limiter"]
