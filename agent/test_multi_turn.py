import asyncio
from core.workflow.graph_manager import AgentGraphManager

async def test_multi_turn():
    manager = AgentGraphManager()
    graph = manager.build_graph()

    state = {
        "messages": [],
        "user_id": "user_999",
        "session_id": "test_session_multi",
        "memory_context": "",
        "next_agent": "",
        "metadata": {}
    }

    # Round 1: Policy consultation
    user_msg_1 = "我想了解办理身份证到期换领需要哪些材料？"
    print(f"\nUser: {user_msg_1}")
    state["messages"].append(("user", user_msg_1))
    result = await graph.ainvoke(state)
    state["messages"] = result["messages"]
    print(f"\nAI: {result['messages'][-1].content}\n")

    # Round 2: Follow-up record query
    user_msg_2 = "那帮我查一下我最近的办件记录"
    print(f"\nUser: {user_msg_2}")
    state["messages"].append(("user", user_msg_2))

    # Pass user_id via config so MCP interceptors can read it
    config = {"configurable": {"user_id": "user_999"}}
    result = await graph.ainvoke(state, config=config)
    print(f"\nAI: {result['messages'][-1].content}\n")

if __name__ == "__main__":
    asyncio.run(test_multi_turn())
