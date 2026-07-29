import asyncio
import json
import sys
import os

# Initialize Agent and Graph for Suzhou Government Service System
AGENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "agent")
if AGENT_DIR not in sys.path:
    sys.path.insert(0, AGENT_DIR)

from core.workflow.graph_manager import AgentGraphManager
from core.memory.memory_manager import MemoryManager
from infra.cache import semantic_cache

# Global variables for graph and memory
graph = None
memory = None

async def init_agent_system():
    global graph, memory
    if graph is None:
        print("[INIT] Initializing Multi-Agent Graph...")
        graph_manager = AgentGraphManager()
        graph = graph_manager.build_graph()

        print("[INIT] Initializing Memory system...")
        from config import get_settings
        settings = get_settings()

        # V1/V2 memory (always init for backward compatibility)
        memory = MemoryManager(
            redis_url=settings.redis_url,
            redis_ttl=settings.redis_ttl,
            milvus_host=settings.milvus_host,
            milvus_port=settings.milvus_port,
            milvus_api_key=settings.milvus_api_key,
            embedding_api_key=settings.dashscope_api_key,
        )
        await memory.initialize()

        # V3 memory (three-layer architecture, enabled via MEMORY_ARCH_VERSION=v3)
        arch_version = os.getenv("MEMORY_ARCH_VERSION", "v1")
        if arch_version == "v3":
            import os as _os
            mysql_config = {
                "host": _os.getenv("MYSQL_HOST", "localhost"),
                "port": int(_os.getenv("MYSQL_PORT", "3306")),
                "user": _os.getenv("MYSQL_USER", "root"),
                "password": _os.getenv("MYSQL_PASSWORD", ""),
                "database": _os.getenv("MYSQL_DATABASE", "suzhou_gov_service"),
            }
            try:
                from core.memory.memory_v3 import init_memory_v3
                await init_memory_v3(
                    redis_url=settings.redis_url,
                    milvus_host=settings.milvus_host,
                    milvus_port=settings.milvus_port,
                    milvus_api_key=settings.milvus_api_key,
                    embedding_api_key=settings.dashscope_api_key,
                    mysql_config=mysql_config,
                    enabled=True,
                )
                print("[INIT] [MEM-V3] Three-layer memory initialized")
            except Exception as e:
                print(f"[INIT] [MEM-V3] Init failed (will use v1 fallback): {e}")

        # Preheat cache (100 FAQ hot-load)
        if os.getenv("ENABLE_CACHE_PREHEAT", "true").lower() != "false":
            try:
                from core.cache.preheat_cache import init_preheat_cache
                await init_preheat_cache(
                    redis_url=settings.redis_url,
                    embedding_api_key=settings.dashscope_api_key,
                    enabled=True,
                )
            except Exception as e:
                print(f"[INIT] [PREHEAT] Init failed: {e}")

        await semantic_cache.initialize()
        print("[OK] Agent system initialized!")

async def _extract_memory_context(user_id: str, session_id: str, query: str) -> str:
    context_parts = []
    if memory and memory.short_term.available:
        history = await memory.short_term.get_messages(user_id, session_id)
        if history:
            recent_history = history[-10:] if len(history) > 10 else history
            context_parts.append("【近期对话历史】:")
            for msg in recent_history:
                role = "User" if msg["role"] == "user" else "Assistant"
                context_parts.append(f"{role}: {msg['content']}")
    
    if memory and memory.long_term.available:
        prefs = await memory.long_term.retrieve_relevant(user_id, query)
        if prefs:
            context_parts.append("\n【用户长期偏好/背景】:")
            for p in prefs:
                context_parts.append(f"- {p}")
                
    return "\n".join(context_parts)

async def stream_chat(query: str, user_id: str, session_id: str):
    # ── L1/L2 preheat cache check ──────────────────────────────────
    response_text = None
    try:
        from core.cache.preheat_cache import get_preheat_cache
        pcache = get_preheat_cache()
        if pcache and pcache.available:
            # L1: exact match
            l1 = await pcache.query_l1(query)
            if l1:
                response_text = l1["answer"]
                print(f"[PREHEAT] L1 HIT: {query[:40]}")
            else:
                # L2: semantic with matter filter
                l2 = await pcache.query_l2(query)
                if l2:
                    response_text = l2["answer"]
                    print(f"[PREHEAT] L2 HIT matter={l2.get('matter_name','')} q={query[:40]}")
    except Exception as e:
        pass  # Cache failure must not crash the main flow

    if response_text:
        # L1/L2 cache hit — skip agent workflow
        print(f"[CACHE] Preheat cache HIT, skipping agent workflow")
    else:
        # Fall through to existing semantic cache
        cache_hit = await semantic_cache.get_cache(query, user_id)
        if cache_hit:
            response_text = cache_hit["answer"]
            print(
                f"[CACHE HIT] level={cache_hit['level']} distance={cache_hit['distance']:.4f} matched='{cache_hit['matched_question']}'"
            )
        else:
            print("[AGENT] Entering agent workflow...")
        # Set session context for downstream tools (query rewrite, etc.)
        try:
            from core.query_rewrite import set_current_session
            set_current_session(session_id)
        except Exception:
            pass
        mem_context = await _extract_memory_context(user_id, session_id, query)
        # Inject current_matter from session slot into System Prompt context
        try:
            from core.query_rewrite import get_session_slot, get_current_session
            slot = get_session_slot(get_current_session() or session_id)
            matter = slot.get("current_matter", "")
            if matter:
                mem_context = f"【当前咨询事项】\n用户正在咨询: {matter}\n\n{mem_context}"
        except Exception:
            pass
        state = {
            "messages": [("user", query)],
            "user_id": user_id,
            "session_id": session_id,
            "memory_context": mem_context,
            "next_agent": "",
            "metadata": {}
        }
        config = {"configurable": {"user_id": user_id}}
        result = await asyncio.to_thread(asyncio.run, graph.ainvoke(state, config=config)) if not asyncio.iscoroutinefunction(graph.ainvoke) else await graph.ainvoke(state, config=config)
        response_text = result["messages"][-1].content

        # ── Answer guard: post-generation quality check ──────────────
        try:
            from core.answer_guard import validate_answer
            guard_pass, guard_reason = validate_answer(response_text)
            if not guard_pass:
                print(f"[GUARD] Answer blocked: {guard_reason}")
                response_text = (
                    "抱歉，我暂时无法为您提供准确答案，正在为您转接人工客服。"
                    "社区工作人员会在1个工作日内联系您，请保持电话畅通。"
                )
        except Exception:
            pass  # Guard failure must not break the main flow

        # Auto-write to preheat cache (async, non-blocking)
        try:
            from core.cache.preheat_cache import get_preheat_cache, is_fixed_answer
            pcache = get_preheat_cache()
            if pcache and pcache.available and is_fixed_answer(response_text):
                from core.retrieval.meta_filter import MetadataFilter
                filters = MetadataFilter.build_filters(query=query, auto_filter=True)
                asyncio.create_task(pcache.write(
                    question=query, answer=response_text,
                    matter_name=filters.get("category", "") + "服务",
                    category=filters.get("category", ""),
                    section_type=filters.get("section_type", ""),
                ))
        except Exception:
            pass

    # 保存短时记忆
    if memory and memory.short_term.available:
        turn = [
            {"role": "user", "content": query},
            {"role": "assistant", "content": response_text},
        ]
        await memory.save_conversation(user_id, session_id, turn)
        
    # 流式返回大模型结果
    chunk_size = 5
    for i in range(0, len(response_text), chunk_size):
        chunk = response_text[i:i+chunk_size]
        yield f"data: {json.dumps({'content': chunk})}\n\n"
        await asyncio.sleep(0.02)
        
    yield f"data: {json.dumps({'done': True})}\n\n"
