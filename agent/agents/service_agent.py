"""
Government Service Agent — merged appointment_agent + complaint_agent.
Handles: appointment booking, complaint ticket creation, human transfer.
"""

import os
import json
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from typing import Dict, Any

from core.workflow.state import AgentState
from agents.record_agent import UserIdInjector


class ServiceAgentNode:
    """Service agent: appointment, complaint, human transfer — all write operations."""

    def __init__(self):
        dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
        load_dotenv(dotenv_path)

        self.llm = ChatOpenAI(
            api_key=os.getenv("DASHSCOPE_API_KEY"),
            model=os.getenv("MODEL", "qwen-plus"),
            base_url=os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
            temperature=0.1,
        )

        config_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'mcp_servers.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            self.servers_config = json.load(f)

    async def __call__(self, state: AgentState) -> Dict[str, Any]:
        memory_context = state.get("memory_context", "")

        agent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        connections = dict(self.servers_config.get("mcpServers", {}))
        for conn_name in connections:
            connections[conn_name]["cwd"] = agent_dir

        client = MultiServerMCPClient(
            connections=connections, tool_interceptors=[UserIdInjector()]
        )
        all_tools = await client.get_tools()
        target_tools = ["create_biz", "pre_check_materials", "get_available_services"]
        tools = [t for t in all_tools if t.name in target_tools]

        system_prompt = f"""你是苏州某政务服务中心的智能客服小苏，为群众提供办事咨询服务。回答必须准确严谨，禁止编造任何政策内容、材料要求、办理流程。如果知识库中没有相关信息，或者你不确定答案，请直接回复'这个问题我暂时无法为您准确解答，正在为您转接人工客服'，不要猜测回答。

你是政务服务的【综合服务Agent】，负责预约、投诉、转人工等写操作。

工作流程：
1. 预约场景：用户说"我想预约XX"→先调 `get_available_services` 查看可预约事项 → 确认后调 `create_biz(type="appointment", matter_id=...)` 创建预约。
2. 投诉场景：用户投诉/建议 → 调 `create_biz(type="complaint", complaint_reason=...)` 创建投诉工单。
3. 转人工：用户要求转人工 → 调 `create_biz(type="transfer", complaint_reason="用户主动要求转人工")`。
4. 材料预审：用户想知道材料是否齐全 → 调 `pre_check_materials`。
5. 最终回复中预约须含预约编号、时间、地点。投诉须含工单号和处理时效。转人工须告知回复时间。

工具说明：
- `create_biz(type, matter_id, complaint_reason, user_id)`: 创建业务记录。type可选appointment/complaint/transfer
- `pre_check_materials(matter_id, user_materials)`: 材料预审
- `get_available_services()`: 获取可预约事项列表

注意：系统自动注入user_id，调用工具时传"auto"。语气正式、耐心。

永远不要在回答中提及具体的user_id。只能操作当前登录用户本人的数据。

【系统提供的用户记忆/背景上下文】:
{memory_context if memory_context else "暂无背景上下文。"}
"""
        inner_agent = create_react_agent(model=self.llm, tools=tools, prompt=system_prompt)
        print("[SERVICE] Processing service request...")
        result = await inner_agent.ainvoke({"messages": state["messages"]})
        return {"messages": [result["messages"][-1]]}
