# app/models/api_key.py
import uuid
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base, GUID


class ApiKey(Base):
    __tablename__ = "api_keys"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False)
    key_prefix = Column(String, nullable=False)   # First 10 chars for display
    key_hash = Column(String, nullable=False)      # bcrypt hash for verification

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    created_by_id = Column(GUID(), ForeignKey("users.id"), nullable=True)
    created_by = relationship("User", backref="api_keys")

    def __repr__(self):
        return f"<ApiKey {self.name} ({self.key_prefix}...)>"
