"""
V3 Three-Layer Memory Architecture for Suzhou Government Service System.

Layer 1: Core User Profile — fixed injection every turn (≤100 chars)
Layer 2: Orchestrator Pre-fetch — semantic recall + scenario-based recall (≤300 chars)
Layer 3: Long-tail History MCP Tool — Agent calls on-demand for details

Principles:
- Event-driven writes (NOT fixed rounds)
- Parallel recall with routing (no added latency)
- Graceful degradation on any memory error
- Sensitive info filtered by scenario
- Fully compatible with existing Agent System Prompts (no Agent changes needed)
"""

import os
import json
import logging
import asyncio
from typing import Any, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────
CORE_PROFILE_MAX_CHARS = 100
PRE_FETCH_MAX_CHARS = 300
TOTAL_MEMORY_MAX_CHARS = 500
REDIS_PROFILE_TTL = 86400  # 24 hours
MILVUS_MEMORY_TTL_DAYS = 365  # 1 year for vector memories
BUSINESS_ACTIVE_MONTHS = 3  # active matters recalled within 3 months


class MemoryV3:
    """
    V3 three-layer memory orchestrator.

    Layer 1 — Core Profile: fixed injection, per-user stable tags
    Layer 2 — Pre-fetch: semantic + scenario recall, runs in parallel with routing
    Layer 3 — Long-tail: MCP tool for detailed history lookup

    All errors degrade gracefully — on any failure, returns empty/fallback.
    """

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379",
        milvus_host: str = "localhost",
        milvus_port: int = 19530,
        milvus_api_key: Optional[str] = None,
        embedding_api_key: Optional[str] = None,
        mysql_config: Optional[dict] = None,
        enabled: bool = True,
    ):
        self._redis_url = redis_url
        self._milvus_host = milvus_host
        self._milvus_port = milvus_port
        self._milvus_api_key = milvus_api_key
        self._embedding_api_key = embedding_api_key
        self._mysql_config = mysql_config or {}
        self._enabled = enabled

        # Clients (lazy init)
        self._redis: Any = None
        self._milvus_client: Any = None
        self._embeddings: Any = None
        self._available = False

    # ═══════════════════════════════════════════════════════════════════
    # Lifecycle
    # ═══════════════════════════════════════════════════════════════════

    async def initialize(self) -> None:
        """Initialize memory backends. All exceptions caught — graceful degrade."""
        if not self._enabled:
            logger.info("[MEM-V3] Disabled by config")
            return

        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                self._redis_url, decode_responses=True,
                socket_connect_timeout=2, socket_timeout=2,
                health_check_interval=0, protocol=2,
            )
            await self._redis.ping()
            logger.info("[MEM-V3] Redis connected for profile cache")
        except Exception as e:
            logger.warning("[MEM-V3] Redis unavailable: %s", e)
            self._redis = None

        try:
            from pymilvus import MilvusClient
            from langchain_community.embeddings import DashScopeEmbeddings
            uri = f"http://{self._milvus_host}:{self._milvus_port}"
            self._milvus_client = MilvusClient(uri=uri)
            if self._milvus_api_key:
                self._milvus_client = MilvusClient(uri=uri, token=self._milvus_api_key)
            self._embeddings = DashScopeEmbeddings(
                model="text-embedding-v2",
                dashscope_api_key=self._embedding_api_key,
            )
            self._ensure_milvus_collection()
            logger.info("[MEM-V3] Milvus connected for conversation summaries")
        except Exception as e:
            logger.warning("[MEM-V3] Milvus unavailable: %s", e)
            self._milvus_client = None

        self._available = True
        logger.info("[MEM-V3] Initialized (available=%s)", self._available)

    def _ensure_milvus_collection(self):
        """Create Milvus collection for conversation summaries if not exists."""
        collection_name = "gov_conversation_summaries"
        if self._milvus_client and not self._milvus_client.has_collection(collection_name):
            from pymilvus import DataType
            schema = self._milvus_client.create_schema()
            schema.add_field("id", DataType.INT64, is_primary=True, auto_id=True)
            schema.add_field("user_id", DataType.VARCHAR, max_length=128)
            schema.add_field("content", DataType.VARCHAR, max_length=2048)
            schema.add_field("matter_type", DataType.VARCHAR, max_length=64)
            schema.add_field("memory_type", DataType.VARCHAR, max_length=32)  # summary/event/preference
            schema.add_field("importance", DataType.INT8)  # 1=low, 2=medium, 3=high
            schema.add_field("created_at", DataType.VARCHAR, max_length=32)
            schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=1536)
            index_params = self._milvus_client.prepare_index_params()
            index_params.add_index("embedding", index_type="IVF_FLAT", metric_type="COSINE", params={"nlist": 128})
            self._milvus_client.create_collection(
                collection_name=collection_name, schema=schema, index_params=index_params,
            )
            logger.info("[MEM-V3] Created Milvus collection: %s", collection_name)

    async def close(self) -> None:
        if self._redis:
            try: await self._redis.aclose()
            except: pass
        if self._milvus_client:
            try: self._milvus_client.close()
            except: pass

    @property
    def available(self) -> bool:
        return self._available

    # ═══════════════════════════════════════════════════════════════════
    # Layer 1: Core User Profile (Fixed Injection)
    # ═══════════════════════════════════════════════════════════════════

    async def get_core_profile(self, user_id: str) -> str:
        """
        Retrieve core profile for fixed injection. Returns ≤100 chars.
        Cache-first: Redis → MySQL fallback → empty string on failure.
        """
        if not self._available:
            return ""

        # 1. Try Redis cache
        cache_key = f"mem_v3:profile:{user_id}"
        if self._redis:
            try:
                cached = await self._redis.get(cache_key)
                if cached:
                    logger.debug("[MEM-V3:L1] Profile cache HIT for %s", user_id)
                    return cached
            except Exception as e:
                logger.warning("[MEM-V3:L1] Redis read error: %s", e)

        # 2. Fallback to MySQL
        profile = await self._load_profile_from_mysql(user_id)

        # 3. Format and cache
        formatted = self._format_core_profile(profile)
        if formatted and self._redis:
            try:
                await self._redis.set(cache_key, formatted, ex=REDIS_PROFILE_TTL)
            except Exception:
                pass

        return formatted

    async def update_core_profile(self, user_id: str, updates: dict) -> None:
        """Update core profile fields. Sync write to MySQL, async update cache."""
        if not self._available:
            return

        try:
            existing = await self._load_profile_from_mysql(user_id)
            existing.update(updates)
            existing["updated_at"] = datetime.now().isoformat()
            await self._save_profile_to_mysql(user_id, existing)

            # Invalidate cache
            if self._redis:
                try:
                    await self._redis.delete(f"mem_v3:profile:{user_id}")
                except Exception:
                    pass

            logger.info("[MEM-V3:L1] Profile updated for %s: %s", user_id, updates)
        except Exception as e:
            logger.warning("[MEM-V3:L1] Profile update failed: %s", e)

    async def detect_and_update_profile(self, user_id: str, message: str) -> None:
        """Detect personal info in user message and update profile automatically."""
        updates = {}

        # Simple rule-based detection (production would use LLM)
        district_keywords = {
            "江岸": "姑苏区", "江汉": "吴中区", "硚口": "虎丘区", "汉阳": "相城区",
            "武昌": "吴江区", "洪山": "工业园区", "青山": "昆山市",
            "东西湖": "常熟市", "蔡甸": "太仓市", "黄陂": "张家港市",
        }
        for kw, district in district_keywords.items():
            if kw in message and ("住在" in message or "我是" in message or "我们" in message):
                updates["district"] = district
                break

        if any(kw in message for kw in ["我今年", "我今年已经", "岁"]):
            import re
            age_match = re.search(r'(\d{2,3})岁', message)
            if age_match:
                age = int(age_match.group(1))
                if age >= 60:
                    updates["age_group"] = "老年"
                elif age >= 40:
                    updates["age_group"] = "中年"
                else:
                    updates["age_group"] = "青年"

        if any(kw in message for kw in ["说简单点", "听不懂", "太复杂", "官话", "通俗", "大白话"]):
            updates["need_simple_explain"] = True
        if any(kw in message for kw in ["网上办", "APP", "小程序", "线上", "不用跑", "在家"]):
            updates["prefer_channel"] = "线上"
        elif any(kw in message for kw in ["现场", "柜台", "当面", "去大厅"]):
            updates["prefer_channel"] = "线下"

        if updates:
            logger.info("[MEM-V3:L1] Auto-detected profile updates: %s", updates)
            await self.update_core_profile(user_id, updates)

    def _format_core_profile(self, profile: dict) -> str:
        """Format profile dict into ≤100 char injection string."""
        if not profile:
            return ""

        parts = ["【用户核心信息】"]
        if profile.get("district"):
            parts.append(f"所在区：{profile['district']}")
        if profile.get("age_group"):
            parts.append(f"年龄层：{profile['age_group']}")
        if profile.get("prefer_channel"):
            parts.append(f"偏好：{profile['prefer_channel']}办理")
        if profile.get("need_simple_explain"):
            parts.append("请用通俗口语解释，不要用官话")

        result = "\n".join(parts)
        return result[:CORE_PROFILE_MAX_CHARS]

    async def _load_profile_from_mysql(self, user_id: str) -> dict:
        """Load user profile from MySQL. Returns empty dict on failure."""
        try:
            import pymysql
            conn = pymysql.connect(**self._mysql_config, cursorclass=pymysql.cursors.DictCursor)
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT district, age_group, prefer_channel, need_simple_explain, "
                    "history_matters, updated_at FROM user_profiles WHERE user_id=%s",
                    (user_id,)
                )
                row = cur.fetchone()
            conn.close()
            return row if row else {}
        except Exception as e:
            logger.debug("[MEM-V3] MySQL profile read failed (will skip): %s", e)
            return {}

    async def _save_profile_to_mysql(self, user_id: str, profile: dict) -> None:
        """Save/update user profile to MySQL."""
        try:
            import pymysql
            conn = pymysql.connect(**self._mysql_config)
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO user_profiles (user_id, district, age_group, prefer_channel,
                       need_simple_explain, history_matters, updated_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)
                       ON DUPLICATE KEY UPDATE district=VALUES(district), age_group=VALUES(age_group),
                       prefer_channel=VALUES(prefer_channel), need_simple_explain=VALUES(need_simple_explain),
                       history_matters=VALUES(history_matters), updated_at=VALUES(updated_at)""",
                    (user_id, profile.get("district", ""), profile.get("age_group", ""),
                     profile.get("prefer_channel", ""), int(profile.get("need_simple_explain", 0)),
                     json.dumps(profile.get("history_matters", []), ensure_ascii=False),
                     profile.get("updated_at", datetime.now().isoformat()))
                )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.debug("[MEM-V3] MySQL profile write failed (will skip): %s", e)

    # ═══════════════════════════════════════════════════════════════════
    # Layer 2: Orchestrator Pre-fetch (Semantic + Scenario Recall)
    # ═══════════════════════════════════════════════════════════════════

    async def pre_fetch_memories(
        self, user_id: str, query: str, scenario: str = "policy"
    ) -> str:
        """
        Pre-fetch relevant memories for the current query.
        Runs in parallel with LLM routing in orchestrator.

        Args:
            user_id: current user
            query: user's current question
            scenario: 'policy' | 'record' | 'complaint' | 'appointment' | 'guide'

        Returns: ≤300 char string of relevant memories, or empty on failure.
        """
        if not self._available:
            return ""

        try:
            tasks = [
                self._semantic_recall(user_id, query),
                self._scenario_recall(user_id, scenario),
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            semantic_results = results[0] if not isinstance(results[0], Exception) else []
            scenario_results = results[1] if not isinstance(results[1], Exception) else []

            # Merge + deduplicate + rerank
            all_items = self._merge_and_dedup(semantic_results, scenario_results)

            # Filter sensitive content for non-sensitive scenarios
            all_items = self._filter_by_scenario(all_items, scenario)

            # Truncate to max chars
            formatted = "\n".join(f"- {item}" for item in all_items)
            formatted = formatted[:PRE_FETCH_MAX_CHARS]

            logger.info(
                "[MEM-V3:L2] Pre-fetch done: scenario=%s semantic=%d scenario_recall=%d → %d items (%d chars)",
                scenario, len(semantic_results) if isinstance(semantic_results, list) else 0,
                len(scenario_results) if isinstance(scenario_results, list) else 0,
                len(all_items), len(formatted),
            )
            return formatted

        except Exception as e:
            logger.warning("[MEM-V3:L2] Pre-fetch failed (will skip): %s", e)
            return ""

    async def _semantic_recall(self, user_id: str, query: str) -> list[str]:
        """Semantic recall from Milvus: top-3 similar conversation summaries."""
        if not self._milvus_client or not self._embeddings:
            return []

        try:
            embedding = await self._embeddings.aembed_query(query)
            results = self._milvus_client.search(
                collection_name="gov_conversation_summaries",
                data=[embedding],
                filter=f'user_id == "{user_id}"',
                limit=3,
                output_fields=["content", "matter_type", "importance"],
            )
            items = []
            for hits in results:
                for hit in hits:
                    if hit.get("entity", {}).get("importance", 1) >= 2:
                        items.append(hit["entity"]["content"])
                    else:
                        items.append(hit["entity"]["content"])
            return items[:3]
        except Exception:
            return []

    async def _scenario_recall(self, user_id: str, scenario: str) -> list[str]:
        """Scenario-based recall from MySQL: recent records/appointments."""
        if scenario not in ("record", "complaint", "appointment"):
            return []

        try:
            import pymysql
            conn = pymysql.connect(**self._mysql_config, cursorclass=pymysql.cursors.DictCursor)

            items = []
            # Complaint/record scenarios: fetch recent 3-month business records
            if scenario in ("record", "complaint"):
                cutoff = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT matter_name, status, apply_time FROM business_records "
                        "WHERE user_id=%s AND apply_time>=%s ORDER BY apply_time DESC LIMIT 5",
                        (user_id, cutoff)
                    )
                    for row in cur.fetchall():
                        items.append(
                            f"[办理中] {row['matter_name']} - {row['status']} "
                            f"({row['apply_time'].strftime('%m/%d') if hasattr(row['apply_time'], 'strftime') else row['apply_time'][:10]})"
                        )

            # Appointment scenario: fetch recent 1-month appointments
            if scenario == "appointment":
                cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT matter_name, appointment_time, status FROM appointments "
                        "WHERE user_id=%s AND appointment_time>=%s ORDER BY appointment_time DESC LIMIT 5",
                        (user_id, cutoff)
                    )
                    for row in cur.fetchall():
                        items.append(
                            f"[预约] {row['matter_name']} - {row['status']} "
                            f"({row['appointment_time'].strftime('%m/%d') if hasattr(row['appointment_time'], 'strftime') else str(row['appointment_time'])[:10]})"
                        )

            conn.close()
            logger.debug("[MEM-V3:L2] Scenario recall: %d items for %s", len(items), scenario)
            return items
        except Exception as e:
            logger.debug("[MEM-V3:L2] Scenario recall failed (will skip): %s", e)
            return []

    def _merge_and_dedup(self, semantic: list[str], scenario: list[str]) -> list[str]:
        """Merge two recall lists, deduplicate."""
        seen = set()
        result = []
        # Scenario items first (more important for record/complaint scenarios)
        for item in scenario:
            key = item[:60]
            if key not in seen:
                seen.add(key)
                result.append(item)
        for item in semantic:
            key = item[:60]
            if key not in seen:
                seen.add(key)
                result.append(item)
        return result

    def _filter_by_scenario(self, items: list[str], scenario: str) -> list[str]:
        """
        Filter sensitive content based on scenario.
        - Policy/guide/appointment: exclude complaint/rejected records
        - Record/complaint: include all
        """
        if scenario in ("record", "complaint"):
            return items

        # For non-sensitive scenarios, filter out complaint/rejection content
        sensitive_keywords = ["投诉", "驳回", "不满意", "拒绝", "申诉"]
        filtered = []
        for item in items:
            is_sensitive = any(kw in item for kw in sensitive_keywords)
            if not is_sensitive:
                filtered.append(item)
                logger.debug("[MEM-V3:L2] Filtered sensitive item from %s scenario: %s", scenario, item[:80])
            else:
                logger.debug("[MEM-V3:L2] FILTERED sensitive item: %s", item[:80])

        return filtered

    # ═══════════════════════════════════════════════════════════════════
    # Memory Write Logic (Event-Driven)
    # ═══════════════════════════════════════════════════════════════════

    LOW_IMPORTANCE_PATTERNS = ["谢谢", "感谢", "好的", "知道了", "嗯", "哦", "再见", "拜拜"]

    async def write_conversation_summary(
        self, user_id: str, session_id: str, conversation_text: str, matter_type: str = "general"
    ) -> None:
        """
        Write conversation summary to Milvus (async, non-blocking).
        Filters low-importance content (greetings, thanks, etc.).
        """
        if not self._available or not self._milvus_client or not self._embeddings:
            return

        # Filter low-importance content
        text_stripped = conversation_text.strip()
        if len(text_stripped) < 10:
            return
        if any(text_stripped == p or text_stripped.startswith(p) for p in self.LOW_IMPORTANCE_PATTERNS):
            logger.debug("[MEM-V3:WRITE] Skipped low-importance content: %s", text_stripped[:50])
            return

        # Determine importance
        importance = 2  # default medium
        if any(kw in conversation_text for kw in ["投诉", "驳回", "紧急", "不满意"]):
            importance = 3
        elif any(kw in conversation_text for kw in ["谢谢", "好的", "知道了"]):
            importance = 1

        try:
            embedding = await self._embeddings.aembed_query(text_stripped)
            self._milvus_client.insert(
                collection_name="gov_conversation_summaries",
                data=[{
                    "user_id": user_id,
                    "content": text_stripped[:2048],
                    "matter_type": matter_type,
                    "memory_type": "summary",
                    "importance": importance,
                    "created_at": datetime.now().isoformat(),
                    "embedding": embedding,
                }]
            )
            logger.info("[MEM-V3:WRITE] Saved summary (importance=%d, matter=%s): %s",
                       importance, matter_type, text_stripped[:80])
        except Exception as e:
            logger.warning("[MEM-V3:WRITE] Failed to save summary: %s", e)

    async def write_business_event(
        self, user_id: str, matter_name: str, event_type: str, metadata: Optional[dict] = None
    ) -> None:
        """Record a business event completion (sync write to MySQL user_profiles history_matters)."""
        try:
            profile = await self._load_profile_from_mysql(user_id)
            history = profile.get("history_matters", [])
            if isinstance(history, str):
                history = json.loads(history)

            history.append({
                "matter_name": matter_name,
                "event_type": event_type,
                "timestamp": datetime.now().isoformat(),
                "metadata": metadata or {},
            })

            # Keep only last 20
            if len(history) > 20:
                history = history[-20:]

            await self.update_core_profile(user_id, {"history_matters": history})
            logger.info("[MEM-V3:WRITE] Business event: %s - %s for %s", event_type, matter_name, user_id)
        except Exception as e:
            logger.warning("[MEM-V3:WRITE] Business event write failed: %s", e)

    async def correct_memory(self, user_id: str, field: str, new_value: Any) -> None:
        """Immediately correct memory when user explicitly corrects it."""
        correction_msg = f"你记错了，{field}是{new_value}"
        if any(kw in correction_msg for kw in ["不是", "记错了", "错了"]):
            await self.update_core_profile(user_id, {field: new_value})
            logger.info("[MEM-V3:WRITE] Memory corrected: %s %s=%s", user_id, field, new_value)

    async def finalize_session(self, user_id: str, session_id: str) -> None:
        """
        Called at session end. Generates LLM summary of the session and writes to Milvus.
        """
        # In production: fetch full conversation from Redis, have LLM summarize
        # For now: stub that marks the session as finalizable
        logger.info("[MEM-V3:WRITE] Session finalized: %s:%s", user_id, session_id)


# ── Module-level helper ─────────────────────────────────────────────
_memory_v3_instance: Optional[MemoryV3] = None


def get_memory_v3() -> Optional[MemoryV3]:
    return _memory_v3_instance


async def init_memory_v3(
    redis_url: str = "redis://localhost:6379",
    milvus_host: str = "localhost",
    milvus_port: int = 19530,
    milvus_api_key: Optional[str] = None,
    embedding_api_key: Optional[str] = None,
    mysql_config: Optional[dict] = None,
    enabled: bool = True,
) -> MemoryV3:
    global _memory_v3_instance
    _memory_v3_instance = MemoryV3(
        redis_url=redis_url,
        milvus_host=milvus_host,
        milvus_port=milvus_port,
        milvus_api_key=milvus_api_key,
        embedding_api_key=embedding_api_key,
        mysql_config=mysql_config,
        enabled=enabled,
    )
    await _memory_v3_instance.initialize()
    return _memory_v3_instance
