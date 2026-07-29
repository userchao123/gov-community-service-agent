"""
AuditLogger: structured audit logging for all requests/responses.

Writes to logs/audit.log in JSONL format.
Auto-masks PII (ID cards, phones) in log entries.
Toggle: ENABLE_CONTENT_AUDIT=true
"""

import os
import json
import logging
from datetime import datetime
from typing import Optional

from .guard import mask_pii

logger = logging.getLogger(__name__)

AUDIT_LOG_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "logs", "audit.log"
)


class AuditLogger:
    """Structured audit log for traceability."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    def log(
        self,
        user_id: str = "",
        session_id: str = "",
        request: str = "",
        response: str = "",
        tool_calls: Optional[list] = None,
        metadata: Optional[dict] = None,
    ):
        if not self.enabled:
            return
        try:
            os.makedirs(os.path.dirname(AUDIT_LOG_PATH), exist_ok=True)
            entry = {
                "timestamp": datetime.now().isoformat(),
                "user_id": mask_pii(user_id),
                "session_id": session_id,
                "request": mask_pii(request)[:500],
                "response": mask_pii(response)[:500],
                "tool_calls": tool_calls or [],
                "metadata": metadata or {},
            }
            with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning(f"[AUDIT] Write failed: {e}")


_audit_logger: Optional[AuditLogger] = None


def get_audit_logger() -> AuditLogger:
    global _audit_logger
    if _audit_logger is None:
        enabled = os.getenv("ENABLE_CONTENT_AUDIT", "false").lower() == "true"
        _audit_logger = AuditLogger(enabled=enabled)
    return _audit_logger
