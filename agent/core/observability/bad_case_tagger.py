"""
BadCaseTagger: auto-detect and label anomalous conversation turns.

Tags: tool_call_failed, human_transfer, fallback_triggered, low_confidence, sensitive_blocked
Writes tagged cases to: logs/bad_cases.log
Toggle: ENABLE_BAD_CASE_TAGGING=true
"""

import os
import json
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

BAD_CASE_LOG = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "logs", "bad_cases.log"
)

LOW_CONFIDENCE_PATTERNS = [
    "可能", "大概", "建议您", "您可以尝试", "不一定", "不确定",
    "暂时无法", "无法准确", "转接人工", "建议咨询", "具体以",
    "以实际为准", "仅供参考", "建议拨打", "建议前往",
]


class BadCaseTagger:
    """Auto-detect bad cases and write to structured log."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    def tag_tool_failure(self, trace_id: str, user_id: str, query: str, tool_name: str, error: str):
        if not self.enabled:
            return
        self._write(trace_id, user_id, query, "tool_call_failed",
                   f"Tool '{tool_name}' failed: {error[:120]}")

    def tag_human_transfer(self, trace_id: str, user_id: str, query: str, reason: str = ""):
        if not self.enabled:
            return
        self._write(trace_id, user_id, query, "human_transfer",
                   f"Transfer triggered: {reason}" if reason else "Transfer triggered")

    def tag_fallback(self, trace_id: str, user_id: str, query: str, component: str):
        if not self.enabled:
            return
        self._write(trace_id, user_id, query, "fallback_triggered",
                   f"Component '{component}' degraded to fallback")

    def tag_low_confidence(self, trace_id: str, user_id: str, query: str, answer: str):
        if not self.enabled:
            return
        hits = [p for p in LOW_CONFIDENCE_PATTERNS if p in answer]
        if len(hits) >= 2:
            self._write(trace_id, user_id, query, "low_confidence",
                       f"Answer contains {len(hits)} uncertainty markers: {', '.join(hits[:3])}")

    def tag_sensitive_blocked(self, trace_id: str, user_id: str, query: str, reason: str):
        if not self.enabled:
            return
        self._write(trace_id, user_id, query, "sensitive_blocked", reason)

    def _write(self, trace_id: str, user_id: str, query: str, tag: str, detail: str):
        try:
            os.makedirs(os.path.dirname(BAD_CASE_LOG), exist_ok=True)
            entry = {
                "timestamp": datetime.now().isoformat(),
                "trace_id": trace_id,
                "user_id": user_id,
                "query": query[:200],
                "tag": tag,
                "detail": detail,
            }
            with open(BAD_CASE_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning(f"[BAD-CASE] Failed to write: {e}")

    @classmethod
    def detect_low_confidence(cls, answer: str) -> bool:
        """Check if answer has low confidence signal — used by callers."""
        hits = [p for p in LOW_CONFIDENCE_PATTERNS if p in answer]
        return len(hits) >= 2


# Module-level singleton
_tagger: Optional[BadCaseTagger] = None


def get_tagger() -> BadCaseTagger:
    global _tagger
    if _tagger is None:
        enabled = os.getenv("ENABLE_BAD_CASE_TAGGING", "false").lower() == "true"
        _tagger = BadCaseTagger(enabled=enabled)
    return _tagger
