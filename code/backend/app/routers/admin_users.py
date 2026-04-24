# app/routers/admin_users.py
"""
Admin Users API — manage administrator accounts.

Admin-only endpoints (requires get_current_admin) for listing users,
creating new admin accounts with email validation, and resetting admin
passwords. All mutations are recorded to the audit log.
"""
# fileName: code/backend/app/routers/admin_users.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from uuid import UUID
from typing import List
from app.core.database import get_db
from app.models.user import User
from app.routers.auth import get_current_admin
from app.core.security import get_password_hash
from app.services import audit_service

router = APIRouter(prefix="/admin", tags=["Admin Users"])

class AdminCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str | None = None
    contact_number: str | None = None

class PasswordUpdate(BaseModel):
    admin_email: EmailStr | None = None
    admin_id: UUID | None = None
    new_password: str

class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str | None
    role: str
    is_active: bool

    class Config:
        from_attributes = True

# --- NEW: List Users Endpoint ---
@router.get("/users", response_model=List[UserResponse])
def list_users(
    db: Session = Depends(get_db), 
    current_admin: User = Depends(get_current_admin)
):
    return db.query(User).all()

@router.post("/users")
def create_admin(payload: AdminCreate, db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)):
    email = payload.email.strip().lower()
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password too short")
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already exists")
    u = User(
        email=email,
        hashed_password=get_password_hash(payload.password),
        role="admin",
        full_name=(payload.full_name or "").strip() or None,
        contact_number=(payload.contact_number or "").strip() or None,
        is_active=True
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    audit_service.log_action(db, action="CREATE_ADMIN", user=current_admin, entity_type="User", entity_id=u.id, meta={"email": u.email})
    return {"id": str(u.id), "email": u.email}

@router.post("/change-password")
def admin_change_admin_password(payload: PasswordUpdate, db: Session = Depends(get_db), current_admin: User = Depends(get_current_admin)):
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="Password too short")
    q = None
    if payload.admin_id:
        q = db.query(User).filter(User.id == payload.admin_id, User.role == "admin").first()
    elif payload.admin_email:
        q = db.query(User).filter(User.email == payload.admin_email.strip().lower(), User.role == "admin").first()
    if not q:
        raise HTTPException(status_code=404, detail="Admin not found")
    q.hashed_password = get_password_hash(payload.new_password)
    db.add(q)
    db.commit()
    audit_service.log_action(db, action="ADMIN_SET_ADMIN_PASSWORD", user=current_admin, entity_type="User", entity_id=q.id, meta={"email": q.email})
    return {"status": "ok"}