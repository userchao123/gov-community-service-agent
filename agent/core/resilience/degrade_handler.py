"""
Multi-level degradation: cache → single-source retrieval → FAQ → human handoff.

Priority order (high to low):
  1. Return cached/partial result if available
  2. Fallback to FAQ fixed answers
  3. Trigger human handoff with ticket
"""

import os
import json
import logging
import asyncio
from typing import Optional
from functools import lru_cache

logger = logging.getLogger(__name__)

# ── Local LRU cache (Redis fallback) ─────────────────────────────────
_local_cache: dict[str, str] = {}
_local_cache_max = int(os.getenv("LOCAL_CACHE_SIZE", "1000"))


def local_cache_get(key: str) -> Optional[str]:
    if key in _local_cache:
        # Move to front (simple LRU)
        val = _local_cache.pop(key)
        _local_cache[key] = val
        return val
    return None


def local_cache_set(key: str, value: str):
    if len(_local_cache) >= _local_cache_max:
        oldest = next(iter(_local_cache))
        del _local_cache[oldest]
    _local_cache[key] = value


# ── FAQ fallback loader ───────────────────────────────────────────────

@lru_cache(maxsize=1)
def _load_faq_fallback() -> dict:
    """Load FAQ as fallback lookup: question_normalized → answer."""
    faq_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))),
        "config", "hot_faq.json",
    )
    if not os.path.exists(faq_path):
        return {}
    with open(faq_path, "r", encoding="utf-8") as f:
        faqs = json.load(f)
    lookup = {}
    for faq in faqs:
        q = faq["question"]
        lookup[q] = faq["answer"]
    return lookup


# ── Degrade response templates ────────────────────────────────────────

DEGRADE_TEMPLATES = {
    "llm": "系统当前繁忙，已为您查找相关资料。如需进一步帮助，可拨打12345咨询。",
    "milvus": "系统暂无法查询详细文档，已为您转接社区人工服务。",
    "neo4j": "知识图谱查询暂时不可用，已根据已有信息为您回答。如需更详细信息，建议咨询社区工作人员。",
    "mysql": "系统暂时无法查询您的业务信息，请稍后重试或前往社区窗口查询。",
    "redis": "系统缓存暂时异常，已为您切换到正常服务模式。",
    "full_outage": "系统暂时繁忙，已为您生成人工工单，工作人员会尽快联系您。",
}

FALLBACK_TICKET_ID = None  # Set by human_handoff on ticket creation


class DegradeHandler:
    """Handles multi-level degradation for each dependency."""

    def __init__(self):
        self._local_cache = _local_cache

    def degrade_llm(self, query: str) -> str:
        """LLM failed → try FAQ → transfer."""
        faq = _load_faq_fallback()
        # Simple keyword match
        for faq_q, faq_a in faq.items():
            if any(kw in query for kw in faq_q[:6].replace("？", "")):
                return faq_a[:500]
        return self._human_fallback("llm")

    def degrade_milvus(self, query: str) -> Optional[str]:
        """Milvus failed → use BM25 only (handled at retrieval level)."""
        return None  # Signal to caller: use BM25 single-source

    def degrade_neo4j(self) -> str:
        """Neo4j failed → RAG only (handled at Agent level)."""
        return DEGRADE_TEMPLATES["neo4j"]

    def degrade_mysql(self) -> str:
        """MySQL failed → guide user to offline channel."""
        return "系统暂时无法查询您的业务信息，建议您前往就近社区窗口或拨打12345热线查询。"

    def degrade_redis(self) -> str:
        """Redis failed → use local cache."""
        logger.info("[DEGRADE] Redis unavailable, using local LRU cache")
        return ""  # Empty = silently switch to local

    def full_outage(self) -> str:
        """Complete system failure → generate ticket + polite message."""
        # Generate emergency ticket
        try:
            from core.human_handoff import generate_ticket_id, get_fallback_response
            ticket_id = generate_ticket_id()
            return get_fallback_response(ticket_id)
        except Exception:
            return "系统暂时繁忙，已为您记录问题。请拨打12345或前往就近社区窗口，工作人员会尽快协助您。"

    @staticmethod
    def _human_fallback(source: str) -> str:
        logger.warning(f"[DEGRADE] Triggering human fallback from: {source}")
        return DEGRADE_TEMPLATES.get(source, DEGRADE_TEMPLATES["full_outage"])


# ── Singleton ─────────────────────────────────────────────────────────

_handler: Optional[DegradeHandler] = None


def get_degrade_handler() -> DegradeHandler:
    global _handler
    if _handler is None:
        _handler = DegradeHandler()
    return _handler


def degrade_response(source: str, query: str = "") -> str:
    """Convenience: get degrade response for a specific source."""
    handler = get_degrade_handler()
    handlers = {
        "llm": lambda: handler.degrade_llm(query),
        "milvus": lambda: handler.degrade_milvus(query) or DEGRADE_TEMPLATES["milvus"],
        "neo4j": lambda: handler.degrade_neo4j(),
        "mysql": lambda: handler.degrade_mysql(),
        "redis": lambda: handler.degrade_redis(),
        "full_outage": lambda: handler.full_outage(),
    }
    fn = handlers.get(source, lambda: handler.full_outage())
    return fn()
