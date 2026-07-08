from typing import Optional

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
    conversation_id: Optional[str] = Field(default=None, description="对话ID，传入后问答将保存到该对话")


class AskResponse(BaseModel):
    answer: str = Field(description="AI生成的回答")
    sources: list[SourceItem] = Field(description="参考来源列表")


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


class ErrorResponse(BaseModel):
    detail: str = Field(description="错误详情")
