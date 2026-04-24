# app/services/audit_service.py
"""
Audit logging — records administrative actions to the audit_logs table.

Every significant mutation (setting changes, document deletes, API key
generation, etc.) is logged with the acting user, entity reference, and
freeform metadata. Audit failures are swallowed to avoid breaking the
primary transaction.
"""
from sqlalchemy.orm import Session
from app.models.audit import AuditLog
from app.models.user import User
from typing import Optional, Dict, Any
from uuid import UUID

def log_action(
    db: Session,
    action: str,
    user: Optional[User] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[UUID] = None,
    meta: Optional[Dict[str, Any]] = None
):
    """
    Logs an administrative or system action to the database.
    """
    try:
        user_id = user.id if user else None
        log_entry = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata_=meta or {}
        )
        db.add(log_entry)
        db.commit()
    except Exception as e:
        print(f"FAILED TO WRITE AUDIT LOG: {e}")
        # We don't want audit logging failure to crash the main transaction usually, 
        # but for high security it should. For now, we log to stderr.
