from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    id: str
    filename: str
    chunk_count: int
    status: str


class DocumentItem(BaseModel):
    id: str
    filename: str
    chunk_count: int
    created_at: str


class DocumentListResponse(BaseModel):
    documents: list[DocumentItem]
    total: int


class DeleteResponse(BaseModel):
    id: str
    status: str


class SourceItem(BaseModel):
    document_name: str
    content: str
    score: float


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceItem]


class ErrorResponse(BaseModel):
    detail: str
