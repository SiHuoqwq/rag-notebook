import asyncio
import concurrent.futures
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from langchain.tools import tool

from app.db.database import SessionLocal, NoteModel
from app.db.vector_store import VectorStore
from app.services.embedder import DeepSeekEmbedder
from app.services.retriever import retriever
from app.services.chunker import chunk_text
from app.services.tagging import TaggingService

vector_store = VectorStore()
embedder = DeepSeekEmbedder()
tagging = TaggingService()


def _run_async(coro):
    """安全地在同步代码中运行异步协程，兼容嵌套事件循环。"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return _run_async(coro)
    else:
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result()


def _get_db() -> Session:
    return SessionLocal()


@tool
def search_notes(query: str) -> str:
    """语义搜索笔记内容。输入自然语言查询，返回相关笔记摘要。"""
    sources = _run_async(retriever.retrieve(query, k=5))
    if not sources:
        return "未找到相关笔记。"
    lines = ["找到以下相关笔记:"]
    for i, s in enumerate(sources, 1):
        lines.append(f"{i}. [{s['document_name']}] {s['content'][:200]}... (相关度: {s['score']})")
    return "\n".join(lines)


@tool
def create_note(title: str, content: str) -> str:
    """创建新笔记。输入标题和内容，自动生成标签并保存到知识库。"""
    db = _get_db()
    tags = _run_async(tagging.generate_tags(title, content))
    note_id = str(uuid.uuid4())
    note = NoteModel(
        id=note_id,
        title=title,
        content=content,
        tags=tags,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(note)
    db.commit()
    # 向量双写
    chunks = chunk_text(content)
    if chunks:
        embeddings = _run_async(embedder.embed_documents(chunks))
        metadatas = [{"source": title, "note_id": note_id, "chunk_index": i, "tags": ",".join(tags)} for i in range(len(chunks))]
        chunk_ids = [f"note_{note_id}_{i}" for i in range(len(chunks))]
        vector_store.add_documents(chunks, embeddings, metadatas, chunk_ids)
    db.close()
    return f"笔记「{title}」创建成功，标签: {', '.join(tags)}"


@tool
def update_note(note_id: str, title: str = "", content: str = "") -> str:
    """更新笔记。传入笔记ID，可选的新标题或新内容。"""
    db = _get_db()
    note = db.query(NoteModel).filter(NoteModel.id == note_id).first()
    if not note:
        db.close()
        return f"未找到笔记 {note_id}"
    if title:
        note.title = title
    if content:
        note.content = content
        # 重建向量
        vector_store.delete_by_ids([f"note_{note_id}_{i}" for i in range(1000)])
        chunks = chunk_text(content)
        if chunks:
            embeddings = _run_async(embedder.embed_documents(chunks))
            metadatas = [{"source": note.title, "note_id": note_id, "chunk_index": i, "tags": ",".join(note.tags or [])} for i in range(len(chunks))]
            chunk_ids = [f"note_{note_id}_{i}" for i in range(len(chunks))]
            vector_store.add_documents(chunks, embeddings, metadatas, chunk_ids)
    note.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.close()
    return f"笔记「{note.title}」更新成功"


@tool
def delete_note(note_id: str) -> str:
    """删除笔记。传入笔记ID，同时删除对应的向量数据。"""
    db = _get_db()
    note = db.query(NoteModel).filter(NoteModel.id == note_id).first()
    if not note:
        db.close()
        return f"未找到笔记 {note_id}"
    title = note.title
    db.delete(note)
    db.commit()
    db.close()
    vector_store.delete_by_ids([f"note_{note_id}_{i}" for i in range(1000)])
    return f"笔记「{title}」已删除"


@tool
def list_notes(tag: str = "") -> str:
    """列出所有笔记。可按标签筛选。"""
    db = _get_db()
    query = db.query(NoteModel).order_by(NoteModel.updated_at.desc())
    if tag:
        query = query.filter(NoteModel.tags.contains([tag]))
    notes = query.limit(20).all()
    db.close()
    if not notes:
        return "暂无笔记" if not tag else f"没有标签为「{tag}」的笔记"
    lines = ["笔记列表:"]
    for n in notes:
        tags_str = ", ".join(n.tags or [])
        lines.append(f"- [{n.id[:8]}] {n.title} | 标签: {tags_str} | 更新: {n.updated_at.strftime('%Y-%m-%d')}")
    return "\n".join(lines)


@tool
def auto_tag(note_id: str) -> str:
    """为指定笔记自动生成标签。"""
    db = _get_db()
    note = db.query(NoteModel).filter(NoteModel.id == note_id).first()
    if not note:
        db.close()
        return f"未找到笔记 {note_id}"
    tags = _run_async(tagging.generate_tags(note.title, note.content))
    note.tags = tags
    note.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.close()
    return f"笔记「{note.title}」标签已更新: {', '.join(tags)}"


@tool
def upload_document_tool(filepath: str) -> str:
    """上传文档到知识库。输入文件路径。"""
    from pathlib import Path
    from app.services.parser import parse_text_file
    content = parse_text_file(filepath)
    filename = Path(filepath).name
    chunks = chunk_text(content)
    if not chunks:
        return "文档无法解析"
    embeddings = _run_async(embedder.embed_documents(chunks))
    doc_id = str(uuid.uuid4())
    metadatas = [{"source": filename, "doc_id": doc_id, "chunk_index": i} for i in range(len(chunks))]
    chunk_ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
    vector_store.add_documents(chunks, embeddings, metadatas, chunk_ids)
    return f"文档「{filename}」已入库，{len(chunks)} 个文本块"


@tool
def qa_knowledge(question: str) -> str:
    """基于知识库的智能问答。输入问题，返回基于知识库的答案。"""
    from app.services.llm import LLMService
    llm = LLMService()
    sources = _run_async(retriever.retrieve(question, k=5))
    if not sources:
        return "知识库中暂无相关信息"
    context = "\n\n---\n\n".join(f"[{s['document_name']}]\n{s['content']}" for s in sources)
    prompt = f"基于以下参考文档回答问题：\n\n{context}\n\n问题: {question}\n\n回答:"
    messages = [{"role": "user", "content": prompt}]
    answer = _run_async(llm.chat(messages))
    return answer


@tool
def get_stats() -> str:
    """获取知识库统计信息。"""
    db = _get_db()
    note_count = db.query(NoteModel).count()
    chunk_count = vector_store.count()
    db.close()
    return f"知识库统计:\n- 笔记数量: {note_count}\n- 文本块数量: {chunk_count}"


ALL_TOOLS = [
    search_notes,
    create_note,
    update_note,
    delete_note,
    list_notes,
    auto_tag,
    upload_document_tool,
    qa_knowledge,
    get_stats,
]
