import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from app.services.retriever import retriever
from app.services.llm import LLMService
from app.models.schemas import AskRequest, AskResponse, SourceItem

router = APIRouter(prefix="/api/v1/qa", tags=["qa"])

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


@router.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest):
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
