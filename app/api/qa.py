import json as json_module
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from app.services.retriever import retriever
from app.services.llm import LLMService
from app.models.schemas import AskRequest, AskResponse, SourceItem

router = APIRouter(prefix="/api/v1/qa", tags=["💬 智能问答"])

llm = LLMService()

RAG_PROMPT = """你是一个知识库助手。请严格基于以下提供的参考文档片段回答用户问题。

## 规则
- 如果参考文档中包含答案，请准确回答并引用来源。
- 如果参考文档中没有相关信息，请明确说"根据现有知识库，我无法回答这个问题"。
- 回答要简洁、准确、结构化。

## 参考文档
{context}

## 用户问题
{question}

## 回答"""


async def sse_event(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json_module.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/ask", response_model=AskResponse, summary="基础问答（一次性返回）")
async def ask(request: AskRequest):
    """向知识库提问，AI 会基于已上传的文档生成回答并附上引用来源。"""
    sources = await retriever.retrieve(request.question)
    if not sources:
        return AskResponse(
            answer="知识库中暂无文档，请先上传一些文档。",
            sources=[],
        )

    context = "\n\n---\n\n".join(
        f"[来源: {s['document_name']}]\n{s['content']}"
        for s in sources
    )

    messages = [{"role": "user", "content": RAG_PROMPT.format(context=context, question=request.question)}]
    answer = await llm.chat(messages)

    return AskResponse(
        answer=answer,
        sources=[SourceItem(**s) for s in sources],
    )


@router.post("/ask/stream", summary="流式问答（实时逐字输出）")
async def ask_stream(request: AskRequest):
    """向知识库提问，AI 会实时逐字输出回答，同时展示检索过程。"""
    async def generate():
        yield await sse_event("thinking", {"msg": "正在检索相关知识..."})
        sources = await retriever.retrieve(request.question)

        if not sources:
            yield await sse_event("done", {"answer": "知识库中暂无文档，请先上传一些文档。", "sources": []})
            return

        yield await sse_event("thinking", {"msg": f"检索完成，找到 {len(sources)} 条相关文档"})

        context = "\n\n---\n\n".join(
            f"[来源: {s['document_name']}]\n{s['content']}"
            for s in sources
        )

        messages = [{"role": "user", "content": RAG_PROMPT.format(context=context, question=request.question)}]
        yield await sse_event("thinking", {"msg": "正在生成回答..."})

        async for token in llm.chat_stream(messages):
            yield await sse_event("token", {"text": token})

        source_items = []
        for s in sources:
            source_items.append({"document_name": s["document_name"], "content": s["content"][:200], "score": s["score"]})
        yield await sse_event("done", {"sources": source_items})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# Agent endpoints
from app.services.agent import AgentService

agent = AgentService()


@router.post("/agent", summary="Agent 智能对话")
async def agent_chat(request: AskRequest):
    """让 AI Agent 自动选择工具来帮你管理知识库——搜索笔记、创建笔记、打标签等。"""
    answer = await agent.run(request.question)
    return {"answer": answer, "question": request.question}


@router.post("/agent/stream", summary="Agent 流式对话")
async def agent_chat_stream(request: AskRequest):
    """Agent 智能对话的流式版本。"""
    async def generate():
        yield await sse_event("thinking", {"msg": "Agent 正在分析你的需求..."})
        answer = await agent.run(request.question)
        yield await sse_event("done", {"answer": answer})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
