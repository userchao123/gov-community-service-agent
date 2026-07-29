"""
Lightweight post-generation answer guard — validates LLM output before streaming to user.

Checks (all regex/keyword, zero extra LLM cost):
  1. 绝对化承诺 — "保证3天办好", "100%通过"
  2. 编造数字 — 回答中的数量/金额与检索上下文不一致
  3. 敏感泄露 — 身份证号、手机号未被脱敏
  4. 自承幻觉 — "根据我的知识", "我认为", "据我所知"

Toggle: ENABLE_ANSWER_GUARD=true (default on)
"""

import re
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# ── Detection patterns ────────────────────────────────────────────────

ABSOLUTE_PROMISE_PATTERNS = [
    r'(保证|一定|绝对|100%|肯定|必然).{0,10}(办好|办成|通过|批准|搞定)',
    r'(包您|包你|承诺|担保).{0,5}(通过|办好|成功)',
    r'(当天|即刻|立刻|马上).{0,5}(办好|拿证|取)',
]

FABRICATED_SIGNALS = [
    r'根据我的知识', r'据我所知', r'我认为', r'我猜测',
    r'应该可以', r'也许可以', r'大概是', r'可能是\d',
    r'一般来说.{0,5}(是|要|需要)',  # Vague generalization
]

PII_LEAK_PATTERNS = [
    r'\d{17}[\dXx]',  # 18-digit Chinese ID card (no \b — Chinese text has no word boundaries)
    r'(?<!\d)1[3-9]\d{9}(?!\d)',  # Full 11-digit mobile phone
]

TRANSFER_RESPONSE = (
    "抱歉，我暂时无法为您提供准确答案，正在为您转接人工客服。"
    "社区工作人员会在1个工作日内联系您，请保持电话畅通。"
)


# ── Detection functions ───────────────────────────────────────────────

def detect_absolute_promise(answer: str) -> Optional[str]:
    """Check for absolute promises the system cannot fulfill."""
    for pattern in ABSOLUTE_PROMISE_PATTERNS:
        m = re.search(pattern, answer)
        if m:
            return f"绝对化承诺: '{m.group(0)[:60]}'"
    return None


def detect_fabricated_content(answer: str) -> Optional[str]:
    """Check for signals that the LLM is guessing/confabulating."""
    # 1. Meta-cognitive signals (LLM admitting it doesn't know)
    for pattern in FABRICATED_SIGNALS:
        if re.search(pattern, answer):
            return f"不确定表述: '{pattern[:40]}'"

    # 2. Compare phone numbers in answer vs context (if context provided)
    # Check for plausible-but-unverified phone numbers
    unknown_phones = re.findall(
        r'(?:电话|拨打|联系|致电|热线|咨询|打)[：: ]*(\d{3,4}[-]?\d{7,8})', answer
    )
    known_numbers = {"0512-12333", "0512-12345", "0512-12329", "0512-12315", "0512-12366",
                     "12333", "12345", "12329", "12315", "12366", "12348"}
    for phone in unknown_phones:
        if phone not in known_numbers:
            return f"未验证的电话号码: {phone}"

    return None


def detect_pii_leak(answer: str) -> Optional[str]:
    """Check for unmasked personal information."""
    for pattern in PII_LEAK_PATTERNS:
        m = re.search(pattern, answer)
        if m:
            return f"敏感信息泄露: '{m.group(0)[:6]}****'"
    return None


def detect_contradiction(answer: str, contexts: list[str]) -> Optional[str]:
    """
    Lightweight check: does the answer contain specific numbers/quantities
    that appear nowhere in the retrieved context? (Hallucination signal)
    """
    if not contexts:
        return None

    context_text = " ".join(contexts)
    # Extract specific numeric claims from answer
    # e.g. "需要3张照片" → check if "3张照片" or "3张" appears in context
    numeric_claims = re.findall(r'(\d+)\s*(张|份|个|件|元|块|天|月|年|次|万)', answer)
    for num, unit in numeric_claims:
        claim = f"{num}{unit}"
        if claim not in context_text and f"{num} {unit}" not in context_text:
            # Check if it's a common nonspecific number
            if num in ("1", "2", "一", "二"):
                continue  # too common to flag
            return f"可能编造的数字: '{claim}' (检索上下文中未出现)"
    return None


# ── Main guard function ───────────────────────────────────────────────

def validate_answer(
    answer: str,
    contexts: Optional[list[str]] = None,
) -> tuple[bool, str]:
    """
    Validate LLM-generated answer before returning to user.

    Args:
        answer: generated answer text
        contexts: retrieved context chunks (for hallucination cross-check)

    Returns: (pass: bool, reason: str)
        If pass=False, the answer should be blocked and replaced.
    """
    if not os.getenv("ENABLE_ANSWER_GUARD", "true").lower() != "false":
        return True, ""

    checks = [
        ("绝对化承诺", detect_absolute_promise(answer)),
        ("不确定表述", detect_fabricated_content(answer)),
        ("敏感泄露", detect_pii_leak(answer)),
    ]

    if contexts:
        checks.append(("编造检测", detect_contradiction(answer, contexts)))

    for check_name, result in checks:
        if result:
            logger.warning(f"[GUARD] Blocked answer — {check_name}: {result[:100]}")
            return False, f"{check_name}: {result}"

    return True, ""


def is_guard_enabled() -> bool:
    return os.getenv("ENABLE_ANSWER_GUARD", "true").lower() != "false"
