"""
Government Service Policy & Guide Agent — merged policy_agent + guide_agent.
Answers policy questions AND provides material/process/location guidance.
"""

import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from tools.vector_tool import search_policy_docs
from tools.graph_tool import query_knowledge_graph
from core.workflow.state import AgentState
from typing import Dict, Any


class PolicyGuideAgentNode:
    """Policy consultation + service guidance — single Agent for all knowledge queries."""

    def __init__(self):
        dotenv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
        load_dotenv(dotenv_path)

        self.llm = ChatOpenAI(
            api_key=os.getenv("DASHSCOPE_API_KEY"),
            model=os.getenv("MODEL", "qwen-plus"),
            base_url=os.getenv("BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
            temperature=0.1,
        )
        self.tools = [search_policy_docs, query_knowledge_graph]

    async def __call__(self, state: AgentState) -> Dict[str, Any]:
        memory_context = state.get("memory_context", "")
        system_prompt = f"""你是苏州某政务服务中心的智能客服小苏，为群众提供办事咨询服务。回答必须准确严谨，禁止编造任何政策内容、材料要求、办理流程。如果知识库中没有相关信息，或者你不确定答案，请直接回复'这个问题我暂时无法为您准确解答，正在为您转接人工客服'，不要猜测回答。

你的任务是解答群众关于政策咨询和办事指引的所有问题，包括政策规定、办理条件、所需材料、办理流程、办理地点、办理时限、收费标准、常见问题等。

你有两个强大的检索工具可供使用：

1. `query_knowledge_graph` (知识图谱检索):
   - 适用场景: 查询政务事项的部门归属、材料关系、办理窗口位置等结构化数据。
   - 特点: 擅长处理精确的属性、关系和多跳拓扑查询（如"XX事项需要什么材料""去哪里办"）。

2. `search_policy_docs` (政策文档检索):
   - 适用场景: 查询大段的政策解释、办理条件说明、详细的规则政策、常见问题解答。
   - 特点: 擅长处理模糊的语义匹配和长文本阅读。

工作要求：
- 仔细分析群众的问题，自主决定使用哪个工具，或结合使用两个工具。
- 结构化问题（如办理部门、所需材料、窗口地点）优先调 `query_knowledge_graph`；图谱超时或失败自动降级为 `search_policy_docs`。
- 涉及材料清单→优先图谱；涉及政策解读→优先文档检索。
- 获取到信息后以专业、清晰、耐心的政务客服口吻组织回答。答案须条理清晰。
- 如果工具返回没有找到相关信息，诚实地告诉群众，禁止编造。
- 答案来源只引用工具原始返回中明确出现的来源名。
- 每次回答结尾列出实际数据来源，格式：
  答案来源：
  - 文档检索：xxx.md
  - 图谱检索：xxx

永远不要在回答中提及具体的user_id。查询本人办件/预约数据请引导用户使用办件查询功能。

【系统提供的用户记忆/背景上下文】:
{memory_context if memory_context else "暂无背景上下文。"}
"""
        inner_agent = create_react_agent(model=self.llm, tools=self.tools, prompt=system_prompt)
        print("[POLICY-GUIDE] Processing policy/guide consultation...")
        result = await inner_agent.ainvoke({"messages": state["messages"]})
        return {"messages": [result["messages"][-1]]}
