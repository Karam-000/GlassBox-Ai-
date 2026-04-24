from pydantic import BaseModel
from uuid import UUID
from datetime import datetime

class DocumentResponse(BaseModel):
    id: UUID
    title: str  # Changed from 'name' to match Model
    created_at: datetime

    class Config:
        from_attributes = True