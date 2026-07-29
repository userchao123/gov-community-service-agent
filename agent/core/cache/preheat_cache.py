"""
Cache preheating with L1 exact + L2 semantic metadata-validated cache.

Flow:
  1. Startup: load 100 FAQs → normalize → L1(Redis) + L2(Redis vector)
  2. Query:  normalize → L1 exact match → L2 semantic (matter-filtered)
  3. Auto-write: new answers meeting criteria → write to both caches

Non-invasive: wraps existing flow, doesn't modify Agent code.
"""

import os
import re
import json
import hashlib
import logging
from typing import Optional
from datetime import datetime

logger = logging.getLogger(__name__)

FAQ_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "config", "hot_faq.json")

# ── Normalization ─────────────────────────────────────────────────────

SYNONYM_MAP = {
    "咋": "怎么", "咋办": "怎么", "怎么弄": "怎么", "咋弄": "怎么",
    "啥": "什么", "带啥": "需要什么材料", "准备啥": "需要什么材料",
    "呀": "", "啊": "", "嘛": "", "呢": "", "吧": "", "哦": "",
    "请问": "", "麻烦问下": "", "想问下": "", "问一下": "",
}

FUZZY_INDICATORS = ["可能", "建议咨询", "不确定", "大概", "也许", "应该可以", "建议您咨询"]


def normalize_question(text: str) -> str:
    """Normalize a question: remove filler words, synonyms, punctuation."""
    t = text.strip()
    # Synonym replacement
    for old, new in SYNONYM_MAP.items():
        t = t.replace(old, new)
    # Remove punctuation and spaces
    t = re.sub(r'[，。！？、；：""''（）\s\!\?\.\,\;\:\"\'\(\)\[\]]+', '', t)
    # Remove emoji
    t = re.sub(r'[\U0001F300-\U0001F9FF☀-➿✀-➿]', '', t)
    return t.lower()


def is_fixed_answer(answer: str) -> bool:
    """Check if answer is a fixed policy/process/material answer (not real-time)."""
    if len(answer) < 20:
        return False
    if any(ind in answer for ind in FUZZY_INDICATORS):
        return False
    realtime_keywords = ["查询", "办理中", "进度", "预约", "投诉", "我的", "记录了"]
    if any(kw in answer[:50] for kw in realtime_keywords):
        return False
    return True


# ── L1 + L2 Cache Engine ─────────────────────────────────────────────

class PreheatCache:
    """Two-level FAQ cache with metadata validation."""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        embedding_api_key: Optional[str] = None,
        similarity_threshold: float = 0.9,
        ttl_days: int = 7,
        enabled: bool = True,
    ):
        self._redis_url = redis_url
        self._embedding_api_key = embedding_api_key or os.getenv("DASHSCOPE_API_KEY", "")
        self._threshold = similarity_threshold or 0.9
        self._ttl = ttl_days * 86400
        self._enabled = enabled
        self._redis = None
        self._embeddings = None
        self._available = False
        self._l2_vectors: dict[str, dict] = {}  # fallback: in-memory if Redis down

    async def initialize(self):
        if not self._enabled:
            return
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                self._redis_url, decode_responses=True,
                socket_connect_timeout=2, socket_timeout=2,
                health_check_interval=0, protocol=2,
            )
            await self._redis.ping()
        except Exception as e:
            logger.warning(f"[PREHEAT] Redis unavailable: {e}")
            self._redis = None

        try:
            from langchain_community.embeddings import DashScopeEmbeddings
            self._embeddings = DashScopeEmbeddings(
                dashscope_api_key=self._embedding_api_key, model="text-embedding-v2",
            )
        except Exception as e:
            logger.warning(f"[PREHEAT] Embeddings unavailable: {e}")

        self._available = True

    @property
    def available(self) -> bool:
        return self._available and self._enabled

    # ── Preload ──────────────────────────────────────────────────────

    async def preload_from_file(self, faq_path: Optional[str] = None) -> int:
        """Load FAQ from JSON file into L1 and L2 caches. Returns count."""
        path = faq_path or FAQ_PATH
        if not os.path.exists(path):
            logger.warning(f"[PREHEAT] FAQ file not found: {path}")
            return 0

        with open(path, "r", encoding="utf-8") as f:
            faqs = json.load(f)

        count = 0
        for faq in faqs:
            q = faq["question"]
            norm = normalize_question(q)
            answer = faq["answer"]
            key = f"faq:L1:{hashlib.md5(norm.encode()).hexdigest()[:16]}"
            value = json.dumps(faq, ensure_ascii=False)

            # L1: Redis exact match
            if self._redis:
                try:
                    await self._redis.set(key, value, ex=self._ttl)
                except Exception:
                    pass

            # L2: Store for semantic search
            self._l2_vectors[norm] = {
                "question": q,
                "answer": answer,
                "matter_name": faq.get("matter_name", ""),
                "category": faq.get("category", ""),
                "key": key,
            }
            count += 1

        # Compute embeddings for L2 (batch)
        if self._embeddings and self._l2_vectors:
            try:
                texts = list(self._l2_vectors.keys())
                embeddings = await self._embeddings.aembed_documents(texts)
                for text, emb in zip(texts, embeddings):
                    self._l2_vectors[text]["embedding"] = emb
                # Store in Redis as well
                if self._redis:
                    for text, info in self._l2_vectors.items():
                        emb_key = f"faq:L2:{info['key'].split(':')[-1]}"
                        data = json.dumps({
                            "question": info["question"],
                            "answer": info["answer"],
                            "matter_name": info["matter_name"],
                            "category": info["category"],
                            "embedding": info.get("embedding", []),
                        }, ensure_ascii=False)
                        await self._redis.set(emb_key, data, ex=self._ttl)
            except Exception as e:
                logger.warning(f"[PREHEAT] L2 embedding compute failed: {e}")

        logger.info(f"[PREHEAT] Preloaded {count} FAQs (L1={count}, L2={len(self._l2_vectors)})")
        return count

    async def reload(self):
        """Manually refresh caches from FAQ file."""
        self._l2_vectors.clear()
        return await self.preload_from_file()

    # ── Query ────────────────────────────────────────────────────────

    async def query_l1(self, question: str) -> Optional[dict]:
        """L1 exact match cache lookup."""
        if not self._available:
            return None
        norm = normalize_question(question)
        key = f"faq:L1:{hashlib.md5(norm.encode()).hexdigest()[:16]}"

        if self._redis:
            try:
                cached = await self._redis.get(key)
                if cached:
                    return json.loads(cached)
            except Exception:
                pass

        # Fallback to in-memory
        for stored_norm, info in self._l2_vectors.items():
            if stored_norm == norm:
                return {"question": info["question"], "answer": info["answer"],
                        "matter_name": info["matter_name"], "category": info["category"]}
        return None

    async def query_l2(
        self, question: str, matter_name: Optional[str] = None
    ) -> Optional[dict]:
        """
        L2 semantic cache with metadata filtering.

        1. Identify matter_name from question (if not provided)
        2. Filter L2 cache to only entries with matching matter_name
        3. Compute cosine similarity only within filtered set
        4. Return top match if similarity > threshold

        Args:
            question: user's question
            matter_name: optional matter_name hint (from query classification)

        Returns: FAQ dict or None
        """
        if not self._available or not self._embeddings or not self._l2_vectors:
            return None

        try:
            # 1. Compute embedding for user question
            user_emb = await self._embeddings.aembed_query(normalize_question(question))

            # 2. Auto-detect matter_name if not provided
            if not matter_name:
                from core.retrieval.meta_filter import MetadataFilter
                filters = MetadataFilter.build_filters(query=question, auto_filter=True)
                # Use category + section to narrow down, but we need matter_name specifically
                # For FAQ matching: use the first word/phrase of the question as a hint
                matter_name = self._guess_matter(question)

            # 3. Filter candidates by matter_name
            candidates = {}
            for norm, info in self._l2_vectors.items():
                if "embedding" not in info:
                    continue
                if matter_name and info.get("matter_name", "") != matter_name:
                    continue  # Skip cross-matter entries
                candidates[norm] = info

            if not candidates:
                return None

            # 4. Compute cosine similarity
            best_score = -1
            best_info = None
            for norm, info in candidates.items():
                emb = info["embedding"]
                score = self._cosine_similarity(user_emb, emb)
                if score > best_score:
                    best_score = score
                    best_info = info

            # 5. Threshold check
            if best_score >= self._threshold:
                logger.info(f"[PREHEAT] L2 HIT matter={matter_name} score={best_score:.4f} q={question[:40]}")
                return best_info

            logger.debug(f"[PREHEAT] L2 MISS best_score={best_score:.4f} < threshold={self._threshold}")
            return None

        except Exception as e:
            logger.warning(f"[PREHEAT] L2 query failed: {e}")
            return None

    async def write(self, question: str, answer: str, matter_name: str = "",
                    category: str = "", section_type: str = ""):
        """Auto-write a new answer to both caches if eligible."""
        if not self._available:
            return
        if not is_fixed_answer(answer):
            return
        try:
            norm = normalize_question(question)
            key = f"faq:L1:{hashlib.md5(norm.encode()).hexdigest()[:16]}"
            entry = {
                "question": question, "answer": answer,
                "matter_name": matter_name, "category": category,
                "section_type": section_type,
            }
            value = json.dumps(entry, ensure_ascii=False)

            if self._redis:
                await self._redis.set(key, value, ex=self._ttl)

            # Also add to in-memory L2 vectors
            if self._embeddings:
                emb = await self._embeddings.aembed_query(norm)
                self._l2_vectors[norm] = {
                    "question": question, "answer": answer,
                    "matter_name": matter_name, "category": category,
                    "key": key, "embedding": emb,
                }
            logger.info(f"[PREHEAT] Auto-wrote cache entry: {question[:50]}")
        except Exception as e:
            logger.warning(f"[PREHEAT] Write failed: {e}")

    # ── Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _guess_matter(question: str) -> Optional[str]:
        """Guess matter_name from question keywords."""
        # Simple keyword-based matter detection for FAQ matching
        matter_kw_map = {
            "灵活就业社保参保": ["灵活就业", "社保缴费", "社保补贴"],
            "社保参保证明打印": ["社保参保证明", "打印社保"],
            "社保跨省转移": ["跨省转移", "社保转"],
            "养老金资格认证": ["养老金", "养老资格", "退休认证"],
            "社保卡补办": ["社保卡", "补办社保"],
            "居民医保缴费": ["居民医保", "医保缴费", "医保怎么交"],
            "医保报销比例": ["报销比例", "医保报销"],
            "失业金领取": ["失业金", "失业"],
            "生育险报销": ["生育险", "生育报销"],
            "公积金租房提取": ["租房提取", "租房公积金"],
            "公积金贷款材料": ["公积金贷款", "贷款材料"],
            "公积金离职提取": ["离职公积金", "离职提取"],
            "公积金余额查询": ["公积金余额", "查公积金"],
            "身份证到期换领": ["身份证到期", "身份证换领", "身份证快过期", "身份证过期"],
            "身份证补办": ["身份证丢", "身份证补办", "身份证掉了", "身份证不见"],
            "户口迁移": ["户口迁移", "迁户口"],
            "居住证办理": ["居住证"],
            "护照办理": ["护照"],
            "房产证办理": ["房产证", "办房产证"],
            "二手房过户": ["二手房", "过户"],
            "个体户营业执照办理": ["营业执照", "个体户"],
            "食品经营许可证办理": ["食品经营", "餐饮"],
            "个税完税证明": ["个税", "完税", "个人所得税"],
            "老年人优待证办理": ["老年证", "老年优待"],
            "低保申请": ["低保"],
            "高龄津贴申请": ["高龄津贴"],
        }
        q = normalize_question(question)
        for matter, keywords in matter_kw_map.items():
            if any(kw in q for kw in keywords):
                return matter
        return None

    @staticmethod
    def _cosine_similarity(a: list, b: list) -> float:
        """Compute cosine similarity between two vectors."""
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)


# ── Singleton ─────────────────────────────────────────────────────────

_cache_instance: Optional[PreheatCache] = None


def get_preheat_cache() -> Optional[PreheatCache]:
    return _cache_instance


async def init_preheat_cache(
    redis_url: str = "redis://localhost:6379",
    embedding_api_key: Optional[str] = None,
    enabled: bool = True,
) -> Optional[PreheatCache]:
    global _cache_instance
    if enabled and _cache_instance is None:
        threshold = float(os.getenv("CACHE_SIMILARITY_THRESHOLD", "0.9"))
        ttl = int(os.getenv("CACHE_TTL_DAYS", "7"))
        _cache_instance = PreheatCache(
            redis_url=redis_url,
            embedding_api_key=embedding_api_key,
            similarity_threshold=threshold,
            ttl_days=ttl,
            enabled=True,
        )
        await _cache_instance.initialize()
        if os.getenv("ENABLE_CACHE_PREHEAT", "true").lower() != "false":
            count = await _cache_instance.preload_from_file()
            print(f"[INIT] [PREHEAT] Cache preheated with {count} FAQs")
    return _cache_instance
