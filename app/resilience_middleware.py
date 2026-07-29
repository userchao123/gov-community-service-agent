"""
Global exception middleware for FastAPI — catches all unhandled errors.

Integrates with:
  - Circuit breaker status tracking
  - Degrade handler for graceful responses
  - Trace/bad_case observability
"""

import os
import sys
import json
import traceback
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class ResilienceMiddleware:
    """
    FastAPI ASGI middleware: catches all exceptions, returns graceful responses.

    Never exposes stack traces, error codes, or internal details to users.
    All errors are logged with request context for debugging.
    """

    def __init__(self, app, enabled: bool = True):
        self.app = app
        self.enabled = enabled

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        if not self.enabled:
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path == "/api/health" or path.startswith("/docs") or path.startswith("/openapi"):
            await self.app(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        except Exception as exc:
            error_id = datetime.now().strftime("%Y%m%d%H%M%S%f")[:16]
            logger.error(f"[RESILIENCE] Unhandled error id={error_id} path={path}: {exc}")
            logger.error(f"[RESILIENCE] Traceback: {traceback.format_exc()[:500]}")

            # Record to bad case if available
            try:
                from core.observability.bad_case_tagger import get_tagger
                tagger = get_tagger()
                tagger.tag_fallback(error_id, "", f"{path}:{type(exc).__name__}", "system_exception")
            except Exception:
                pass

            # Build graceful response
            try:
                from core.resilience.degrade_handler import degrade_response
                body = degrade_response("full_outage")
            except Exception:
                body = "系统暂时繁忙，请稍后重试或拨打12345咨询。"

            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"content-type", b"application/json; charset=utf-8"),
                    (b"x-error-id", error_id.encode()),
                ],
            })
            await send({
                "type": "http.response.body",
                "body": json.dumps({"detail": body}, ensure_ascii=False).encode(),
            })


def add_health_endpoint(app):
    """Add /api/health endpoint with breaker status."""
    from fastapi import FastAPI

    @app.get("/api/health")
    async def health_check():
        status = {"status": "ok", "timestamp": datetime.now().isoformat()}
        try:
            from core.resilience.circuit_breaker import get_all_breaker_status
            status["circuit_breakers"] = get_all_breaker_status()
        except Exception:
            pass
        return status
