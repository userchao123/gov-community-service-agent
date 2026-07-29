"""
Lightweight query rewriting — zero LLM cost, rule-based only.

Two operations:
  1. Pronoun/omission completion: "多久能办好" → "身份证到期换领 多久能办好"
  2. Colloquial normalization: "换身份证" → "身份证到期换领"

Principle: rewritten query is used ONLY for retrieval. Original query goes to LLM untouched.
"""

import os
import re
import logging
import contextvars
from typing import Optional

logger = logging.getLogger(__name__)

# Context variable — set by chat_service before each Agent invocation,
# read by vector_tool during retrieval. Thread-safe, async-safe.
_current_session_id: contextvars.ContextVar[str] = contextvars.ContextVar(
    "session_id", default=""
)


def set_current_session(session_id: str):
    """Called by chat_service before invoking Agent workflow."""
    _current_session_id.set(session_id)


def get_current_session() -> str:
    """Called by vector_tool during retrieval to get session_id."""
    return _current_session_id.get("")

# ── Pronoun/omission triggers (短问句 + 指代词) ──────────────────────

PRONOUN_TRIGGERS = [
    "多久", "在哪", "哪里", "什么材料", "要带什么", "准备什么",
    "怎么办", "怎么弄", "周末", "上班吗", "这个", "那个", "它",
    "多少钱", "能不能", "可以吗",
    "要什么", "要啥", "带什么", "带啥", "几天",
    "上次", "之前", "前面", "刚才", "上次那个", "之前那个",
    "还要什么", "还需要", "然后呢", "还有吗",
]

# ── Matter keyword detection ─────────────────────────────────────────

MATTER_KEYWORDS = {
    "身份证到期换领": ["身份证", "换身份证", "身份证到期", "身份证过期", "身份证快过期"],
    "身份证补办": ["身份证丢", "补办身份证", "身份证掉了", "身份证不见了"],
    "社保参保证明打印": ["社保证明", "打印社保", "社保凭证", "打社保证明"],
    "社保卡补办": ["社保卡丢", "补办社保卡", "社保卡掉了"],
    "灵活就业社保参保": ["灵活就业", "个人交社保", "自己交社保"],
    "养老金资格认证": ["养老金", "养老认证", "退休认证"],
    "社保跨省转移": ["社保转移", "社保转", "跨省转"],
    "居民医保缴费": ["居民医保", "医保缴费", "医保交费"],
    "失业金领取": ["失业金", "失业", "失业补助"],
    "生育险报销": ["生育险", "生育报销", "生娃报销"],
    "公积金租房提取": ["租房提取", "租房公积金"],
    "公积金贷款材料": ["公积金贷款", "贷款需要什么", "贷款材料"],
    "公积金离职提取": ["离职公积金", "离职提取公积金"],
    "购房提取公积金": ["买房提取", "购房提取公积金"],
    "户口迁移": ["户口迁移", "迁户口", "转户口"],
    "居住证办理": ["居住证", "办居住证"],
    "无犯罪记录证明": ["无犯罪", "无犯罪记录"],
    "护照办理": ["护照", "办护照", "出入境"],
    "房产证办理": ["房产证", "办房产证", "不动产权证"],
    "二手房过户": ["二手房", "过户"],
    "不动产登记证明": ["不动产", "不动产证明"],
    "个体户营业执照办理": ["营业执照", "个体户执照", "办执照"],
    "营业执照变更": ["执照变更", "变更地址"],
    "食品经营许可证办理": ["食品经营", "餐饮许可证"],
    "个税完税证明": ["个税", "完税证明", "纳税记录"],
    "代开发票": ["代开发票", "发票代开"],
    "契税缴纳": ["契税", "买房税"],
    "老年人优待证办理": ["老年证", "老年优待证"],
    "低保申请": ["低保", "困难补助"],
    "高龄津贴申请": ["高龄津贴", "高龄补贴"],
    "残疾人证办理": ["残疾人证", "残疾证"],
    "居住证明开具": ["居住证明"],
    "犬证办理": ["狗证", "犬证", "养狗"],
    "失业登记": ["失业登记"],
    "窗口预约": ["预约", "取号"],
    "联系网格员": ["网格员"],
    "社区办公时间": ["办公时间", "上班时间", "几点上班", "周末上班"],
    "材料代收": ["材料代收", "交材料到社区"],
    "上门服务": ["上门", "行动不便"],
}

# ── Synonym map (colloquial → formal) ────────────────────────────────

SYNONYMS = [
    ("换身份证", "身份证到期换领"),
    ("补身份证", "身份证补办"),
    ("打社保证明", "社保参保证明打印"),
    ("交社保", "灵活就业社保参保"),
    ("领失业金", "失业金领取"),
    ("提公积金", "公积金提取"),
    ("拿房产证", "房产证办理"),
    ("开无犯罪", "无犯罪记录证明"),
    ("办执照", "个体户营业执照办理"),
    ("开完税", "个税完税证明"),
    ("办老年证", "老年人优待证办理"),
    ("办狗证", "犬证办理"),
    ("转户口", "户口迁移"),
    ("二手房过户", "二手房过户"),  # 使用更长的原词，避免"车过户"被污染
]


# ── Main rewrite function ─────────────────────────────────────────────

def detect_matter(query: str) -> Optional[str]:
    """Detect matter from keyword matching. Longest keyword match wins (avoids overlap bugs)."""
    q = query.lower()
    best_matter = None
    best_len = 0
    for matter, keywords in MATTER_KEYWORDS.items():
        for kw in keywords:
            if kw in q and len(kw) > best_len:
                best_matter = matter
                best_len = len(kw)
    return best_matter


def has_pronoun_trigger(query: str) -> bool:
    """Check if query contains pronouns/omissions that need context."""
    q = query.lower()
    cjk_len = sum(1 for ch in query if '一' <= ch <= '鿿')
    if cjk_len >= 10:
        return False  # 10+ Chinese chars = self-contained
    # Check for explicit subject (matter keyword) — if present, no trigger needed
    if detect_matter(query):
        return False
    return any(kw in q for kw in PRONOUN_TRIGGERS)


def apply_colloquial_norm(query: str) -> str:
    """Replace colloquial expressions with formal matter names."""
    result = query
    for colloquial, formal in SYNONYMS:
        if colloquial in result:
            result = result.replace(colloquial, formal)
    return result


def rewrite_query(
    query: str,
    current_matter: Optional[str] = None,
) -> tuple[str, str]:
    """
    Rewrite query for retrieval only. Original query preserved for LLM.

    Args:
        query: user's original question
        current_matter: current discussion topic from session context

    Returns: (original_query, rewritten_query)
        - original_query = unchanged, goes to LLM
        - rewritten_query = expanded + normalized, used for retrieval
    """
    if not os.getenv("ENABLE_QUERY_REWRITE", "true").lower() != "false":
        return query, query

    rewritten = apply_colloquial_norm(query)

    # Multi-turn: detect if this is a follow-up question about the same matter
    if current_matter:
        # Check if the query refers back to the current matter
        needs_completion = has_pronoun_trigger(query)
        # Also check if query doesn't explicitly name a different matter
        detected = detect_matter(query)
        if needs_completion and (not detected):
            rewritten = f"{current_matter} {rewritten}"
            logger.info(f"[REWRITE] Pronoun completion: '{query}' → '{rewritten}'")
            return query, rewritten

    # Single-turn or self-contained query: just apply synonym normalization
    if rewritten != query:
        logger.info(f"[REWRITE] Synonym norm: '{query}' → '{rewritten}'")

    return query, rewritten


# ── Session slot management ──────────────────────────────────────────

# In-memory session slots (in production: store in Redis)
_session_slots: dict[str, dict] = {}


def get_session_slot(session_id: str) -> dict:
    """Get or create session slot for the given session."""
    if session_id not in _session_slots:
        _session_slots[session_id] = {}
    return _session_slots[session_id]


def update_session_matter(session_id: str, query: str):
    """Update current_matter in session slot based on user query."""
    slot = get_session_slot(session_id)
    detected = detect_matter(query)
    if detected:
        slot["current_matter"] = detected
        logger.debug(f"[REWRITE] Session {session_id[:8]} matter updated: {detected}")
