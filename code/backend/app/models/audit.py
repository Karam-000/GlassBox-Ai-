from sqlalchemy import Column, String, DateTime, func, JSON
import uuid
from app.core.database import Base, GUID

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(GUID(), nullable=True) # Can be null if system action
    action = Column(String, nullable=False)
    entity_type = Column(String, nullable=True)
    entity_id = Column(GUID(), nullable=True)
    metadata_ = Column("metadata", JSON, default={}) # 'metadata' is reserved in SQLAlchemy sometimes, mapped to column "metadata"
    created_at = Column(DateTime(timezone=True), server_default=func.now())
