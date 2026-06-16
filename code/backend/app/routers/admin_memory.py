# app/routers/admin_memory.py
"""
Admin Model Memory API (v2).

Inspect and manage the assistant's long-term memory — the small, capped store
of durable notes it keeps across conversations. Admins can add notes manually,
edit/pin/delete them, clear everything, and see the active size limits.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from uuid import UUID
from typing import List, Optional, Dict, Any
from datetime import datetime

from app.core.database import get_db
from app.routers.auth import get_current_admin
from app.models.user import User
from app.models.memory import ModelMemory
from app.services import memory_service
from app.services import audit_service

router = APIRouter(prefix="/admin/memory", tags=["Admin Memory"])


class MemoryCreate(BaseModel):
    content: str
    is_pinned: bool = False


class MemoryUpdate(BaseModel):
    content: Optional[str] = None
    is_pinned: Optional[bool] = None


class MemoryResponse(BaseModel):
    id: UUID
    content: str
    origin: str
    is_pinned: bool
    source_conversation_id: Optional[UUID] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


@router.get("/")
def list_memory(db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)) -> Dict[str, Any]:
    """List all memory entries plus the active configuration/limits."""
    cfg = memory_service.get_config(db)
    entries = memory_service.list_memories(db)
    return {
        "config": cfg,
        "count": len(entries),
        "entries": [MemoryResponse.model_validate(e).model_dump() for e in entries],
    }


@router.post("/", response_model=MemoryResponse)
def add_memory(payload: MemoryCreate, db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)):
    """Manually add a memory entry (subject to the per-entry char limit)."""
    cfg = memory_service.get_config(db)
    content = (payload.content or "").strip()[: cfg["max_chars"]].strip()
    if len(content) < 3:
        raise HTTPException(status_code=400, detail="Memory content too short")

    entry = ModelMemory(content=content, origin="manual", is_pinned=payload.is_pinned)
    db.add(entry)
    db.flush()
    # Respect the entry cap (manual additions count too).
    memory_service._enforce_limit(db, cfg["max_entries"])
    db.commit()
    db.refresh(entry)
    audit_service.log_action(db, "CREATE_MEMORY", current_admin, "ModelMemory", entry.id, {"content": content})
    return entry


@router.put("/{memory_id}", response_model=MemoryResponse)
def update_memory(memory_id: UUID, payload: MemoryUpdate, db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)):
    """Edit a memory's content or pin state."""
    entry = db.query(ModelMemory).filter(ModelMemory.id == memory_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Memory not found")

    if payload.content is not None:
        cfg = memory_service.get_config(db)
        content = payload.content.strip()[: cfg["max_chars"]].strip()
        if len(content) < 3:
            raise HTTPException(status_code=400, detail="Memory content too short")
        entry.content = content
    if payload.is_pinned is not None:
        entry.is_pinned = payload.is_pinned

    db.commit()
    db.refresh(entry)
    audit_service.log_action(db, "UPDATE_MEMORY", current_admin, "ModelMemory", entry.id, {"is_pinned": entry.is_pinned})
    return entry


@router.delete("/{memory_id}")
def delete_memory(memory_id: UUID, db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)):
    """Delete a single memory entry."""
    entry = db.query(ModelMemory).filter(ModelMemory.id == memory_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Memory not found")
    db.delete(entry)
    db.commit()
    audit_service.log_action(db, "DELETE_MEMORY", current_admin, "ModelMemory", memory_id, {})
    return {"status": "deleted"}


@router.delete("/")
def clear_memory(db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)):
    """Delete all memory entries (including pinned)."""
    deleted = db.query(ModelMemory).delete()
    db.commit()
    audit_service.log_action(db, "CLEAR_MEMORY", current_admin, "ModelMemory", None, {"deleted": deleted})
    return {"status": "cleared", "deleted": deleted}
