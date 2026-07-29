"""
Two-level semantic cache for government service queries.

L1: Redis exact match (MD5 → answer), 24h TTL for policy queries
L2: Milvus semantic similarity (>0.95 → answer)

Non-real-time queries (policy) are cached; real-time queries (records/appointments) bypass.
Toggle: ENABLE_SEMANTIC_CACHE=true
"""

import os
import json
import hashlib
import logging
from typing import Optional

logger = logging.getLogger(__name__)

REALTIME_KEYWORDS = [
    "我的", "查询", "进度", "办件", "记录", "预约", "投诉",
    "订单", "状态", "申请", "什么时候",
]

L1_TTL_SECONDS = 86400  # 24 hours


class TwoLevelCache:
    """Two-level cache: Redis L1 + Milvus L2."""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        milvus_host: str = "localhost",
        milvus_port: int = 19530,
        enabled: bool = True,
    ):
        self._redis_url = redis_url
        self._milvus_host = milvus_host
        self._milvus_port = milvus_port
        self._enabled = enabled

        self._redis = None
        self._milvus_client = None
        self._embeddings = None
        self._available = False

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
            logger.warning(f"[CACHE] Redis unavailable for L1: {e}")
            self._redis = None

        try:
            from pymilvus import MilvusClient
            self._milvus_client = MilvusClient(
                uri=f"http://{self._milvus_host}:{self._milvus_port}"
            )
            self._ensure_cache_collection()
        except Exception as e:
            logger.warning(f"[CACHE] Milvus unavailable for L2: {e}")
            self._milvus_client = None

        self._available = True

    def _ensure_cache_collection(self):
        if self._milvus_client and not self._milvus_client.has_collection("gov_semantic_cache_l2"):
            from pymilvus import DataType
            schema = self._milvus_client.create_schema()
            schema.add_field("id", DataType.INT64, is_primary=True, auto_id=True)
            schema.add_field("query_hash", DataType.VARCHAR, max_length=64)
            schema.add_field("query", DataType.VARCHAR, max_length=1024)
            schema.add_field("answer", DataType.VARCHAR, max_length=4096)
            schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=1536)
            index_params = self._milvus_client.prepare_index_params()
            index_params.add_index("embedding", index_type="IVF_FLAT", metric_type="COSINE", params={"nlist": 256})
            self._milvus_client.create_collection(
                collection_name="gov_semantic_cache_l2",
                schema=schema, index_params=index_params,
            )

    @staticmethod
    def _is_realtime_query(query: str) -> bool:
        """Check if query is real-time (should not be cached)."""
        return any(kw in query for kw in REALTIME_KEYWORDS)

    @staticmethod
    def _md5(text: str) -> str:
        return hashlib.md5(text.strip().lower().encode()).hexdigest()

    async def get(self, query: str) -> Optional[str]:
        """Try L1 exact match, then L2 semantic match. Returns cached answer or None."""
        if not self._available or not self._enabled:
            return None
        if self._is_realtime_query(query):
            return None

        # L1: Redis exact match
        if self._redis:
            try:
                key = f"cache:L1:{self._md5(query)}"
                cached = await self._redis.get(key)
                if cached:
                    logger.info(f"[CACHE] L1 HIT: {query[:50]}")
                    return cached
            except Exception:
                pass

        # L2: Milvus semantic match
        if self._milvus_client:
            try:
                from langchain_community.embeddings import DashScopeEmbeddings
                if self._embeddings is None:
                    api_key = os.getenv("DASHSCOPE_API_KEY", "")
                    self._embeddings = DashScopeEmbeddings(
                        model="text-embedding-v2", dashscope_api_key=api_key,
                    )
                embedding = await self._embeddings.aembed_query(query)
                results = self._milvus_client.search(
                    collection_name="gov_semantic_cache_l2",
                    data=[embedding], limit=1,
                    output_fields=["query", "answer"],
                )
                if results and results[0]:
                    hit = results[0][0]
                    distance = float(hit.get("distance", 1.0))
                    if distance < 0.05:  # Cosine distance < 0.05 ≈ similarity > 0.95
                        answer = hit.get("entity", {}).get("answer", "")
                        logger.info(f"[CACHE] L2 HIT (distance={distance:.4f}): {query[:50]}")
                        return answer
            except Exception:
                pass

        return None

    async def set(self, query: str, answer: str):
        """Store in both L1 and L2."""
        if not self._available or not self._enabled:
            return
        if self._is_realtime_query(query):
            return

        # L1: Redis
        if self._redis:
            try:
                key = f"cache:L1:{self._md5(query)}"
                await self._redis.set(key, answer, ex=L1_TTL_SECONDS)
            except Exception:
                pass

        # L2: Milvus
        if self._milvus_client:
            try:
                from langchain_community.embeddings import DashScopeEmbeddings
                if self._embeddings is None:
                    api_key = os.getenv("DASHSCOPE_API_KEY", "")
                    self._embeddings = DashScopeEmbeddings(
                        model="text-embedding-v2", dashscope_api_key=api_key,
                    )
                embedding = await self._embeddings.aembed_query(query)
                self._milvus_client.insert(
                    collection_name="gov_semantic_cache_l2",
                    data=[{
                        "query_hash": self._md5(query),
                        "query": query[:1024],
                        "answer": answer[:4096],
                        "embedding": embedding,
                    }],
                )
            except Exception:
                pass

    async def invalidate(self, matter_keyword: str = ""):
        """Invalidate cache entries. If matter_keyword provided, clear related entries."""
        if not self._available:
            return
        # L1 flush: clear all policy caches (crude but safe)
        if self._redis and not matter_keyword:
            try:
                keys = await self._redis.keys("cache:L1:*")
                if keys:
                    await self._redis.delete(*keys)
                    logger.info(f"[CACHE] Invalidated {len(keys)} L1 entries")
            except Exception:
                pass


_cache_instance: Optional[TwoLevelCache] = None


def get_cache() -> Optional[TwoLevelCache]:
    global _cache_instance
    if _cache_instance is None:
        enabled = os.getenv("ENABLE_SEMANTIC_CACHE", "false").lower() == "true"
        _cache_instance = TwoLevelCache(
            redis_url=os.getenv("REDIS_URL", "redis://localhost:6379"),
            milvus_host=os.getenv("MILVUS_HOST", "localhost"),
            milvus_port=int(os.getenv("MILVUS_PORT", "19530")),
            enabled=enabled,
        )
    return _cache_instance
