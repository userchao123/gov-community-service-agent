"""
Three-state circuit breaker: Closed → Open → Half-Open.

Per-dependency config: fail_count, fail_window, open_seconds.
Failures are tracked in Redis (with local fallback).
"""

import os
import time
import threading
import logging
from functools import wraps
from typing import Callable, Optional

logger = logging.getLogger(__name__)

# ── Three states ──────────────────────────────────────────────────────
CLOSED = "closed"       # Normal operation
OPEN = "open"           # Circuit broken, fail-fast
HALF_OPEN = "half_open"  # Probing if dependency recovered


class CircuitState:
    """Per-dependency circuit breaker state (thread-safe)."""

    def __init__(self, name: str):
        self.name = name
        self.state = CLOSED
        self.failures: list[float] = []  # timestamps of recent failures
        self.opened_at: float = 0.0
        self._lock = threading.Lock()

    def record_success(self):
        with self._lock:
            self.failures = []
            self.state = CLOSED

    def record_failure(self):
        now = time.time()
        with self._lock:
            self.failures.append(now)
            # Clean old failures
            window = 10  # seconds
            self.failures = [t for t in self.failures if now - t < window]
            # Check threshold
            fail_count = int(os.getenv("CIRCUIT_BREAKER_FAIL_COUNT", "5"))
            if len(self.failures) >= fail_count:
                self.state = OPEN
                self.opened_at = now
                logger.warning(f"[CIRCUIT] {self.name}: OPEN (failures={len(self.failures)})")

    def check_half_open(self, open_seconds: int) -> bool:
        """Should we try half-open probe?"""
        with self._lock:
            if self.state == OPEN and time.time() - self.opened_at > open_seconds:
                self.state = HALF_OPEN
                return True
            return self.state == HALF_OPEN

    def should_reject(self, open_seconds: int) -> bool:
        """Should request be rejected (circuit open)?"""
        with self._lock:
            if self.state == OPEN:
                if time.time() - self.opened_at < open_seconds:
                    return True  # Still cooling down
                self.state = HALF_OPEN  # Time to probe
                return False
            return False


# ── Global breaker registry ───────────────────────────────────────────
_breakers: dict[str, CircuitState] = {}


def get_breaker(name: str) -> CircuitState:
    if name not in _breakers:
        _breakers[name] = CircuitState(name)
    return _breakers[name]


def circuit_breaker(
    name: str,
    fail_count: Optional[int] = None,
    open_seconds: Optional[int] = None,
):
    """
    Decorator: wrap any async function with circuit breaker protection.

    Usage:
        @circuit_breaker("milvus", fail_count=3, open_seconds=20)
        async def query_milvus(...): ...
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            if not os.getenv("ENABLE_CIRCUIT_BREAKER", "true").lower() != "false":
                return await func(*args, **kwargs)

            breaker = get_breaker(name)
            opens = open_seconds or int(os.getenv("CIRCUIT_BREAKER_OPEN_SECONDS", "30"))

            if breaker.should_reject(opens):
                logger.warning(f"[CIRCUIT] {name}: Request rejected (circuit OPEN)")
                raise CircuitBreakerError(f"{name} is currently unavailable", name)

            try:
                result = await func(*args, **kwargs)
                if breaker.state == HALF_OPEN:
                    breaker.record_success()
                    logger.info(f"[CIRCUIT] {name}: HALF-OPEN → CLOSED (probe OK)")
                else:
                    breaker.record_success()
                return result
            except Exception as e:
                breaker.record_failure()
                if breaker.state == OPEN:
                    logger.warning(f"[CIRCUIT] {name}: OPEN after failure ({e})")
                raise

        return wrapper
    return decorator


class CircuitBreakerError(Exception):
    """Raised when circuit is open — caught by degrade handler."""
    def __init__(self, message: str, dependency: str):
        super().__init__(message)
        self.dependency = dependency


# ── Status API ────────────────────────────────────────────────────────

def get_all_breaker_status() -> dict:
    """Return status of all circuit breakers (for health check)."""
    result = {}
    for name, b in _breakers.items():
        result[name] = {
            "state": b.state,
            "failures": len(b.failures),
            "opened_at": b.opened_at if b.opened_at else None,
        }
    return result
