# app/routers/admin_history.py
"""
Admin History API — view, delete, and manage RAG conversation history.

Provides storage statistics (message count, total bytes), paginated history
retrieval grouped by conversation_id, single-conversation deletion, and
full history purge. All data is stored in the chat_history PostgreSQL table.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc
from uuid import UUID
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.models.rag_components import ChatHistory
from app.routers.auth import get_current_admin
from app.models.user import User

router = APIRouter(
    prefix="/admin/history",
    tags=["Admin History"]
)

class ChatHistorySchema(BaseModel):
    id: UUID
    conversation_id: Optional[UUID] = None
    role: str
    content: str
    timestamp: datetime

    class Config:
        from_attributes = True

class HistoryStats(BaseModel):
    total_messages: int
    storage_used_bytes: int
    storage_used_mb: float
    oldest_message: Optional[datetime]

@router.get("/stats", response_model=HistoryStats)
def get_history_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Get statistics about chat history storage using efficient DB aggregates."""
    from sqlalchemy import func

    total = db.query(func.count(ChatHistory.id)).scalar() or 0
    total_bytes = db.query(func.sum(func.length(ChatHistory.content))).scalar() or 0

    oldest_record = db.query(ChatHistory).order_by(ChatHistory.timestamp.asc()).first()
    oldest = oldest_record.timestamp if oldest_record else None

    return {
        "total_messages": total,
        "storage_used_bytes": int(total_bytes),
        "storage_used_mb": round(int(total_bytes) / (1024 * 1024), 4),
        "oldest_message": oldest,
    }

@router.get("/", response_model=List[ChatHistorySchema])
def get_history(
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """
    Fetch recent chat history.
    """
    return db.query(ChatHistory).order_by(desc(ChatHistory.timestamp)).limit(limit).all()

@router.delete("/{conversation_id}")
def delete_conversation(
    conversation_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """
    Delete a conversation (User message + AI response).
    If a message has no conversation_id (legacy), it tries to delete by ID as fallback.
    """
    # Try deleting by conversation_id
    deleted_count = db.query(ChatHistory).filter(ChatHistory.conversation_id == conversation_id).delete()
    
    if deleted_count == 0:
        # Fallback: Maybe the user passed a specific message ID?
        deleted_count = db.query(ChatHistory).filter(ChatHistory.id == conversation_id).delete()
        
    if deleted_count == 0:
         raise HTTPException(status_code=404, detail="Conversation or message not found")
    
    db.commit()
    return {"message": f"Deleted {deleted_count} messages"}

@router.delete("/")
def clear_all_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """
    Delete all chat history.
    """
    db.query(ChatHistory).delete()
    db.commit()
    return {"message": "All history cleared"}

