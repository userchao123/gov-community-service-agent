import operator
from typing import Annotated, TypedDict, Any, Sequence
from langchain_core.messages import BaseMessage

class AgentState(TypedDict):
    """
    LangGraph global state for Suzhou Government Service Multi-Agent System.
    Passes information between Router, specialist Agents, and Memory.
    """
    # 消息记录，使用 operator.add 将新消息追加到列表末尾
    messages: Annotated[Sequence[BaseMessage], operator.add]
    
    # Route marker to determine next agent node
    next_agent: str
    
    # User info for authentication and memory isolation
    user_id: str
    session_id: str
    
    # Injected memory context (background context extracted from long/short-term memory)
    memory_context: str
    
    # Tool call metadata and auxiliary information
    metadata: dict[str, Any]

class AgentOutput(TypedDict):
    """Standard Agent output format."""
    response: str
    tool_calls: list[dict[str, Any]]
    metadata: dict[str, Any]
