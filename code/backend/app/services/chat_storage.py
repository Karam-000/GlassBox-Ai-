# app/services/chat_storage.py
"""
Chat storage management — tracks and enforces chat history size limits.

Calculates total storage usage by summing content column lengths and
automatically purges oldest messages when the admin-configured storage
limit (in MB) is exceeded.
"""
from sqlalchemy.orm import Session
from sqlalchemy import func, delete
from app.models.rag_components import ChatHistory
from app.models.settings import SystemSetting

def get_storage_usage_bytes(db: Session) -> int:
    """
    Calculate the total size of chat content in Bytes.
    """
    # Sum the length of the 'content' column
    # If None (empty table), return 0
    total_bytes = db.query(func.sum(func.length(ChatHistory.content))).scalar() or 0
    return int(total_bytes)

def enforce_storage_limit(db: Session):
    """
    Check if storage usage exceeds the limit. If so, delete oldest messages.
    """
    # 1. Get Limit (Stored in MB, convert to Bytes for comparison)
    setting = db.query(SystemSetting).filter(SystemSetting.key == "max_chat_history_storage_mb").first()
    limit_mb = float(setting.value) if setting else 50.0 
    limit_bytes = limit_mb * 1024 * 1024
    
    # 2. Check Usage
    current_bytes = get_storage_usage_bytes(db)
    
    if current_bytes <= limit_bytes:
        return

    # 3. Cleanup Loop (Delete oldest chunks until under limit)
    while current_bytes > limit_bytes:
        # Find 100 oldest messages to delete
        subquery = db.query(ChatHistory.id).order_by(ChatHistory.timestamp.asc()).limit(100).subquery()
        
        statement = delete(ChatHistory).where(ChatHistory.id.in_(subquery))
        db.execute(statement)
        db.commit()
        
        # Re-check usage
        current_bytes = get_storage_usage_bytes(db)