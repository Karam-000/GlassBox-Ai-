from sqlalchemy import Column, String, Integer, ForeignKey, DateTime
from sqlalchemy.sql import func
from app.core.database import Base, GUID
import uuid

from sqlalchemy.orm import relationship

class DocumentProcessingJob(Base):
    __tablename__ = "document_processing_jobs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    document_version_id = Column(GUID(), ForeignKey("document_versions.id", ondelete="CASCADE"))
    
    # Relationship back to version
    document_version = relationship("DocumentVersion", back_populates="jobs")
    
    status = Column(String, default="pending") # pending, processing, completed, failed
    chunks_processed = Column(Integer, default=0)
    total_chunks = Column(Integer, default=0)
    error_message = Column(String, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)