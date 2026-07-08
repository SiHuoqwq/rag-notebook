from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.api import documents, qa, conversations

app = FastAPI(
    title="RAG NoteBook 智能笔记助手",
    version="1.0.0",
    description="AI 驱动的个人知识管理工具。支持文档上传、智能问答、Agent 对话。",
)

app.include_router(documents.router)
app.include_router(qa.router)
app.include_router(conversations.router)

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def chat_page():
    return FileResponse("static/index.html")
