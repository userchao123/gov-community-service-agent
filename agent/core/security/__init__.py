"""
Security guard — input/output content audit, prompt injection detection.

Non-invasive: wraps API route via FastAPI middleware.
To enable:
    from core.security.guard import SecurityGuard
    app.add_middleware(SecurityGuard)

Toggles: ENABLE_SECURITY_GUARD=true, ENABLE_CONTENT_AUDIT=true
"""
from .guard import SecurityGuard
from .audit_log import AuditLogger

__all__ = ["SecurityGuard", "AuditLogger"]
