# app/models/memory.py
"""
Long-term model memory (v2).

Small, durable notes the assistant chooses to remember across conversations —
user preferences, stable facts, or standing instructions. Deliberately size-
limited (capped entry count + per-entry character limit) so it stays a concise
"scratchpad" rather than an unbounded log. Pinned entries are never auto-evicted.
"""
from sqlalchemy import Column, String, Boolean, DateTime, Text
from sqlalchemy.sql import func
import uuid
from app.core.database import Base, GUID


class ModelMemory(Base):
    __tablename__ = "model_memory"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    content = Column(Text, nullable=False)
    # Where the memory originated (optional, for traceability in the UI).
    source_conversation_id = Column(GUID(), nullable=True)
    # "auto" = saved by the model, "manual" = added by an admin.
    origin = Column(String, default="auto")
    # Pinned memories are protected from automatic eviction.
    is_pinned = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<ModelMemory {str(self.id)[:8]} pinned={self.is_pinned}>"
