"""
Government Service Multi-Agent System - Orchestrator Router
Responsible for analyzing user intent, pre-fetching relevant memories,
and dispatching to specialized agents.

V3 Memory: Layer 1 (core profile) + Layer 2 (pre-fetch) run in parallel with routing.
"""
import os
import asyncio
from typing import Dict, Any
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from core.workflow.state import AgentState


# ── Scenario classification helpers ──────────────────────────────────

def _classify_scenario(decision: str) -> str:
    """Map routing decision to memory scenario type for Layer 2 pre-fetch."""
    scenario_map = {
        "service_agent": "service",
        "record_agent": "record",
        "policy_guide_agent": "policy",
    }
    return scenario_map.get(decision, "policy")


class OrchestratorAgent:
    """
    Central routing node (Orchestrator/Router).
    V3: runs LLM routing AND memory pre-fetch in parallel.
    """

    def __init__(self):
        dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
        load_dotenv(dotenv_path)

        self.llm = ChatOpenAI(
            api_key=os.getenv("DASHSCOPE_API_KEY"),
            model=os.getenv("MODEL", "qwen-plus"),
            base_url=os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
            temperature=0.1,
        )

    async def route(self, state: AgentState) -> Dict[str, Any]:
        """
        Analyze user input, pre-fetch memories, and determine routing.
        LLM routing and memory pre-fetch run in PARALLEL (not serial).
        """
        # 1. Extract last user message
        messages = state.get("messages", [])
        if not messages:
            last_message = ""
        else:
            last_msg_obj = messages[-1]
            if isinstance(last_msg_obj, tuple):
                last_message = last_msg_obj[1]
            elif hasattr(last_msg_obj, "content"):
                last_message = last_msg_obj.content
            else:
                last_message = str(last_msg_obj)

        user_id = state.get("user_id", "unknown")
        session_id = state.get("session_id", "unknown")
        metadata = state.get("metadata", {})

        # 1.5 ── Human transfer pre-check ────────────────────────────────
        # Check BEFORE routing: if session already transferred or triggers met
        should_handoff, handoff_reason = self._check_human_transfer(
            last_message, user_id, session_id, state
        )
        if should_handoff:
            print(f"[ROUTE] [TRANSFER] Human handoff triggered: {handoff_reason}")
            metadata["is_human_transferred"] = True
            metadata["transfer_reason"] = handoff_reason
            return {
                "next_agent": "human_handoff",
                "metadata": metadata,
            }

        # 2. Build routing prompt (Layer 1: inject existing memory_context for LLM routing)
        existing_memory = state.get("memory_context", "")
        system_prompt = self._build_routing_prompt(existing_memory)

        # 3. Launch routing AND memory pre-fetch IN PARALLEL
        routing_task = asyncio.create_task(
            self.llm.ainvoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=last_message)
            ])
        )
        memory_task = asyncio.create_task(
            self._pre_fetch_memories(user_id, last_message)
        )

        # Wait for BOTH to complete
        try:
            routing_result, memory_result = await asyncio.gather(
                routing_task, memory_task, return_exceptions=True
            )
        except Exception:
            routing_result = None
            memory_result = None

        # 4. Parse routing decision (from LLM or fallback)
        if isinstance(routing_result, Exception) or routing_result is None:
            decision = "policy_guide_agent"
            print("[ROUTE] Routing LLM failed, defaulting to policy_guide_agent")
        else:
            decision = routing_result.content.strip().lower().replace("_trigger", "").strip()

        # 5. Parse memory pre-fetch result
        l2_memories = ""
        if isinstance(memory_result, Exception):
            print(f"[ROUTE] [MEM-V3] Pre-fetch failed (will skip): {memory_result}")
        else:
            l2_memories = memory_result if memory_result else ""
            if l2_memories:
                print(f"[ROUTE] [MEM-V3] Pre-fetch returned {len(l2_memories)} chars of relevant memories")

        # 6. Assemble final memory_context: Layer 1 + Layer 2
        assembled_memory = self._assemble_memory_context(existing_memory, l2_memories)
        if assembled_memory:
            state["memory_context"] = assembled_memory
            print(f"[ROUTE] [MEM-V3] Assembled memory_context: {len(assembled_memory)} chars total")

        # 7. Auto-detect profile updates from user message
        scenario = _classify_scenario(decision)
        try:
            asyncio.create_task(self._auto_detect_profile(user_id, last_message))
        except Exception:
            pass

        # 8. Determine routing destination (3 agents)
        if decision == "service_agent":
            next_node = "record_agent"
            state["metadata"]["is_biz_workflow"] = True
            state["metadata"]["memory_scenario"] = "service"
            print("[ROUTE] Service intent → record_agent (biz workflow Step 1)")
        elif decision == "record_agent":
            next_node = "record_agent"
            state["metadata"]["is_biz_workflow"] = False
            state["metadata"]["memory_scenario"] = "record"
            print("[ROUTE] Record query intent → record_agent")
        else:
            next_node = "policy_guide_agent"
            state["metadata"]["is_biz_workflow"] = False
            state["metadata"]["memory_scenario"] = "policy"
            print("[ROUTE] Default/policy-guide intent → policy_guide_agent")

        return {"next_agent": next_node, "metadata": state.get("metadata", {})}

    # ── Human handoff helpers ───────────────────────────────────────

    @staticmethod
    @staticmethod
    def _check_human_transfer(
        message: str,
        user_id: str,
        session_id: str,
        state: dict,
    ) -> tuple:
        """
        Check if human handoff should be triggered before routing.

        Returns: (should_transfer: bool, reason: str)
        """
        from core.human_handoff import (
            should_transfer, is_transferred, check_unresolved,
            build_ticket, get_fallback_response, system_exception_ticket,
            detect_explicit_transfer, detect_sensitive, detect_ticket_in_history,
        )

        metadata = state.get("metadata", {})

        # 1. Already transferred (by metadata flag) — skip
        if is_transferred(metadata):
            return False, ""

        # 1b. Already transferred (by ticket in history) — maintain state
        messages = state.get("messages", [])
        existing_ticket = detect_ticket_in_history(messages)
        if existing_ticket:
            metadata["is_human_transferred"] = True
            metadata["ticket_id"] = existing_ticket
            state["metadata"] = metadata
            return True, f"会话已存在工单 {existing_ticket}"

        # 2. Calculate consecutive unresolved
        consecutive = metadata.get("consecutive_unresolved", 0)
        if check_unresolved(message):
            consecutive += 1
        else:
            consecutive = 0
        metadata["consecutive_unresolved"] = consecutive
        state["metadata"] = metadata

        # 3. Check transfer triggers
        msgs = state.get("messages", [])
        should_tr, reason = should_transfer(
            message=message,
            consecutive_unresolved=consecutive,
            messages=msgs,
            vector_similarity=None,
            graph_result=None,
        )

        # 4. Generate ticket if needed
        if should_tr:
            ticket_type = "complaint" if (detect_explicit_transfer(message) and detect_sensitive(message)) else "normal"
            ticket_type = "complaint" if detect_sensitive(message) else ticket_type

            # Extract recent messages from state
            recent = []
            msgs = state.get("messages", [])
            for m in msgs[-6:]:
                if isinstance(m, tuple):
                    recent.append({"role": m[0], "content": str(m[1])[:200]})
                elif hasattr(m, "content"):
                    role = getattr(m, "type", "assistant")
                    recent.append({"role": role, "content": str(m.content)[:200]})

            ticket = build_ticket(
                user_id=user_id,
                session_id=session_id,
                question=message,
                ticket_type=ticket_type,
                recent_messages=recent,
            )

            # Store ticket in metadata
            metadata["ticket_id"] = ticket["ticket_id"]
            metadata["ticket_type"] = ticket_type
            metadata["transfer_reason"] = reason
            state["metadata"] = metadata

            # Write to structured log (in production: write to MySQL)
            import json as _json
            try:
                os.makedirs(
                    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                 "..", "..", "logs"),
                    exist_ok=True,
                )
                log_path = os.path.join(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "..", "..", "logs", "tickets.jsonl",
                )
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(_json.dumps(ticket, ensure_ascii=False) + "\n")
            except Exception:
                pass

            print(f"[TRANSFER] Ticket created: {ticket['ticket_id']} type={ticket_type} reason={reason}")
            return True, reason

        return False, ""

    # ── Private helpers ──────────────────────────────────────────────

    def _build_routing_prompt(self, memory_context: str) -> str:
        """Build the routing prompt with memory context injected."""
        return f"""你是苏州某政务服务中心智能客服系统的总路由（Orchestrator）。
你的任务是根据群众的提问，决定将问题分发给哪个专业的 Agent 处理。

当前可用的子 Agent 有：
1. "policy_guide_agent" : 负责政策咨询、办事指南解答、材料清单告知。回答群众关于政策规定、办理条件、所需材料、办理流程、办理地点、常见问题等所有知识性咨询。
2. "record_agent" : 负责办件进度查询、我的申请记录、我的预约查询。只能查询当前登录用户本人的办件和预约数据。
3. "service_agent_trigger" : 当群众表达"我要预约"、"我要投诉"、"不满意"、"转人工"、"我要提建议"等需要写操作的意图时选择此项。

路由细则（高优先级）：
- 群众询问政策、怎么办、什么材料、去哪办、办理流程 → 路由到 policy_guide_agent。
- 群众询问"我的办件进度"、"我的申请状态"、"我的预约" → 路由到 record_agent。
- 群众表达预约、投诉、不满、建议、转人工 → 路由到 service_agent_trigger。

【背景记忆】：
{memory_context}

请仅输出你要路由到的名称（必须是: policy_guide_agent, record_agent, service_agent_trigger 中的一个），不要输出任何其他解释性文字。
如果你无法判断，默认输出 policy_guide_agent。
"""

    async def _pre_fetch_memories(self, user_id: str, query: str) -> str:
        """
        Layer 2 pre-fetch: run in parallel with LLM routing.
        Uses MemoryV3 module if available, otherwise returns empty string.
        Gracefully degrades on any error.
        """
        try:
            from core.memory.memory_v3 import get_memory_v3
            mem = get_memory_v3()
            if mem is None or not mem.available:
                return ""

            # Quick heuristics to classify scenario before routing completes
            # (routing is running in parallel, we use a fast rule-based pre-classification)
            pre_scenario = "policy"
            q = query.lower()
            if any(kw in q for kw in ["投诉", "不满意", "态度", "慢", "服务差"]):
                pre_scenario = "complaint"
            elif any(kw in q for kw in ["我的", "进度", "办件", "申请", "记录", "预约"]):
                pre_scenario = "record"
            elif any(kw in q for kw in ["预约", "约一个", "取号", "号"]):
                pre_scenario = "appointment"

            result = await mem.pre_fetch_memories(user_id, query, pre_scenario)
            return result

        except ImportError:
            return ""
        except Exception as e:
            print(f"[ROUTE] [MEM-V3] Pre-fetch error (skip): {e}")
            return ""

    @staticmethod
    def _assemble_memory_context(l1: str, l2: str) -> str:
        """
        Assemble final memory_context from Layer 1 + Layer 2.
        L1 ≤100 chars, L2 ≤300 chars, total ≤500 chars.
        """
        parts = []
        if l1 and l1.strip():
            parts.append(l1.strip())
        if l2 and l2.strip():
            parts.append(l2.strip())

        result = "\n\n".join(parts)
        return result[:500]  # Hard cap at 500 chars

    @staticmethod
    async def _auto_detect_profile(user_id: str, message: str) -> None:
        """Auto-detect and update user profile from message (async fire-and-forget)."""
        try:
            from core.memory.memory_v3 import get_memory_v3
            mem = get_memory_v3()
            if mem and mem.available:
                await mem.detect_and_update_profile(user_id, message)
        except Exception:
            pass
