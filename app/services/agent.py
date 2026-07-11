import json as json_module
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from app.services.llm import LLMService
from app.services.tools import ALL_TOOLS


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


TOOLS_BY_NAME = {t.name: t for t in ALL_TOOLS}
TOOLS_DESC = "\n".join(f"- {t.name}: {t.description}" for t in ALL_TOOLS)

SYSTEM_PROMPT = """你是一个智能笔记助手 Agent。你可以使用以下工具帮助用户管理知识库：

{TOOLS_DESC}

规则:
1. 根据用户意图选择最合适的工具
2. 如果有多个无依赖的工具可用，并发调用它们
3. 用中文回复，简洁清晰
4. 如果用户的请求超出工具范围，告知用户你目前能做什么"""


class AgentService:
    def __init__(self):
        self.llm = LLMService()
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(AgentState)

        workflow.add_node("agent", self._agent_node)
        workflow.add_node("tools", self._tool_node)

        workflow.set_entry_point("agent")
        workflow.add_conditional_edges(
            "agent",
            self._should_continue,
            {"tools": "tools", "end": END},
        )
        workflow.add_edge("tools", "agent")

        return workflow.compile()

    async def _agent_node(self, state: AgentState) -> dict:
        messages = state["messages"]
        formatted = [{"role": "system", "content": SYSTEM_PROMPT.format(TOOLS_DESC=TOOLS_DESC)}]

        for msg in messages:
            if isinstance(msg, HumanMessage):
                formatted.append({"role": "user", "content": msg.content})
            elif isinstance(msg, AIMessage):
                content = msg.content or ""
                tool_calls = []
                if hasattr(msg, "tool_calls") and msg.tool_calls:
                    for tc in msg.tool_calls:
                        args = tc.get("args", {})
                        if isinstance(args, str):
                            try:
                                args = json_module.loads(args)
                            except (json_module.JSONDecodeError, TypeError):
                                args = {}
                        tool_calls.append({
                            "id": tc.get("id", ""),
                            "type": "function",
                            "function": {"name": tc["name"], "arguments": json_module.dumps(args, ensure_ascii=False)},
                        })
                formatted.append({"role": "assistant", "content": content, "tool_calls": tool_calls} if tool_calls else {"role": "assistant", "content": content})
            elif isinstance(msg, ToolMessage):
                formatted.append({"role": "tool", "tool_call_id": msg.tool_call_id, "content": msg.content})

        tools_schema = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": {
                        "type": "object",
                        "properties": {
                            k: {"type": "string", "description": v.description or ""}
                            for k, v in t.args_schema.model_fields.items()
                        } if hasattr(t, "args_schema") and t.args_schema else {},
                        "required": [],
                    },
                },
            }
            for t in ALL_TOOLS
        ]

        client = await self.llm._get_client()
        resp = await client.post(
            "/v1/chat/completions",
            json={
                "model": self.llm.model,
                "messages": formatted,
                "temperature": 0.7,
                "tools": tools_schema,
            },
        )
        resp.raise_for_status()
        data = resp.json()
        choice = data["choices"][0]
        msg = choice["message"]

        ai_message = AIMessage(content=msg.get("content", ""))
        if msg.get("tool_calls"):
            ai_message.tool_calls = [
                {
                    "id": tc["id"],
                    "name": tc["function"]["name"],
                    "args": json_module.loads(tc["function"]["arguments"]) if isinstance(tc["function"]["arguments"], str) else tc["function"]["arguments"],
                }
                for tc in msg["tool_calls"]
            ]
        return {"messages": [ai_message]}

    async def _tool_node(self, state: AgentState) -> dict:
        last_msg = state["messages"][-1]
        results = []
        for tc in last_msg.tool_calls:
            tool = TOOLS_BY_NAME.get(tc["name"])
            if tool:
                try:
                    result = tool.invoke(tc["args"])
                except Exception as e:
                    result = f"工具执行错误: {str(e)}"
                results.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))
        return {"messages": results}

    def _should_continue(self, state: AgentState) -> str:
        last_msg = state["messages"][-1]
        if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
            return "tools"
        return "end"

    async def run(self, user_input: str) -> str:
        initial = {"messages": [HumanMessage(content=user_input)]}
        result = await self.graph.ainvoke(initial)
        last_msg = result["messages"][-1]
        return last_msg.content
