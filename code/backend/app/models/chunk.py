from sqlalchemy import Column, String, Integer, ForeignKey, DateTime
from sqlalchemy.orm import mapped_column, relationship
from sqlalchemy.sql import func
import uuid
from app.core.database import Base, GUID, Vector

class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    document_version_id = Column(GUID(), ForeignKey("document_versions.id", ondelete="CASCADE"), nullable=False)
    
    # Relationship back to version
    document_version = relationship("DocumentVersion", back_populates="chunks")

    content = Column(String, nullable=False)
    # 384 dimensions matches the 'all-MiniLM-L6-v2' model
    embedding = mapped_column(Vector(384)) 
    chunk_index = Column(Integer)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())