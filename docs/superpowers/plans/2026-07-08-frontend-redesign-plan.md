# Frontend Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the RAG NoteBook frontend from a single-file dark theme to a modern minimalist light theme with conversation history, Markdown rendering, and polished document cards.

**Architecture:** Backend adds conversations/messages SQLite tables and a REST API via a new FastAPI router. Frontend splits into modular CSS + JS files with marked.js/highlight.js CDN for Markdown rendering. Existing QA endpoints gain an optional `conversation_id` field to save messages.

**Tech Stack:** FastAPI, SQLAlchemy, SQLite, vanilla JS, marked.js, highlight.js

---

### Task 1: Add conversation and message database models

**Files:**
- Modify: `app/db/database.py`

- [ ] **Step 1: Add ConversationModel and MessageModel to database.py**

```python
# Add after NoteModel class (before Base.metadata.create_all)

class ConversationModel(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(200), nullable=False, default="新对话")
    mode = Column(String(20), nullable=False, default="stream")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class MessageModel(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON, default=list)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
```

New tables will be auto-created by the existing `Base.metadata.create_all(bind=engine)` call.

- [ ] **Step 2: Run app to verify tables are created**

```bash
cd D:\claude\rag-notebook && python -c "from app.db.database import engine, Base; Base.metadata.create_all(bind=engine); print('Tables created OK')"
```

Expected: `Tables created OK`

- [ ] **Step 3: Commit**

```bash
git add app/db/database.py && git commit -m "feat: add ConversationModel and MessageModel for conversation history"
```

---

### Task 2: Add conversation Pydantic schemas

**Files:**
- Modify: `app/models/schemas.py`

- [ ] **Step 1: Add schemas and update AskRequest**

```python
# Add at bottom of schemas.py, before ErrorResponse

from typing import Optional as _Optional


class ConversationCreate(BaseModel):
    title: str = Field(default="新对话", description="对话标题")
    mode: str = Field(default="stream", description="对话模式: ask/stream/agent")


class ConversationItem(BaseModel):
    id: str = Field(description="对话ID")
    title: str = Field(description="对话标题")
    mode: str = Field(description="对话模式")
    created_at: str = Field(description="创建时间")
    updated_at: str = Field(description="最后更新时间")


class ConversationListResponse(BaseModel):
    conversations: list[ConversationItem] = Field(description="对话列表")
    total: int = Field(description="对话总数")


class MessageItem(BaseModel):
    id: str = Field(description="消息ID")
    role: str = Field(description="角色: user/assistant")
    content: str = Field(description="消息内容")
    sources: list[SourceItem] = Field(default_factory=list, description="参考来源")
    created_at: str = Field(description="创建时间")


class ConversationDetail(BaseModel):
    id: str = Field(description="对话ID")
    title: str = Field(description="对话标题")
    mode: str = Field(description="对话模式")
    messages: list[MessageItem] = Field(description="消息列表")
    created_at: str = Field(description="创建时间")
    updated_at: str = Field(description="最后更新时间")


class ConversationUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="新标题")


# Update AskRequest to accept optional conversation_id
class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="你想问的问题")
    conversation_id: _Optional[str] = Field(default=None, description="对话ID，传入后问答将保存到该对话")
```

- [ ] **Step 2: Commit**

```bash
git add app/models/schemas.py && git commit -m "feat: add conversation schemas and update AskRequest with conversation_id"
```

---

### Task 3: Create conversations API router

**Files:**
- Create: `app/api/conversations.py`

- [ ] **Step 1: Write the conversations router**

```python
"""对话历史管理 API"""
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from sqlalchemy import desc
from app.db.database import SessionLocal, ConversationModel, MessageModel
from app.models.schemas import (
    ConversationCreate, ConversationItem, ConversationListResponse,
    ConversationDetail, ConversationUpdate, MessageItem,
)

router = APIRouter(prefix="/api/v1/conversations", tags=["💬 对话历史"])


@router.post("", response_model=ConversationItem, summary="创建新对话")
async def create_conversation(body: ConversationCreate):
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        conv = ConversationModel(
            title=body.title,
            mode=body.mode,
            created_at=now,
            updated_at=now,
        )
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return ConversationItem(
            id=conv.id,
            title=conv.title,
            mode=conv.mode,
            created_at=conv.created_at.isoformat(),
            updated_at=conv.updated_at.isoformat(),
        )
    finally:
        db.close()


@router.get("", response_model=ConversationListResponse, summary="对话列表")
async def list_conversations():
    db = SessionLocal()
    try:
        convs = db.query(ConversationModel).order_by(desc(ConversationModel.updated_at)).all()
        items = [
            ConversationItem(
                id=c.id,
                title=c.title,
                mode=c.mode,
                created_at=c.created_at.isoformat(),
                updated_at=c.updated_at.isoformat(),
            )
            for c in convs
        ]
        return ConversationListResponse(conversations=items, total=len(items))
    finally:
        db.close()


@router.get("/{conv_id}", response_model=ConversationDetail, summary="对话详情")
async def get_conversation(conv_id: str):
    db = SessionLocal()
    try:
        conv = db.query(ConversationModel).filter(ConversationModel.id == conv_id).first()
        if not conv:
            raise HTTPException(404, "对话不存在")
        msgs = db.query(MessageModel).filter(
            MessageModel.conversation_id == conv_id
        ).order_by(MessageModel.created_at).all()
        return ConversationDetail(
            id=conv.id,
            title=conv.title,
            mode=conv.mode,
            messages=[
                MessageItem(
                    id=m.id,
                    role=m.role,
                    content=m.content,
                    sources=m.sources or [],
                    created_at=m.created_at.isoformat(),
                )
                for m in msgs
            ],
            created_at=conv.created_at.isoformat(),
            updated_at=conv.updated_at.isoformat(),
        )
    finally:
        db.close()


@router.put("/{conv_id}", response_model=ConversationItem, summary="更新对话标题")
async def update_conversation(conv_id: str, body: ConversationUpdate):
    db = SessionLocal()
    try:
        conv = db.query(ConversationModel).filter(ConversationModel.id == conv_id).first()
        if not conv:
            raise HTTPException(404, "对话不存在")
        conv.title = body.title
        conv.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(conv)
        return ConversationItem(
            id=conv.id,
            title=conv.title,
            mode=conv.mode,
            created_at=conv.created_at.isoformat(),
            updated_at=conv.updated_at.isoformat(),
        )
    finally:
        db.close()


@router.delete("/{conv_id}", summary="删除对话")
async def delete_conversation(conv_id: str):
    db = SessionLocal()
    try:
        conv = db.query(ConversationModel).filter(ConversationModel.id == conv_id).first()
        if not conv:
            raise HTTPException(404, "对话不存在")
        db.query(MessageModel).filter(MessageModel.conversation_id == conv_id).delete()
        db.delete(conv)
        db.commit()
        return {"status": "deleted", "id": conv_id}
    finally:
        db.close()
```

- [ ] **Step 2: Commit**

```bash
git add app/api/conversations.py && git commit -m "feat: add conversations CRUD API"
```

---

### Task 4: Update QA endpoints to save messages to conversations

**Files:**
- Modify: `app/api/qa.py`

- [ ] **Step 1: Add helper to save messages and generate title**

Add a helper function and modify the three endpoints. Insert at top of file, after the `agent = AgentService()` line:

```python
import json as _json
from datetime import datetime, timezone as _timezone
from app.db.database import SessionLocal, ConversationModel, MessageModel
from app.services.llm import LLMService as _LLMService


_title_llm = _LLMService()


async def _save_message(conv_id: str, role: str, content: str, sources: list | None = None):
    """Save a message to a conversation and update its timestamp."""
    db = SessionLocal()
    try:
        msg = MessageModel(
            conversation_id=conv_id,
            role=role,
            content=content,
            sources=sources or [],
            created_at=datetime.now(_timezone.utc),
        )
        db.add(msg)
        # update conversation timestamp
        conv = db.query(ConversationModel).filter(ConversationModel.id == conv_id).first()
        if conv:
            conv.updated_at = datetime.now(_timezone.utc)
            # Auto-generate title after first user message
            if conv.title == "新对话" and role == "user":
                try:
                    title = await _title_llm.chat([
                        {"role": "user", "content": f"根据以下问题，生成一个8字以内的简短对话标题，只输出标题本身，不要任何其他内容：\n{content}"}
                    ], temperature=0.3)
                    conv.title = title.strip()[:20]
                except Exception:
                    pass  # Title generation is best-effort; don't block
        db.commit()
    finally:
        db.close()
```

- [ ] **Step 2: Modify the `/ask` endpoint to accept and save conversation_id**

In the `ask` function, add after the `return AskResponse(...)` line and before the return:

```python
    if request.conversation_id:
        await _save_message(request.conversation_id, "user", request.question)
        source_items = [SourceItem(**s) for s in sources]
        await _save_message(request.conversation_id, "assistant", answer, [s.model_dump() for s in source_items])
```

And modify the early return (when no sources) to also save:

```python
    if not sources:
        answer = "知识库中暂无文档，请先上传一些文档。"
        if request.conversation_id:
            await _save_message(request.conversation_id, "user", request.question)
            await _save_message(request.conversation_id, "assistant", answer)
        return AskResponse(answer=answer, sources=[])
```

Wait, the `_save_message` function is async and the `ask` function is already async. The `_save_message` calls `_title_llm.chat` which is async. Both need to run in the background ideally so we don't block the response. Let me not make title generation block the response.

Actually, let me keep it simple — in the `/ask` endpoint, save messages synchronously (the title gen will fire-and-forget via asyncio). But in a FastAPI async function, we can just await it normally. The title gen is only on the first message, so it's a one-time ~1s delay. That's acceptable.

But wait — there's a subtlety. The `_save_message` function opens its own db session, which is fine. But we need to make sure the user message is saved before the assistant message, and that both complete before the response is returned. Actually, we can save the user message first, then the assistant message after the LLM responds.

Let me revise this approach. The cleanest way:

For `/ask`:
1. If conversation_id, save user message
2. Do retrieval + LLM
3. If conversation_id, save assistant message + sources
4. Return

For `/ask/stream`:
1. If conversation_id, save user message (before streaming)
2. Stream tokens, accumulate answer
3. After done, if conversation_id, save assistant message

For `/agent`:
1. If conversation_id, save user message
2. Run agent
3. If conversation_id, save assistant message

- [ ] **Step 2 (revised): Modify `/ask` endpoint**

Replace the `/ask` endpoint body:

```python
@router.post("/ask", response_model=AskResponse, summary="基础问答（一次性返回）")
async def ask(request: AskRequest):
    """向知识库提问，AI 会基于已上传的文档生成回答并附上引用来源。"""
    if request.conversation_id:
        await _save_message(request.conversation_id, "user", request.question)

    sources = await retriever.retrieve(request.question)
    if not sources:
        answer = "知识库中暂无文档，请先上传一些文档。"
        if request.conversation_id:
            await _save_message(request.conversation_id, "assistant", answer)
        return AskResponse(answer=answer, sources=[])

    context = "\n\n---\n\n".join(
        f"[来源: {s['document_name']}]\n{s['content']}"
        for s in sources
    )

    messages = [{"role": "user", "content": RAG_PROMPT.format(context=context, question=request.question)}]
    answer = await llm.chat(messages)

    source_items = [SourceItem(**s) for s in sources]
    if request.conversation_id:
        await _save_message(request.conversation_id, "assistant", answer, [s.model_dump() for s in source_items])

    return AskResponse(answer=answer, sources=source_items)
```

- [ ] **Step 3: Modify `/ask/stream` endpoint**

Replace the `ask_stream` function's `generate()` inner:

```python
@router.post("/ask/stream", summary="流式问答（实时逐字输出）")
async def ask_stream(request: AskRequest):
    """向知识库提问，AI 会实时逐字输出回答，同时展示检索过程。"""
    async def generate():
        if request.conversation_id:
            await _save_message(request.conversation_id, "user", request.question)

        yield await sse_event("thinking", {"msg": "正在检索相关知识..."})
        sources = await retriever.retrieve(request.question)

        if not sources:
            answer = "知识库中暂无文档，请先上传一些文档。"
            if request.conversation_id:
                await _save_message(request.conversation_id, "assistant", answer)
            yield await sse_event("done", {"answer": answer, "sources": []})
            return

        yield await sse_event("thinking", {"msg": f"检索完成，找到 {len(sources)} 条相关文档"})

        context = "\n\n---\n\n".join(
            f"[来源: {s['document_name']}]\n{s['content']}"
            for s in sources
        )

        messages = [{"role": "user", "content": RAG_PROMPT.format(context=context, question=request.question)}]
        yield await sse_event("thinking", {"msg": "正在生成回答..."})

        full_answer = ""
        async for token in llm.chat_stream(messages):
            full_answer += token
            yield await sse_event("token", {"text": token})

        source_items = []
        for s in sources:
            source_items.append({"document_name": s["document_name"], "content": s["content"][:200], "score": s["score"]})

        if request.conversation_id:
            await _save_message(request.conversation_id, "assistant", full_answer, source_items)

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
```

- [ ] **Step 4: Modify `/agent` endpoint**

Replace:

```python
@router.post("/agent", summary="Agent 智能对话")
async def agent_chat(request: AskRequest):
    """让 AI Agent 自动选择工具来帮你管理知识库——搜索笔记、创建笔记、打标签等。"""
    if request.conversation_id:
        await _save_message(request.conversation_id, "user", request.question)
    answer = await agent.run(request.question)
    if request.conversation_id:
        await _save_message(request.conversation_id, "assistant", answer)
    return {"answer": answer, "question": request.question}
```

- [ ] **Step 5: Commit**

```bash
git add app/api/qa.py && git commit -m "feat: save QA messages to conversations with auto-title generation"
```

---

### Task 5: Fix document list to return real chunk_count

**Files:**
- Modify: `app/api/documents.py`
- Modify: `app/db/vector_store.py`

- [ ] **Step 1: Add count_by_doc_id method to VectorStore**

Add to `app/db/vector_store.py`:

```python
    def count_chunks_by_doc_id(self, doc_id: str) -> int:
        result = self._collection.get(where={"doc_id": doc_id})
        return len(result["ids"])
```

- [ ] **Step 2: Use it in document list endpoint**

In `app/api/documents.py`, modify the `list_documents` function to query real chunk counts:

```python
@router.get("", response_model=DocumentListResponse, summary="文档列表")
async def list_documents():
    upload_dir = Path(settings.upload_dir)
    docs = []
    if upload_dir.exists():
        for f in sorted(upload_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if f.is_file():
                doc_id = f.stem
                chunk_count = vector_store.count_chunks_by_doc_id(doc_id)
                docs.append(DocumentItem(
                    id=doc_id,
                    filename=f.name,
                    chunk_count=chunk_count,
                    created_at=str(f.stat().st_mtime),
                ))
    return DocumentListResponse(documents=docs, total=len(docs))
```

- [ ] **Step 3: Commit**

```bash
git add app/db/vector_store.py app/api/documents.py && git commit -m "fix: return real chunk_count in document list API"
```

---

### Task 6: Register conversations router in main.py

**Files:**
- Modify: `app/main.py`

- [ ] **Step 1: Add import and router registration**

```python
from app.api import documents, qa, conversations

# After app.include_router(qa.router):
app.include_router(conversations.router)
```

- [ ] **Step 2: Verify all routes are registered**

```bash
cd D:\claude\rag-notebook && python -c "from app.main import app; routes = [r.path for r in app.routes if hasattr(r, 'path')]; print('\n'.join(sorted(routes)))"
```

Expected output includes `/api/v1/conversations` and `/api/v1/conversations/{conv_id}`.

- [ ] **Step 3: Commit**

```bash
git add app/main.py && git commit -m "feat: register conversations API router"
```

---

### Task 7: Create frontend CSS (modern minimalist style)

**Files:**
- Create: `static/css/style.css`

- [ ] **Step 1: Write complete style.css**

```css
/* === Reset & Base === */
*, *::before, *::after { margin: 0; padding: 0; box-sizing: border-box; }
body {
  font-family: -apple-system, "Microsoft YaHei", sans-serif;
  background: #f8f9fa; color: #1a1a2e;
  height: 100vh; display: flex;
}
a { color: #7c3aed; text-decoration: none; }
a:hover { text-decoration: underline; }

/* === Layout === */
.sidebar {
  width: 280px; min-width: 280px;
  background: #ffffff;
  border-right: 1px solid #e5e7eb;
  display: flex; flex-direction: column;
  padding: 20px 16px; gap: 20px;
  overflow-y: auto;
}
.sidebar-section { display: flex; flex-direction: column; gap: 8px; }
.sidebar-label {
  font-size: 11px; font-weight: 600;
  color: #9ca3af; text-transform: uppercase;
  letter-spacing: 0.5px; padding: 0 4px;
}
.main {
  flex: 1; display: flex; flex-direction: column;
  min-width: 0;
}

/* === Header === */
.header {
  padding: 14px 24px;
  border-bottom: 1px solid #e5e7eb;
  background: #ffffff;
  display: flex; align-items: center; gap: 12px;
}
.header-title {
  font-size: 15px; font-weight: 600;
  border: none; background: transparent; color: #1a1a2e;
  outline: none; flex: 1; padding: 4px 0;
}
.header-title:focus { border-bottom: 2px solid #7c3aed; }
.header-dot { width: 8px; height: 8px; background: #059669; border-radius: 50%; flex-shrink: 0; }
.header-actions { display: flex; gap: 8px; }

/* === Messages === */
.messages {
  flex: 1; overflow-y: auto; padding: 24px;
  display: flex; flex-direction: column; gap: 20px;
  background: #f8f9fa;
}
.msg { display: flex; gap: 12px; max-width: 82%; animation: fadeIn 0.25s ease; }
.msg.user { align-self: flex-end; flex-direction: row-reverse; }
.msg.assistant { align-self: flex-start; }
.msg .avatar {
  width: 34px; height: 34px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 15px; flex-shrink: 0;
}
.msg.user .avatar { background: #7c3aed; color: #fff; }
.msg.assistant .avatar { background: #f3f4f6; }
.msg .bubble {
  border-radius: 12px; padding: 12px 16px;
  font-size: 14px; line-height: 1.65; word-break: break-word;
}
.msg.user .bubble { background: #f5f3ff; border: 1px solid #e9d5ff; }
.msg.assistant .bubble { background: #ffffff; border: 1px solid #e5e7eb; box-shadow: 0 1px 2px rgba(0,0,0,0.04); }

/* Markdown content inside assistant bubble */
.bubble h1, .bubble h2, .bubble h3 { margin: 12px 0 6px; font-size: 1.1em; }
.bubble h1 { font-size: 1.2em; }
.bubble p { margin: 4px 0; }
.bubble ul, .bubble ol { padding-left: 20px; margin: 4px 0; }
.bubble code { background: #f3f4f6; padding: 2px 6px; border-radius: 4px; font-size: 0.9em; }
.bubble pre { margin: 8px 0; border-radius: 8px; overflow: hidden; position: relative; }
.bubble pre code { background: none; padding: 0; }
.bubble pre .copy-btn {
  position: absolute; top: 8px; right: 8px;
  background: rgba(255,255,255,0.1); color: #ccc;
  border: none; border-radius: 4px; padding: 4px 8px;
  font-size: 11px; cursor: pointer; opacity: 0; transition: 0.2s;
}
.bubble pre:hover .copy-btn { opacity: 1; }
.bubble pre .copy-btn:hover { background: rgba(255,255,255,0.2); color: #fff; }
.bubble table { border-collapse: collapse; margin: 8px 0; width: 100%; }
.bubble th, .bubble td { border: 1px solid #e5e7eb; padding: 6px 10px; text-align: left; font-size: 13px; }
.bubble th { background: #f9fafb; font-weight: 600; }

/* Sources */
.sources { margin-top: 10px; font-size: 12px; }
.sources summary { color: #7c3aed; cursor: pointer; font-weight: 500; }
.source-item {
  margin: 4px 0; padding: 6px 10px;
  background: #f9fafb; border-radius: 6px;
  border-left: 2px solid #7c3aed;
  font-size: 12px; color: #6b7280;
}

/* Streaming cursor */
.streaming-cursor::after {
  content: "▊"; animation: blink 1s step-end infinite;
  color: #7c3aed;
}
@keyframes blink { 50% { opacity: 0; } }

/* === Input Area === */
.input-area {
  padding: 16px 24px; border-top: 1px solid #e5e7eb;
  background: #ffffff; display: flex; gap: 10px; align-items: flex-end;
}
.input-area textarea {
  flex: 1; padding: 10px 14px; border-radius: 10px;
  border: 1px solid #e5e7eb; background: #f9fafb; color: #1a1a2e;
  font-size: 14px; font-family: inherit; outline: none;
  resize: none; min-height: 42px; max-height: 160px;
  line-height: 1.5; transition: border-color 0.2s;
}
.input-area textarea:focus { border-color: #7c3aed; background: #fff; }
.input-area .mode-group { display: flex; gap: 2px; }
.input-area .mode-btn {
  padding: 6px 10px; border: 1px solid #e5e7eb;
  background: #fff; color: #6b7280; cursor: pointer;
  font-size: 12px; transition: 0.2s; white-space: nowrap;
}
.input-area .mode-btn:first-child { border-radius: 6px 0 0 6px; }
.input-area .mode-btn:last-child { border-radius: 0 6px 6px 0; }
.input-area .mode-btn.active { background: #7c3aed; border-color: #7c3aed; color: #fff; }
.input-area .send-btn {
  padding: 10px 22px; border-radius: 10px;
  background: #7c3aed; color: #fff; border: none;
  cursor: pointer; font-size: 14px; font-weight: 500;
  transition: 0.2s; flex-shrink: 0;
}
.input-area .send-btn:hover { background: #6d28d9; }
.input-area .send-btn:disabled { opacity: 0.4; cursor: not-allowed; }

/* === Sidebar: New Conversation Button === */
.new-conv-btn {
  width: 100%; padding: 10px;
  border: 1px dashed #d1d5db; border-radius: 8px;
  background: #f9fafb; color: #374151; cursor: pointer;
  font-size: 13px; transition: 0.2s; text-align: center;
}
.new-conv-btn:hover { border-color: #7c3aed; color: #7c3aed; background: #f5f3ff; }

/* === Sidebar: Conversation List === */
.conv-list { display: flex; flex-direction: column; gap: 2px; }
.conv-item {
  padding: 8px 10px; border-radius: 8px; cursor: pointer;
  display: flex; justify-content: space-between; align-items: center;
  transition: 0.15s; font-size: 13px; position: relative;
}
.conv-item:hover { background: #f3f4f6; }
.conv-item.active { background: #f5f3ff; }
.conv-item.active::before {
  content: ""; position: absolute; left: 0; top: 6px; bottom: 6px;
  width: 3px; background: #7c3aed; border-radius: 0 2px 2px 0;
}
.conv-item .conv-info { overflow: hidden; flex: 1; }
.conv-item .conv-title { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.conv-item .conv-time { font-size: 11px; color: #9ca3af; margin-top: 2px; }
.conv-item .conv-del {
  color: #d1d5db; font-size: 14px; flex-shrink: 0;
  padding: 2px 6px; border-radius: 4px; opacity: 0; transition: 0.15s;
}
.conv-item:hover .conv-del { opacity: 1; }
.conv-item .conv-del:hover { color: #ef4444; background: #fef2f2; }

/* === Sidebar: Document Cards === */
.doc-cards { display: flex; flex-direction: column; gap: 6px; }
.doc-card {
  padding: 10px 12px; border: 1px solid #e5e7eb; border-radius: 8px;
  font-size: 12px; transition: 0.2s; position: relative;
  background: #fafafa;
}
.doc-card:hover { border-color: #d1d5db; box-shadow: 0 1px 3px rgba(0,0,0,0.06); }
.doc-card.doc-new { border-color: #059669; animation: docFlash 1.5s ease-out; }
.doc-card .doc-header { display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }
.doc-card .doc-icon { font-size: 16px; flex-shrink: 0; }
.doc-card .doc-name { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.doc-card .doc-meta { color: #9ca3af; font-size: 11px; display: flex; gap: 8px; }
.doc-card .doc-del {
  position: absolute; top: 6px; right: 8px;
  color: #d1d5db; font-size: 14px; cursor: pointer;
  padding: 2px 6px; border-radius: 4px; transition: 0.15s;
}
.doc-card .doc-del:hover { color: #ef4444; background: #fef2f2; }
@keyframes docFlash {
  0% { border-color: #059669; background: #ecfdf5; }
  100% { border-color: #e5e7eb; background: #fafafa; }
}

/* === Sidebar: Upload Button === */
.upload-btn {
  width: 100%; padding: 8px;
  border: 1px solid #e5e7eb; border-radius: 8px;
  background: #fff; color: #6b7280; cursor: pointer;
  font-size: 12px; text-align: center; transition: 0.2s;
}
.upload-btn:hover { border-color: #7c3aed; color: #7c3aed; }

/* === Toast === */
.toast {
  position: fixed; top: 20px; right: 20px;
  padding: 10px 18px; border-radius: 8px; font-size: 13px;
  z-index: 999; animation: fadeIn 0.3s;
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}
.toast.success { background: #ecfdf5; color: #065f46; border: 1px solid #a7f3d0; }
.toast.error { background: #fef2f2; color: #991b1b; border: 1px solid #fecaca; }

/* === Progress Bar === */
.progress-bar {
  position: fixed; top: 0; left: 0; height: 2px;
  background: #7c3aed; z-index: 1000; transition: width 0.3s;
}

/* === Status === */
.status { padding: 4px 24px; font-size: 12px; color: #7c3aed; min-height: 20px; }

/* === Scrollbar === */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: #d1d5db; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #9ca3af; }

/* === Empty State === */
.empty-state { text-align: center; padding: 30px; color: #9ca3af; font-size: 13px; }
.empty-state .empty-icon { font-size: 32px; margin-bottom: 8px; }

@keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
```

- [ ] **Step 2: Commit**

```bash
git add static/css/style.css && git commit -m "feat: add modern minimalist CSS stylesheet"
```

---

### Task 8: Create JS module for global state and initialization

**Files:**
- Create: `static/js/app.js`

- [ ] **Step 1: Write app.js**

```javascript
/* global state */
const state = {
  currentConversationId: null,
  currentMode: 'stream',
  conversations: [],
};

/* DOM helpers */
function $(sel) { return document.querySelector(sel); }
function $$(sel) { return document.querySelectorAll(sel); }
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

/* Toast */
function toast(msg, type) {
  type = type || 'success';
  const t = document.createElement('div');
  t.className = 'toast ' + type;
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(function() { t.remove(); }, 2500);
}

/* Relative time */
function formatRelativeTime(isoStr) {
  const d = new Date(isoStr);
  const now = new Date();
  const diff = now - d;
  const sec = Math.floor(diff / 1000);
  if (sec < 60) return '刚刚';
  const min = Math.floor(sec / 60);
  if (min < 60) return min + '分钟前';
  const hr = Math.floor(min / 60);
  if (hr < 24) return hr + '小时前';
  const days = Math.floor(hr / 24);
  if (days < 7) return days + '天前';
  return d.toLocaleDateString('zh-CN');
}

/* Auto-resize textarea */
function autoResize(el) {
  el.style.height = 'auto';
  el.style.height = Math.min(el.scrollHeight, 160) + 'px';
}

/* Init on DOM ready */
document.addEventListener('DOMContentLoaded', function() {
  loadConversations();
  loadDocs();

  var ta = $('#questionInput');
  ta.addEventListener('input', function() { autoResize(ta); });
  ta.addEventListener('keydown', function(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  /* Mode toggle buttons */
  $$('.mode-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var mode = btn.dataset.mode;
      state.currentMode = mode;
      $$('.mode-btn').forEach(function(b) { b.classList.remove('active'); });
      btn.classList.add('active');
    });
  });
});
```

- [ ] **Step 2: Commit**

```bash
git add static/js/app.js && git commit -m "feat: add app.js with global state, helpers, and init"
```

---

### Task 9: Create JS module for document management

**Files:**
- Create: `static/js/documents.js`

- [ ] **Step 1: Write documents.js**

```javascript
var fileInput = null;

function triggerUpload() {
  if (!fileInput) { fileInput = document.createElement('input'); fileInput.type = 'file'; fileInput.accept = '.pdf,.docx,.md,.txt'; fileInput.multiple = true; fileInput.onchange = function() { uploadFiles(fileInput); }; }
  fileInput.click();
}

function showProgress() {
  var bar = document.getElementById('progressBar');
  if (!bar) { bar = document.createElement('div'); bar.id = 'progressBar'; bar.className = 'progress-bar'; document.body.appendChild(bar); }
  bar.style.width = '60%';
}

function hideProgress(ok) {
  var bar = document.getElementById('progressBar');
  if (!bar) return;
  bar.style.width = ok ? '100%' : '0';
  setTimeout(function() { if (bar.parentNode) bar.parentNode.removeChild(bar); }, 400);
}

async function uploadFiles(input) {
  var files = input.files;
  if (!files || files.length === 0) return;

  for (var i = 0; i < files.length; i++) {
    var form = new FormData();
    form.append('file', files[i]);
    showProgress();
    try {
      var r = await fetch('/api/v1/documents/upload', { method: 'POST', body: form });
      if (!r.ok) throw new Error((await r.json()).detail);
      var d = await r.json();
      hideProgress(true);
      toast(d.filename + ' 上传成功，' + d.chunk_count + ' 个文本块');
      loadDocs();
    } catch(e) {
      hideProgress(false);
      toast(e.message, 'error');
    }
  }
  input.value = '';
}

async function loadDocs() {
  try {
    var r = await fetch('/api/v1/documents');
    var d = await r.json();
    renderDocCards(d.documents);
  } catch(e) { /* ignore */ }
}

function docIcon(filename) {
  var ext = filename.split('.').pop().toLowerCase();
  var map = { pdf: '📑', docx: '📝', md: '📋', txt: '📃' };
  return map[ext] || '📄';
}

function renderDocCards(docs) {
  var el = document.getElementById('docList');
  if (!docs || docs.length === 0) {
    el.innerHTML = '<div class="empty-state"><div class="empty-icon">📂</div>暂无文档</div>';
    return;
  }
  el.innerHTML = docs.map(function(doc) {
    return '<div class="doc-card" id="doc-' + doc.id + '">' +
      '<span class="doc-del" onclick="event.stopPropagation();deleteDoc(\'' + doc.id + '\')">✕</span>' +
      '<div class="doc-header">' +
        '<span class="doc-icon">' + docIcon(doc.filename) + '</span>' +
        '<span class="doc-name" title="' + escapeHtml(doc.filename) + '">' + escapeHtml(doc.filename) + '</span>' +
      '</div>' +
      '<div class="doc-meta">' +
        '<span>' + doc.chunk_count + ' 块</span>' +
        '<span>' + formatRelativeTime(doc.created_at) + '</span>' +
      '</div>' +
    '</div>';
  }).join('');
}

async function deleteDoc(id) {
  try {
    await fetch('/api/v1/documents/' + id, { method: 'DELETE' });
    toast('文档已删除');
    loadDocs();
  } catch(e) { toast('删除失败', 'error'); }
}
```

- [ ] **Step 2: Commit**

```bash
git add static/js/documents.js && git commit -m "feat: add documents.js with card UI, upload progress, and delete"
```

---

### Task 10: Create JS module for conversation history

**Files:**
- Create: `static/js/conversations.js`

- [ ] **Step 1: Write conversations.js**

```javascript
async function loadConversations() {
  try {
    var r = await fetch('/api/v1/conversations');
    var d = await r.json();
    state.conversations = d.conversations;
    renderConversationList(d.conversations);
  } catch(e) { /* ignore */ }
}

function renderConversationList(convs) {
  var el = document.getElementById('convList');
  if (!convs || convs.length === 0) {
    el.innerHTML = '<div class="empty-state" style="padding:12px;font-size:12px">暂无对话</div>';
    return;
  }
  el.innerHTML = convs.map(function(c) {
    var activeClass = c.id === state.currentConversationId ? ' active' : '';
    return '<div class="conv-item' + activeClass + '" onclick="selectConversation(\'' + c.id + '\')">' +
      '<div class="conv-info">' +
        '<div class="conv-title">' + escapeHtml(c.title) + '</div>' +
        '<div class="conv-time">' + formatRelativeTime(c.updated_at) + '</div>' +
      '</div>' +
      '<span class="conv-del" onclick="event.stopPropagation();deleteConversation(\'' + c.id + '\')">✕</span>' +
    '</div>';
  }).join('');
}

async function createConversation() {
  try {
    var r = await fetch('/api/v1/conversations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: '新对话', mode: state.currentMode }),
    });
    var d = await r.json();
    state.currentConversationId = d.id;
    loadConversations();
    clearMessages();
    updateHeader(d.title);
  } catch(e) { toast('创建对话失败', 'error'); }
}

async function selectConversation(id) {
  try {
    state.currentConversationId = id;
    var r = await fetch('/api/v1/conversations/' + id);
    var d = await r.json();
    clearMessages();
    d.messages.forEach(function(m) {
      renderMessage(m.role, m.content, m.sources);
    });
    updateHeader(d.title);
    renderConversationList(state.conversations);
  } catch(e) { toast('加载对话失败', 'error'); }
}

async function deleteConversation(id) {
  try {
    await fetch('/api/v1/conversations/' + id, { method: 'DELETE' });
    toast('对话已删除');
    if (state.currentConversationId === id) {
      state.currentConversationId = null;
      clearMessages();
      updateHeader(null);
    }
    loadConversations();
  } catch(e) { toast('删除失败', 'error'); }
}

async function updateConversationTitle(id, title) {
  try {
    await fetch('/api/v1/conversations/' + id, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: title }),
    });
    loadConversations();
  } catch(e) { /* ignore */ }
}

function updateHeader(title) {
  var el = document.getElementById('headerTitle');
  if (title) {
    el.value = title;
    el.style.display = '';
  } else {
    el.value = '';
    el.placeholder = 'RAG NoteBook';
  }
}

function clearMessages() {
  var el = document.getElementById('messages');
  el.innerHTML = '';
  showWelcome();
}

function showWelcome() {
  var el = document.getElementById('messages');
  var div = document.createElement('div');
  div.className = 'msg assistant';
  div.innerHTML =
    '<div class="avatar">🤖</div>' +
    '<div class="bubble">你好！我是 RAG NoteBook 智能笔记助手。<br>你可以先上传一些文档，然后向我提问。<br>支持 PDF、DOCX、MD、TXT 格式。</div>';
  el.appendChild(div);
}

/* header title inline edit */
document.addEventListener('DOMContentLoaded', function() {
  var titleInput = document.getElementById('headerTitle');
  titleInput.addEventListener('blur', function() {
    if (state.currentConversationId && titleInput.value.trim()) {
      updateConversationTitle(state.currentConversationId, titleInput.value.trim());
    }
  });
  titleInput.addEventListener('keydown', function(e) {
    if (e.key === 'Enter') { titleInput.blur(); }
  });
});
```

- [ ] **Step 2: Commit**

```bash
git add static/js/conversations.js && git commit -m "feat: add conversations.js with history CRUD and sidebar rendering"
```

---

### Task 11: Create JS module for chat messaging and Markdown

**Files:**
- Create: `static/js/chat.js`

- [ ] **Step 1: Write chat.js**

```javascript
async function sendMessage() {
  var input = document.getElementById('questionInput');
  var btn = document.getElementById('sendBtn');
  var status = document.getElementById('status');
  var q = input.value.trim();
  if (!q) return;

  /* auto-create conversation if none selected */
  if (!state.currentConversationId) {
    await createConversationSilent();
  }

  renderMessage('user', q, null);
  input.value = '';
  autoResize(input);
  btn.disabled = true;

  if (state.currentMode === 'stream') {
    await handleStream(q, status);
  } else if (state.currentMode === 'agent') {
    await handleAgent(q, status);
  } else {
    await handleNormal(q, status);
  }

  btn.disabled = false;
  status.textContent = '';
  input.focus();
  loadConversations(); /* refresh sidebar list */
}

async function createConversationSilent() {
  try {
    var r = await fetch('/api/v1/conversations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: '新对话', mode: state.currentMode }),
    });
    var d = await r.json();
    state.currentConversationId = d.id;
    updateHeader(d.title);
    /* remove welcome message */
    var msgs = document.getElementById('messages');
    var welcome = msgs.querySelector('.msg.assistant');
    if (welcome && welcome.textContent.indexOf('RAG NoteBook') > -1) {
      welcome.remove();
    }
  } catch(e) { /* proceed without conversation */ }
}

function renderMessage(role, content, sources) {
  var el = document.getElementById('messages');
  var div = document.createElement('div');
  div.className = 'msg ' + role;

  var avatarEmoji = role === 'user' ? '👤' : '🤖';

  var bubbleContent;
  if (role === 'assistant' && typeof marked !== 'undefined') {
    bubbleContent = marked.parse(content);
    /* add copy buttons to code blocks after render */
    setTimeout(function() {
      div.querySelectorAll('pre').forEach(function(pre) {
        if (pre.querySelector('.copy-btn')) return;
        var btn = document.createElement('button');
        btn.className = 'copy-btn';
        btn.textContent = '复制';
        btn.onclick = function() {
          var code = pre.querySelector('code');
          var text = code ? code.textContent : pre.textContent;
          navigator.clipboard.writeText(text).then(function() {
            btn.textContent = '已复制!';
            setTimeout(function() { btn.textContent = '复制'; }, 1500);
          });
        };
        pre.appendChild(btn);
      });
    }, 0);
  } else {
    bubbleContent = escapeHtml(content).replace(/\n/g, '<br>');
  }

  div.innerHTML =
    '<div class="avatar">' + avatarEmoji + '</div>' +
    '<div class="bubble">' + bubbleContent + '</div>';

  el.appendChild(div);
  el.scrollTop = el.scrollHeight;

  if (sources && sources.length) {
    addSources(div, sources);
  }

  return div;
}

function addSources(div, sources) {
  var bubble = div.querySelector('.bubble');
  var html =
    '<details class="sources">' +
      '<summary>📎 参考来源 (' + sources.length + '条)</summary>' +
      sources.map(function(s) {
        return '<div class="source-item"><b>' + escapeHtml(s.document_name) + '</b> (相关度: ' + (s.score * 100).toFixed(0) + '%)<br>' + escapeHtml(s.content) + '</div>';
      }).join('') +
    '</details>';
  bubble.innerHTML += html;
}

async function handleNormal(q, status) {
  status.innerHTML = '<span style="color:#7c3aed">思考中...</span>';
  try {
    var body = { question: q };
    if (state.currentConversationId) body.conversation_id = state.currentConversationId;
    var r = await fetch('/api/v1/qa/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    var d = await r.json();
    var div = renderMessage('assistant', d.answer, d.sources);
  } catch(e) {
    renderMessage('assistant', '抱歉，请求失败：' + e.message, null);
  }
}

async function handleStream(q, status) {
  status.innerHTML = '<span style="color:#7c3aed">检索中...</span>';
  var div = renderMessage('assistant', '', null);
  var bubble = div.querySelector('.bubble');
  bubble.classList.add('streaming-cursor');
  var sourceItems = [];

  try {
    var body = { question: q };
    if (state.currentConversationId) body.conversation_id = state.currentConversationId;
    var r = await fetch('/api/v1/qa/ask/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    var reader = r.body.getReader();
    var decoder = new TextDecoder();
    var buf = '';
    var rawAnswer = '';

    while (true) {
      var result = await reader.read();
      if (result.done) break;
      buf += decoder.decode(result.value, { stream: true });
      var lines = buf.split('\n');
      buf = lines.pop();
      for (var i = 0; i < lines.length; i++) {
        var line = lines[i];
        if (line.startsWith('event: ')) {
          var evt = line.replace('event: ', '');
          var dataLine = lines[i + 1];
          if (dataLine && dataLine.startsWith('data: ')) {
            try {
              var data = JSON.parse(dataLine.slice(6));
              if (evt === 'token') {
                rawAnswer += data.text;
                if (typeof marked !== 'undefined') {
                  bubble.innerHTML = marked.parse(rawAnswer);
                } else {
                  bubble.textContent += data.text;
                }
              }
              if (evt === 'done') { sourceItems = data.sources || []; status.textContent = ''; }
              if (data.msg) status.textContent = data.msg;
            } catch(e) {}
            i++; /* skip the data line we just consumed */
          }
        }
      }
    }
    bubble.classList.remove('streaming-cursor');
    if (sourceItems.length) {
      if (typeof marked !== 'undefined') {
        bubble.innerHTML = marked.parse(rawAnswer);
      }
      addSources(div, sourceItems);
    }
  } catch(e) {
    bubble.classList.remove('streaming-cursor');
    bubble.textContent = '抱歉，请求失败：' + e.message;
  }
}

async function handleAgent(q, status) {
  status.innerHTML = '<span style="color:#7c3aed">Agent 分析中...</span>';
  try {
    var body = { question: q };
    if (state.currentConversationId) body.conversation_id = state.currentConversationId;
    var r = await fetch('/api/v1/qa/agent', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    var d = await r.json();
    renderMessage('assistant', d.answer, null);
  } catch(e) {
    renderMessage('assistant', '抱歉，Agent 请求失败：' + e.message, null);
  }
}
```

- [ ] **Step 2: Commit**

```bash
git add static/js/chat.js && git commit -m "feat: add chat.js with streaming, Markdown, and auto-conversation creation"
```

---

### Task 12: Rewrite index.html with new structure

**Files:**
- Replace: `static/index.html`

- [ ] **Step 1: Write the new index.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>RAG NoteBook 智能笔记助手</title>
<link rel="stylesheet" href="/static/css/style.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.9.0/build/styles/github.min.css">
</head>
<body>

<div class="sidebar">
  <div class="sidebar-section">
    <button class="new-conv-btn" onclick="createConversation()">+ 新对话</button>
  </div>

  <div class="sidebar-section">
    <span class="sidebar-label">对话历史</span>
    <div class="conv-list" id="convList">
      <div class="empty-state">暂无对话</div>
    </div>
  </div>

  <div class="sidebar-section">
    <span class="sidebar-label">知识库文档</span>
    <div class="doc-cards" id="docList">
      <div class="empty-state"><div class="empty-icon">📂</div>暂无文档</div>
    </div>
    <button class="upload-btn" onclick="triggerUpload()">📁 上传文档</button>
  </div>
</div>

<div class="main">
  <div class="header">
    <span class="header-dot"></span>
    <input class="header-title" id="headerTitle" placeholder="RAG NoteBook" readonly>
    <div class="header-actions">
      <button class="new-conv-btn" style="padding:6px 12px;font-size:12px;width:auto" onclick="createConversation()">+ 新对话</button>
    </div>
  </div>

  <div class="messages" id="messages">
    <div class="msg assistant">
      <div class="avatar">🤖</div>
      <div class="bubble">
        你好！我是 RAG NoteBook 智能笔记助手。<br>
        你可以先上传一些文档，然后向我提问。<br>
        支持 PDF、DOCX、MD、TXT 格式。
      </div>
    </div>
  </div>

  <div class="status" id="status"></div>

  <div class="input-area">
    <textarea id="questionInput" placeholder="输入你的问题... (Enter 发送, Shift+Enter 换行)" rows="1"></textarea>
    <div class="mode-group">
      <button class="mode-btn" data-mode="ask">基础</button>
      <button class="mode-btn active" data-mode="stream">流式</button>
      <button class="mode-btn" data-mode="agent">Agent</button>
    </div>
    <button class="send-btn" id="sendBtn" onclick="sendMessage()">发送</button>
  </div>
</div>

<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
<script src="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11.9.0/build/highlight.min.js"></script>
<script>marked.setOptions({ breaks: true, gfm: true });</script>
<script src="/static/js/app.js"></script>
<script src="/static/js/documents.js"></script>
<script src="/static/js/conversations.js"></script>
<script src="/static/js/chat.js"></script>
<script>
hljs.configure({ languages: [] });
document.addEventListener('DOMContentLoaded', function() {
  var observer = new MutationObserver(function(mutations) {
    mutations.forEach(function(m) {
      m.addedNodes.forEach(function(node) {
        if (node.nodeType === 1) {
          node.querySelectorAll('pre code').forEach(function(block) { hljs.highlightElement(block); });
        }
      });
    });
  });
  observer.observe(document.getElementById('messages'), { childList: true, subtree: true });
});
</script>
</body>
</html>
```

- [ ] **Step 2: Commit**

```bash
git add static/index.html && git commit -m "feat: rewrite index.html with new layout and JS modules"
```

---

### Task 13: Integration test — run the app and verify

- [ ] **Step 1: Start the server**

```bash
cd D:\claude\rag-notebook && uvicorn app.main:app --host 127.0.0.1 --port 8000 &
```

- [ ] **Step 2: Verify API endpoints**

```bash
curl -s http://localhost:8000/api/v1/conversations -X POST -H "Content-Type: application/json" -d "{\"title\":\"测试对话\",\"mode\":\"stream\"}"
```

Expected: JSON with `id`, `title: "测试对话"`, `mode: "stream"`

```bash
curl -s http://localhost:8000/api/v1/conversations
```

Expected: JSON with `conversations` array and `total` count.

- [ ] **Step 3: Verify frontend loads**

```bash
curl -s http://localhost:8000/ | head -5
```

Expected: Returns HTML with the new structure.

- [ ] **Step 4: Verify CSS and JS files are served**

```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/static/css/style.css
```

Expected: `200`

```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/static/js/app.js
```

Expected: `200`

- [ ] **Step 5: Kill the server and commit any fixes**

```bash
kill %1 2>/dev/null
```
