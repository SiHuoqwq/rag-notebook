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
