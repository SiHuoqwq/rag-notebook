from fastapi import FastAPI
from app.api import documents, qa

app = FastAPI(title="RAG NoteBook", version="1.0.0")
app.include_router(documents.router)
app.include_router(qa.router)
