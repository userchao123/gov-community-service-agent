"""
Human handoff & fallback mechanism for government service multi-agent system.

Triggers:
  1. User explicitly requests human: "转人工", "找客服", "人工服务", etc.
  2. Consecutive unresolved rounds: 2 consecutive "不对/没解决" responses
  3. Low confidence: vector similarity < threshold AND graph also empty
  4. Sensitive/complex: "举报", "投诉", "行政复议", etc.
  5. System exception: LLM failure, core tools unavailable

Integration: pre-check in Orchestrator.route() before normal routing.
Non-invasive: does not modify any Agent code.

Toggles (in .env):
  ENABLE_HUMAN_TRANSFER=true
  HUMAN_TRANSFER_MAX_FAILED_ROUNDS=2
  HUMAN_TRANSFER_MIN_SIMILARITY=0.6
"""

import os
import re
import json
import random
import logging
from typing import Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)

# ── Trigger keyword lists ────────────────────────────────────────────

EXPLICIT_TRANSFER_KEYWORDS = [
    "转人工", "找客服", "人工服务", "我要投诉", "人工客服",
    "接人工", "转接线员", "帮我转人工", "叫人来",
]

UNRESOLVED_KEYWORDS = [
    "不对", "不是", "没解决", "答非所问", "你理解错了",
    "还是不对", "再查一下", "说错了", "搞错了", "又错了",
]

SENSITIVE_KEYWORDS = [
    "举报", "投诉", "上访", "行政复议", "行政诉讼",
    "信访", "检举", "控告", "申诉", "维权",
]

FALLBACK_RESPONSE_TEMPLATE = (
    "您的工单已提交，工单号：{ticket_id}，社区工作人员会在 1 个工作日内联系您，"
    "请保持电话畅通。如需补充信息可以直接留言，我们会同步给工作人员。"
)


# ── Trigger detection ─────────────────────────────────────────────────

def detect_explicit_transfer(message: str) -> bool:
    """User explicitly asks for human agent."""
    return any(kw in message for kw in EXPLICIT_TRANSFER_KEYWORDS)


def detect_unresolved(consecutive_unresolved: int, messages: Optional[list] = None) -> bool:
    """User has had N consecutive unresolved rounds."""
    max_rounds = int(os.getenv("HUMAN_TRANSFER_MAX_FAILED_ROUNDS", "2"))

    # Check metadata counter first
    if consecutive_unresolved >= max_rounds:
        return True

    # Also check message history for consecutive "未解决" patterns
    if messages:
        count = 0
        # Only look at USER messages, skip assistant messages
        for msg in reversed(messages[-6:]):
            content = ""
            role = ""
            if isinstance(msg, tuple):
                role = msg[0]  # ("user", "text") or ("assistant", "text")
                content = str(msg[1]) if len(msg) > 1 else ""
            elif hasattr(msg, "type"):
                # LangChain BaseMessage: type = "human" | "ai" | "system"
                role = msg.type
                content = str(msg.content) if hasattr(msg, "content") else ""
            elif hasattr(msg, "content"):
                content = str(msg.content)
                role = "ai" if hasattr(msg, "tool_calls") else "human"
            else:
                continue

            # Skip assistant/ai messages, only count user messages
            if role in ("assistant", "ai", "system"):
                continue

            if any(kw in content for kw in UNRESOLVED_KEYWORDS):
                count += 1
                if count >= max_rounds:
                    return True
            else:
                # Non-unresolved user message resets the counter
                count = 0
    return False


def detect_low_confidence(
    vector_similarity: Optional[float], graph_result: Optional[str]
) -> bool:
    """Retrieval confidence is too low."""
    threshold = float(os.getenv("HUMAN_TRANSFER_MIN_SIMILARITY", "0.6"))
    vec_low = vector_similarity is not None and vector_similarity < threshold
    graph_empty = graph_result is None or "未找到" in str(graph_result) or "未查询到" in str(graph_result)
    return vec_low and graph_empty


def detect_sensitive(message: str) -> bool:
    """Message contains sensitive/complex keywords."""
    return any(kw in message for kw in SENSITIVE_KEYWORDS)


def should_transfer(
    message: str,
    consecutive_unresolved: int = 0,
    messages: Optional[list] = None,
    vector_similarity: Optional[float] = None,
    graph_result: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Determine if this turn should trigger human handoff.

    Returns: (should_transfer, reason_string)
    """
    if not _is_enabled():
        return False, ""

    if detect_explicit_transfer(message):
        return True, "用户主动要求转人工"
    if detect_unresolved(consecutive_unresolved, messages):
        return True, f"连续 {consecutive_unresolved or 'N'} 轮未解决"
    if detect_low_confidence(vector_similarity, graph_result):
        return True, "检索置信度过低"
    if detect_sensitive(message):
        return True, "敏感/复杂问题"

    return False, ""


def is_transferred(session_state: dict) -> bool:
    """Check if this session is already in transferred state."""
    return session_state.get("is_human_transferred", False)


def detect_ticket_in_history(messages: list) -> Optional[str]:
    """
    Check if conversation history already contains a ticket response.
    Returns ticket_id if found, None otherwise.
    """
    import re
    for msg in reversed(messages[-4:]):  # Check last 4 messages
        content = ""
        if isinstance(msg, tuple):
            content = str(msg[1]) if len(msg) > 1 else ""
        elif hasattr(msg, "content"):
            content = str(msg.content)
        match = re.search(r'GD\d{12}', content)
        if match:
            return match.group(0)
    return None


# ── Session state tracking ───────────────────────────────────────────

def check_unresolved(user_message: str) -> bool:
    """Check if a single user message indicates the previous answer was wrong."""
    return any(kw in user_message for kw in UNRESOLVED_KEYWORDS)


# ── Ticket generation ─────────────────────────────────────────────────

def generate_ticket_id() -> str:
    """Generate ticket ID: GD{YYYYMMDD}{4-digit random}"""
    date_part = datetime.now().strftime("%Y%m%d")
    rand_part = f"{random.randint(0, 9999):04d}"
    return f"GD{date_part}{rand_part}"


def build_ticket(
    user_id: str,
    session_id: str,
    question: str,
    ticket_type: str = "normal",
    recent_messages: Optional[list] = None,
    record_id: Optional[str] = None,
) -> dict:
    """
    Build a structured ticket record.

    Args:
        user_id: user identifier
        session_id: session identifier
        question: user's current question (summary)
        ticket_type: normal / complaint / system
        recent_messages: last 3 conversation turns for context
        record_id: associated business record ID (for complaint tickets)

    Returns: dict with ticket data
    """
    ticket_id = generate_ticket_id()

    summary = question[:500]
    if recent_messages:
        # Append last 3 turns as summary context
        extra = " | ".join(
            f"{m.get('role','?')}: {str(m.get('content',''))[:100]}"
            for m in recent_messages[-6:]  # last 3 user-assistant pairs
        )
        summary = f"{question[:300]} || 最近对话: {extra}"

    return {
        "ticket_id": ticket_id,
        "user_id": user_id,
        "session_id": session_id,
        "question": summary[:1000],
        "type": ticket_type,
        "status": "pending",
        "record_id": record_id or "",
        "created_at": datetime.now().isoformat(),
    }


def get_fallback_response(ticket_id: str) -> str:
    """Get the standard fallback response message."""
    template = os.getenv(
        "HUMAN_RESPONSE_TEXT",
        FALLBACK_RESPONSE_TEMPLATE,
    )
    return template.format(ticket_id=ticket_id)


# ── System exception fallback ────────────────────────────────────────

def system_exception_ticket(user_id: str, session_id: str, error_msg: str) -> dict:
    """Generate a system exception ticket when LLM/tools fail."""
    return build_ticket(
        user_id=user_id,
        session_id=session_id,
        question=f"[系统异常] {error_msg[:200]}",
        ticket_type="system",
    )


# ── Config ────────────────────────────────────────────────────────────

def _is_enabled() -> bool:
    return os.getenv("ENABLE_HUMAN_TRANSFER", "true").lower() == "true"
