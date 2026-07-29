"""
Tool call retry with graceful degradation.

Usage as decorator:
    @retry_tool_call(max_retries=1)
    async def my_tool(): ...

Failure degrades to a predefined fallback message per tool category.
"""

import os
import asyncio
import functools
import logging

logger = logging.getLogger(__name__)

# ── Fallback messages per tool category ──────────────────────────────
FALLBACK_MESSAGES = {
    "business": "暂时无法查询您的办件信息，为您解答通用政策问题。您也可以稍后再试或前往市民之家现场查询。",
    "knowledge": "当前咨询人数较多，正在为您转接人工客服。",
    "appointment": "暂时无法完成在线预约，建议您拨打12345市民服务热线或前往就近政务大厅现场预约。",
    "general": "系统暂时繁忙，请稍后再试。如需紧急帮助，请拨打12345市民服务热线。",
}

TOOL_CATEGORIES = {
    "query_user_records": "business",
    "query_user_appointments": "business",
    "query_user_history": "business",
    "create_complaint_ticket": "business",
    "get_required_materials": "business",
    "search_policy_docs": "knowledge",
    "query_knowledge_graph": "knowledge",
    "search_matter_catalog": "knowledge",
    "get_available_services": "appointment",
    "create_appointment": "appointment",
    "pre_check_materials": "business",
}


def get_fallback_message(tool_name: str) -> str:
    """Get fallback message for a given tool category."""
    category = TOOL_CATEGORIES.get(tool_name, "general")
    return FALLBACK_MESSAGES.get(category, FALLBACK_MESSAGES["general"])


def retry_tool_call(max_retries: int = 1, delay_seconds: float = 1.0):
    """
    Decorator: retry a sync/async function on failure, then return fallback.

    Usage:
        @retry_tool_call(max_retries=1)
        def my_tool(param):
            ...
    """
    def decorator(func):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            last_error = None
            enabled = os.getenv("ENABLE_FALLBACK", "false").lower() == "true"

            attempts = max_retries + 1 if enabled else 1
            for attempt in range(attempts):
                try:
                    if asyncio.iscoroutinefunction(func):
                        return await func(*args, **kwargs)
                    else:
                        return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    logger.warning(
                        f"[FALLBACK] Tool '{func.__name__}' attempt {attempt+1}/{attempts} failed: {e}"
                    )
                    if attempt < attempts - 1:
                        await asyncio.sleep(delay_seconds)

            # All retries exhausted
            func_name = getattr(func, '__name__', 'unknown')
            fallback = get_fallback_message(func_name)
            logger.error(f"[FALLBACK] Tool '{func_name}' failed after {attempts} attempts: {last_error}")
            return fallback

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            # For sync tools, wrapped by langchain's run_in_executor
            last_error = None
            enabled = os.getenv("ENABLE_FALLBACK", "false").lower() == "true"
            attempts = max_retries + 1 if enabled else 1
            for attempt in range(attempts):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < attempts - 1:
                        import time
                        time.sleep(delay_seconds)

            func_name = getattr(func, '__name__', 'unknown')
            return get_fallback_message(func_name)

        # Return async if func is async, else sync
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator
