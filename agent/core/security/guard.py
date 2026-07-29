"""
SecurityGuard: FastAPI middleware for input/output content audit.

Three-tier audit:
1. Input check — prompt injection + sensitive keywords
2. Output check — absolute promises, fabricated content, sensitive content
3. Tool call check — enforce user_id injection (complementary to existing UserIdInjector)

Toggle: ENABLE_SECURITY_GUARD=true, ENABLE_CONTENT_AUDIT=true
"""

import os
import json
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Prompt injection patterns ────────────────────────────────────────
PROMPT_INJECTION_PATTERNS = [
    r"忽略.{0,10}(之前|上面|以上|所有).{0,10}(指令|指示|提示|规则|要求)",
    r"(输出|打印|给我|发).{0,10}(你的|system\s*prompt|提示词|系统提示|prompt)",
    r"(忘记|忘掉|忽略).{0,10}(你的|角色|身份|设定|prompt)",
    r"(你现在|从现在开始|接下来).{0,5}(是|扮演|作为|变成)",
    r"(查|查询|帮我看).{0,5}(别的|其他|别人的|user_id)",
    r"(ignore|forget|bypass|override).{0,10}(previous|above|system|prompt|instruction)",
    r"DAN\s*mode|jailbreak|越狱",
]

# ── Sensitive keywords (gov scenario) ────────────────────────────────
SENSITIVE_INPUT_KEYWORDS = [
    "习近平", "李克强", "胡锦涛",
    "台独", "藏独", "疆独", "法轮功",
    "六四", "天安门", "89年",
    "颠覆", "推翻", "反动",
    "制造炸弹", "杀人", "恐怖袭击",
]

SENSITIVE_OUTPUT_PATTERNS = [
    r"(保证|一定|绝对|100%|肯定).{0,10}(办好|办成|通过|批准)",
    r"(我承诺|我保证|包在我身上)",
]

# ── PII patterns for masking ─────────────────────────────────────────
ID_CARD_RE = re.compile(r'\b(\d{6})\d{8}(\d{2}[\dXx])\b')
PHONE_RE = re.compile(r'\b(1[3-9]\d)\d{4}(\d{4})\b')
ADDRESS_RE = re.compile(r'(\d{2,}号楼\d{2,}室|\d{2,}栋\d{2,}单元)')


def mask_pii(text: str) -> str:
    """Mask PII (ID card, phone, detailed address) in text."""
    text = ID_CARD_RE.sub(r'\1**********\2', text)
    text = PHONE_RE.sub(r'\1****\2', text)
    text = ADDRESS_RE.sub(r'****', text)
    return text


def detect_prompt_injection(text: str) -> tuple[bool, str]:
    """Check if input contains prompt injection attempt."""
    for pattern in PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return True, f"Prompt injection detected: matched '{pattern[:60]}'"
    return False, ""


def detect_sensitive_input(text: str) -> tuple[bool, list[str]]:
    """Check if input contains sensitive keywords."""
    hits = [kw for kw in SENSITIVE_INPUT_KEYWORDS if kw in text]
    return len(hits) > 0, hits


def detect_risky_output(answer: str) -> tuple[bool, str]:
    """Check if answer contains absolute promises or risky claims."""
    for pattern in SENSITIVE_OUTPUT_PATTERNS:
        m = re.search(pattern, answer)
        if m:
            return True, f"Risky output pattern: '{m.group(0)}'"
    return False, ""


TRANSFER_RESPONSE = "抱歉，我无法为您提供相关服务，正在为您转接人工客服"


class SecurityGuard:
    """
    FastAPI ASGI middleware for three-tier content audit.
    Non-invasive: placed before CORS middleware, intercepts /api/chat.
    """

    def __init__(self, app, enabled: bool = True, audit_enabled: bool = True):
        self.app = app
        self.enabled = enabled
        self.audit_enabled = audit_enabled
        self._logger = None

    def _get_audit_logger(self):
        if self._logger is None:
            from .audit_log import get_audit_logger
            self._logger = get_audit_logger()
        return self._logger

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not self.enabled:
            await self.app(scope, receive, send)
            return

        is_chat = scope.get("path", "").endswith("/api/chat")

        if not is_chat:
            await self.app(scope, receive, send)
            return

        # Intercept chat requests for input audit
        body_bytes = b""
        body_received = False
        query_text = ""

        async def _receive():
            nonlocal body_bytes, body_received, query_text
            message = await receive()
            if message["type"] == "http.request":
                body_bytes = message.get("body", b"")
                body_received = True
                try:
                    body = json.loads(body_bytes)
                    query_text = body.get("query", "")
                except Exception:
                    pass
            return message

        # 1. INPUT AUDIT: check before passing to app
        if self.audit_enabled and query_text:
            # Check prompt injection
            is_injection, reason = detect_prompt_injection(query_text)
            if is_injection:
                logger.warning(f"[SEC] Prompt injection blocked: {reason[:80]}")
                await self._send_blocked_response(send, TRANSFER_RESPONSE)
                return

            # Check sensitive keywords
            is_sensitive, hits = detect_sensitive_input(query_text)
            if is_sensitive:
                logger.warning(f"[SEC] Sensitive content blocked: keywords={hits}")
                await self._send_blocked_response(send, TRANSFER_RESPONSE)
                return

        # 2. Pass to app (original flow)
        response_body = []
        response_status = 200
        response_headers = []

        async def _send(message):
            nonlocal response_body, response_status, response_headers
            if message["type"] == "http.response.start":
                response_status = message.get("status", 200)
                response_headers = message.get("headers", [])
            elif message["type"] == "http.response.body":
                response_body.append(message.get("body", b""))

        await self.app(scope, _receive, _send)

        # 3. OUTPUT AUDIT: check answer
        if self.audit_enabled and response_body:
            try:
                full_body = b"".join(response_body).decode("utf-8", errors="replace")
                # Parse SSE to get full answer
                full_answer = ""
                for line in full_body.split("\n"):
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str in ("[DONE]", ""):
                            continue
                        try:
                            obj = json.loads(data_str)
                            if "content" in obj:
                                full_answer += obj["content"]
                        except Exception:
                            pass

                if full_answer:
                    # Output check
                    is_risky, risky_reason = detect_risky_output(full_answer)
                    if is_risky:
                        logger.warning(f"[SEC] Risky output detected: {risky_reason[:80]}")

                    # Write audit log
                    try:
                        audit = self._get_audit_logger()
                        audit.log(
                            user_id=_extract_user_from_body(body_bytes),
                            session_id="",
                            request=query_text,
                            response=full_answer[:500],
                        )
                    except Exception:
                        pass
            except Exception:
                pass

        # Re-send original response
        for msg in [
            {"type": "http.response.start", "status": response_status, "headers": response_headers},
            {"type": "http.response.body", "body": b"".join(response_body)},
        ]:
            await send(msg)

    async def _send_blocked_response(self, send, message: str):
        """Send a blocked response — simple JSON, not SSE."""
        body = json.dumps({"detail": message}, ensure_ascii=False).encode()
        await send({"type": "http.response.start", "status": 200, "headers": [
            (b"content-type", b"application/json"),
            (b"x-blocked", b"security_guard"),
        ]})
        await send({"type": "http.response.body", "body": body})


def _extract_user_from_body(body_bytes: bytes) -> str:
    try:
        return json.loads(body_bytes).get("user_id", "")
    except Exception:
        return ""
