import os
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.services.parser import parse_bytesio
from app.services.chunker import chunk_text
from app.services.embedder import DeepSeekEmbedder
from app.db.vector_store import VectorStore
from app.models.schemas import DocumentUploadResponse, DocumentItem, DocumentListResponse, DeleteResponse
from app.config import settings

router = APIRouter(prefix="/api/v1/documents", tags=["📄 文档管理"])

embedder = DeepSeekEmbedder()
vector_store = VectorStore()


@router.post("/upload", response_model=DocumentUploadResponse, summary="上传文档")
async def upload_document(file: UploadFile = File(..., description="选择要上传的文件（支持 PDF/DOCX/MD/TXT）")):
    if not file.filename:
        raise HTTPException(400, "未提供文件名")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in (".pdf", ".docx", ".md", ".txt"):
        raise HTTPException(400, f"不支持的文件格式: {suffix}。支持: PDF、DOCX、MD、TXT")

    content = await file.read()
    text = parse_bytesio(file.filename, content)

    chunks = chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    if not chunks:
        raise HTTPException(400, "文档内容为空，无法解析")

    embeddings = await embedder.embed_documents(chunks)
    doc_id = str(uuid.uuid4())
    metadatas = [{"source": file.filename, "doc_id": doc_id, "chunk_index": i} for i in range(len(chunks))]
    chunk_ids = [f"{doc_id}_{i}" for i in range(len(chunks))]
    vector_store.add_documents(chunks, embeddings, metadatas, chunk_ids)

    os.makedirs(settings.upload_dir, exist_ok=True)
    filepath = Path(settings.upload_dir) / f"{doc_id}{suffix}"
    filepath.write_bytes(content)

    # Invalidate BM25 index after upload
    from app.services import retriever as retriever_svc
    retriever_svc.retriever._bm25_indexed = False

    return DocumentUploadResponse(
        id=doc_id,
        filename=file.filename,
        chunk_count=len(chunks),
        status="ok",
    )


@router.get("", response_model=DocumentListResponse, summary="文档列表")
async def list_documents():
    upload_dir = Path(settings.upload_dir)
    docs = []
    if upload_dir.exists():
        for f in sorted(upload_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if f.is_file():
                doc_id = f.stem
                docs.append(DocumentItem(
                    id=doc_id,
                    filename=f.name,
                    chunk_count=vector_store.count_chunks_by_doc_id(doc_id),
                    created_at=str(f.stat().st_mtime),
                ))
    return DocumentListResponse(documents=docs, total=len(docs))


@router.delete("/{doc_id}", response_model=DeleteResponse, summary="删除文档")
async def delete_document(doc_id: str):
    vector_store.delete_by_ids([f"{doc_id}_{i}" for i in range(1000)])
    upload_dir = Path(settings.upload_dir)
    for f in upload_dir.iterdir():
        if f.stem == doc_id:
            f.unlink()
    return DeleteResponse(id=doc_id, status="deleted")
