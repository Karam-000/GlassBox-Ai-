# app/routers/admin_rag.py
"""
Admin RAG Pipeline endpoint — delegates to the shared rag_service.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.routers.auth import get_current_admin
from app.models.user import User
from app.schemas.rag import ChatRequest, ChatResponse
from app.services.rag_service import execute_rag_pipeline

router = APIRouter(prefix="/admin/rag", tags=["Admin RAG"])


@router.post("/query", response_model=ChatResponse)
async def simulate_rag_query(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Execute the full RAG pipeline and return detailed diagnostics."""
    return await execute_rag_pipeline(
        payload, db, request_type="admin_query", user_id=current_user.id
    )