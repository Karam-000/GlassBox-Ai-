from pydantic import BaseModel
from uuid import UUID
from typing import Optional

class JobStatus(BaseModel):
    document_id: UUID
    status: str # 'no_embeddings', 'pending', 'processing', 'completed', 'failed'
    progress: float # 0.0 to 100.0
    message: Optional[str] = None