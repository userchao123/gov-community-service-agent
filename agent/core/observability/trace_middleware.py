"""
TraceMiddleware: non-invasive observability for every conversation turn.

Records: routing result, tool calls, cost, latency, business metrics.
Writes to: structured JSONL log at logs/traces.jsonl
Toggle: ENABLE_OBSERVABILITY=true
"""

import os
import json
import time
import uuid
import logging
from typing import Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

TRACE_LOG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "logs", "traces.jsonl"
)


class TraceContext:
    """Per-turn trace context, propagated through the request lifecycle."""
    __slots__ = (
        "trace_id", "user_id", "session_id", "start_time", "first_token_time",
        "routing_agent", "routing_latency_ms", "tool_calls", "input_tokens",
        "output_tokens", "total_latency_ms", "cache_hit", "human_transfer",
        "fallback_triggered", "bad_case_tags", "errors",
    )

    def __init__(self, user_id: str = "", session_id: str = ""):
        self.trace_id = str(uuid.uuid4())[:12]
        self.user_id = user_id
        self.session_id = session_id
        self.start_time = time.time()
        self.first_token_time: Optional[float] = None
        self.routing_agent: str = ""
        self.routing_latency_ms: float = 0.0
        self.tool_calls: list[dict] = []
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.total_latency_ms: float = 0.0
        self.cache_hit: bool = False
        self.human_transfer: bool = False
        self.fallback_triggered: bool = False
        self.bad_case_tags: list[str] = []
        self.errors: list[str] = []

    def record_routing(self, agent: str, latency_ms: float):
        self.routing_agent = agent
        self.routing_latency_ms = latency_ms

    def record_tool_call(self, name: str, args: dict, result: str, latency_ms: float, success: bool):
        self.tool_calls.append({
            "name": name,
            "args": str(args)[:200],
            "result": str(result)[:200],
            "latency_ms": round(latency_ms, 2),
            "success": success,
        })

    def record_first_token(self):
        if self.first_token_time is None:
            self.first_token_time = time.time()

    def finalize(self) -> dict:
        self.total_latency_ms = round((time.time() - self.start_time) * 1000, 2)
        if self.first_token_time:
            ttft = round((self.first_token_time - self.start_time) * 1000, 2)
        else:
            ttft = 0

        summary = {
            "trace_id": self.trace_id,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "timestamp": datetime.now().isoformat(),
            "routing_agent": self.routing_agent,
            "routing_latency_ms": self.routing_latency_ms,
            "tool_calls": self.tool_calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_latency_ms": self.total_latency_ms,
            "ttft_ms": ttft,
            "cache_hit": self.cache_hit,
            "human_transfer": self.human_transfer,
            "fallback_triggered": self.fallback_triggered,
            "bad_case_tags": self.bad_case_tags,
            "errors": self.errors,
        }
        return summary

    def write(self):
        """Write trace to JSONL log file."""
        try:
            os.makedirs(os.path.dirname(TRACE_LOG_PATH), exist_ok=True)
            summary = self.finalize()
            with open(TRACE_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(summary, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning(f"[TRACE] Failed to write trace log: {e}")


class TraceMiddleware:
    """
    Non-invasive trace middleware for FastAPI.
    Injects TraceContext into request.state.trace, wraps the response.
    """

    def __init__(self, app, enabled: bool = True):
        self.app = app
        self.enabled = enabled

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return

        # Only wrap chat endpoint
        if scope.get("path", "").endswith("/api/chat"):
            # Extract user info from request body for context (best-effort)
            trace_ctx = None

            async def _receive():
                nonlocal trace_ctx
                message = await receive()
                if message["type"] == "http.request":
                    try:
                        body = json.loads(message.get("body", b"{}"))
                        trace_ctx = TraceContext(
                            user_id=body.get("user_id", ""),
                            session_id=body.get("session_id", ""),
                        )
                    except Exception:
                        trace_ctx = TraceContext()
                return message

            # Run the request
            start = time.time()
            await self.app(scope, _receive, send)

            if trace_ctx:
                trace_ctx.total_latency_ms = round((time.time() - start) * 1000, 2)
                trace_ctx.write()
        else:
            await self.app(scope, receive, send)
