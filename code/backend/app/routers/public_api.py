# app/routers/public_api.py
"""
Public API — API-key authenticated endpoints for external integrations.
"""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.api_key import ApiKey
from app.core.security import verify_password
from app.schemas.rag import ChatRequest, ChatResponse
from app.services.rag_service import execute_rag_pipeline

router = APIRouter(prefix="/api/v1", tags=["Public Integration"])
logger = logging.getLogger("public_api")


async def verify_api_key(
    x_api_key: str = Header(..., description="Your Glassbox API Key"),
    db: Session = Depends(get_db),
):
    """Validate the API key from the X-Api-Key header."""
    if not x_api_key or not x_api_key.startswith("gb-sk-"):
        raise HTTPException(status_code=403, detail="Invalid API Key format")

    prefix = x_api_key[:10]
    key_record = db.query(ApiKey).filter(
        ApiKey.key_prefix == prefix,
        ApiKey.is_active == True,
    ).first()

    if not key_record or not verify_password(x_api_key, key_record.key_hash):
        raise HTTPException(status_code=403, detail="Invalid or inactive API Key")

    # Track last usage
    key_record.last_used_at = datetime.now(timezone.utc)
    db.commit()

    return key_record


@router.post("/chat", response_model=ChatResponse)
async def public_chat_completion(
    payload: ChatRequest,
    api_key_data: ApiKey = Depends(verify_api_key),
    db: Session = Depends(get_db),
):
    """Public chat endpoint — authenticated via API key."""
    return await execute_rag_pipeline(
        payload, db, request_type="api_query", user_id=api_key_data.created_by_id
    )


@router.get("/health")
def api_health():
    """Public API health check."""
    return {"status": "ok", "api_version": "v1"}