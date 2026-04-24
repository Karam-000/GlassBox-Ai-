from sqlalchemy import Column, String, Boolean, ForeignKey, Integer, DateTime
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
import uuid  # <--- This was missing
from app.core.database import Base, GUID

class Document(Base):
    __tablename__ = "documents"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    title = Column(String, nullable=False)
    
    # Foreign Key linking to users table
    uploaded_by = Column(GUID(), ForeignKey("users.id"), nullable=False)
    
    current_version = Column(Integer, default=1)
    is_deleted = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationship to User
    owner = relationship("User", back_populates="documents")

    # Relationship to Versions
    versions = relationship("DocumentVersion", back_populates="document", cascade="all, delete-orphan")

class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    document_id = Column(GUID(), ForeignKey("documents.id"))
    version = Column(Integer, default=1)
    filename = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    file_size = Column(Integer, nullable=True)
    mime_type = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="versions")
    
    # Relationships for cascade delete
    jobs = relationship("DocumentProcessingJob", back_populates="document_version", cascade="all, delete-orphan")
    chunks = relationship("DocumentChunk", back_populates="document_version", cascade="all, delete-orphan")