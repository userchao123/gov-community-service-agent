"""
Government Service Multi-Agent System - LangGraph Workflow Manager (Simplified: 3 Agents)
Supports biz workflow with cross-agent state handoff (record → service).
"""

import os
import sys
from pathlib import Path
import asyncio
from typing import Literal

from langgraph.graph import StateGraph, START, END
from core.workflow.state import AgentState
from agents.orchestrator import OrchestratorAgent
from agents.policy_guide_agent import PolicyGuideAgentNode
from agents.record_agent import RecordAgentNode
from agents.service_agent import ServiceAgentNode


class AgentGraphManager:
    """LangGraph multi-agent orchestration — 3 agents: policy_guide, record, service."""

    def __init__(self):
        self.orchestrator = OrchestratorAgent()
        self.policy_guide_node = PolicyGuideAgentNode()
        self.record_node = RecordAgentNode()
        self.service_node = ServiceAgentNode()

    def _route_condition(self, state: AgentState) -> str:
        return state.get("next_agent", "policy_guide_agent")

    def _record_post_condition(self, state: AgentState) -> str:
        """If in a biz workflow (service intent), hand off to service_agent."""
        if state.get("metadata", {}).get("is_biz_workflow"):
            return "service_agent"
        return END

    def build_graph(self) -> StateGraph:
        builder = StateGraph(AgentState)

        builder.add_node("orchestrator", self.orchestrator.route)
        builder.add_node("human_handoff", self._human_handoff_handler)
        builder.add_node("policy_guide_agent", self.policy_guide_node)
        builder.add_node("record_agent", self.record_node)
        builder.add_node("service_agent", self.service_node)

        builder.add_edge(START, "orchestrator")

        builder.add_conditional_edges("orchestrator", self._route_condition, {
            "policy_guide_agent": "policy_guide_agent",
            "record_agent": "record_agent",
            "human_handoff": "human_handoff",
        })

        builder.add_conditional_edges("record_agent", self._record_post_condition, {
            "service_agent": "service_agent",
            END: END,
        })

        builder.add_edge("policy_guide_agent", END)
        builder.add_edge("service_agent", END)
        builder.add_edge("human_handoff", END)

        return builder.compile()

    @staticmethod
    def _human_handoff_handler(state: AgentState):
        from core.human_handoff import get_fallback_response
        from langchain_core.messages import AIMessage
        metadata = state.get("metadata", {})
        ticket_id = metadata.get("ticket_id", "未知工单号")
        if metadata.get("is_human_transferred"):
            response = f"您的工单 {ticket_id} 已提交，工作人员正在处理中。如需补充信息可以直接留言。"
        else:
            response = get_fallback_response(ticket_id)
        return {"messages": [AIMessage(content=response)], "next_agent": ""}


async def test_graph():
    manager = AgentGraphManager()
    graph = manager.build_graph()
    print("[START] Starting Suzhou Government Service Multi-Agent System (3-Agent)...")
    print("=" * 60)

    state: AgentState = {
        "messages": [("user", "办理苏州市身份证到期换领需要什么材料？")],
        "user_id": "user_1001", "session_id": "test_1",
        "memory_context": "", "next_agent": "", "metadata": {}
    }
    print(f"User: {state['messages'][0][1]}")
    result = await graph.ainvoke(state)
    print(f"AI: {result['messages'][-1].content}\n")

    state["messages"] = result["messages"]
    state["messages"].append(("user", "帮我查一下我最近的办件申请记录"))
    print(f"User: {state['messages'][-1][1]}")
    result = await graph.ainvoke(state)
    print(f"AI: {result['messages'][-1].content}\n")


if __name__ == "__main__":
    asyncio.run(test_graph())
