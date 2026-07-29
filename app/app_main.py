"""
Government Service Multi-Agent System — FastAPI Entry Point

Middleware chain (non-invasive, toggle-controlled):
1. SecurityGuard   — input/output content audit, prompt injection detection
2. CORSMiddleware  — cross-origin support
3. TraceMiddleware — observability trace recording (optional, via .env toggle)

Toggles (all in .env, all default OFF):
ENABLE_SECURITY_GUARD / ENABLE_CONTENT_AUDIT / ENABLE_OBSERVABILITY
ENABLE_BAD_CASE_TAGGING / ENABLE_FALLBACK / ENABLE_RATE_LIMIT
ENABLE_SEMANTIC_CACHE
"""

import sys
import os

# Add agent directory to sys.path
AGENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agent")
sys.path.insert(0, AGENT_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from router import chat
from service.chat_service import init_agent_system


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init agent system, memory, cache, rate limiter."""
    await init_agent_system()

    # Init two-level cache (non-blocking)
    if os.getenv("ENABLE_SEMANTIC_CACHE", "false").lower() == "true":
        try:
            from core.cache import TwoLevelCache
            cache = TwoLevelCache(
                redis_url=os.getenv("REDIS_URL", "redis://localhost:6379"),
                milvus_host=os.getenv("MILVUS_HOST", "localhost"),
                milvus_port=int(os.getenv("MILVUS_PORT", "19530")),
                enabled=True,
            )
            await cache.initialize()
            # Store for use in chat_service
            import core.cache.two_level_cache as tc
            tc._cache_instance = cache
            print("[INIT] [CACHE] Two-level cache initialized")
        except Exception as e:
            print(f"[INIT] [CACHE] Init failed (will skip): {e}")

    yield
    # Shutdown
    pass


app = FastAPI(title="Government Service Multi-Agent API", lifespan=lifespan)


# ── Middleware stacking order (outermost first) ─────────────────────
# SecurityGuard must be OUTERMOST to intercept before anything else
if os.getenv("ENABLE_SECURITY_GUARD", "false").lower() == "true":
    from core.security.guard import SecurityGuard
    audit_enabled = os.getenv("ENABLE_CONTENT_AUDIT", "false").lower() == "true"
    app.add_middleware(SecurityGuard, enabled=True, audit_enabled=audit_enabled)
    print("[INIT] [SEC] SecurityGuard enabled" + (" (with content audit)" if audit_enabled else ""))

# Rate limiter — before CORS, per-IP sliding window
if os.getenv("ENABLE_RATE_LIMIT", "true").lower() != "false":
    from core.resilience.rate_limiter import RateLimiter
    _rate_limiter = RateLimiter()

    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.responses import JSONResponse

    class RateLimitMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            if request.url.path == "/api/chat":
                import asyncio as _asyncio
                # Ensure limiter is initialized
                if not _rate_limiter._available:
                    try:
                        await _rate_limiter.init()
                    except Exception:
                        pass
                ip = request.client.host if request.client else "unknown"
                if not _rate_limiter.is_whitelisted(ip):
                    limit = int(os.getenv("RATE_LIMIT_CHAT_PER_MINUTE", "20"))
                    allowed, msg = await _rate_limiter.check(f"rate:chat:{ip}", limit)
                    if not allowed:
                        return JSONResponse(status_code=200, content={"detail": msg})
            return await call_next(request)

    app.add_middleware(RateLimitMiddleware)
    print(f"[INIT] [RATE-LIMIT] Enabled: {os.getenv('RATE_LIMIT_CHAT_PER_MINUTE', '20')}/min")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# TraceMiddleware (innermost — captures actual response)
if os.getenv("ENABLE_OBSERVABILITY", "false").lower() == "true":
    from core.observability.trace_middleware import TraceMiddleware
    app.add_middleware(TraceMiddleware, enabled=True)
    print("[INIT] [OBS] TraceMiddleware enabled")

# ResilienceMiddleware — outermost, catches all unhandled errors
if os.getenv("ENABLE_RESILIENCE", "true").lower() != "false":
    from resilience_middleware import ResilienceMiddleware, add_health_endpoint
    app.add_middleware(ResilienceMiddleware, enabled=True)
    add_health_endpoint(app)
    print("[INIT] [RESILIENCE] Global exception handler enabled")

# Routes
app.include_router(chat.router, prefix="/api")


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "5001"))
    uvicorn.run("app_main:app", host="0.0.0.0", port=port, reload=True)
