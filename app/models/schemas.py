from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    id: str = Field(description="文档唯一标识")
    filename: str = Field(description="文件名")
    chunk_count: int = Field(description="文本块数量")
    status: str = Field(description="处理状态")


class DocumentItem(BaseModel):
    id: str = Field(description="文档ID")
    filename: str = Field(description="文件名")
    chunk_count: int = Field(description="文本块数量")
    created_at: str = Field(description="上传时间")


class DocumentListResponse(BaseModel):
    documents: list[DocumentItem] = Field(description="文档列表")
    total: int = Field(description="文档总数")


class DeleteResponse(BaseModel):
    id: str = Field(description="被删除的文档ID")
    status: str = Field(description="操作状态")


class SourceItem(BaseModel):
    document_name: str = Field(description="来源文档名")
    content: str = Field(description="相关文本片段")
    score: float = Field(description="相关度分数，越接近1越相关")


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000, description="你想问的问题")


class AskResponse(BaseModel):
    answer: str = Field(description="AI生成的回答")
    sources: list[SourceItem] = Field(description="参考来源列表")


class ErrorResponse(BaseModel):
    detail: str = Field(description="错误详情")
