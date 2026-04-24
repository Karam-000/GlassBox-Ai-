from sqlalchemy import Column, String, Boolean
from sqlalchemy.orm import relationship
import uuid
from app.core.database import Base, GUID

class User(Base):
    __tablename__ = "users"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    role = Column(String, default="admin")
    full_name = Column(String, nullable=True)
    contact_number = Column(String, nullable=True)

    # Relationship to documents
    documents = relationship("Document", back_populates="owner")
