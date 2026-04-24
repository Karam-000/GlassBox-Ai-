# app/models/rag_components.py
from sqlalchemy import Column, String, Integer, Boolean, Text, DateTime, Float, JSON, Index
from sqlalchemy.sql import func
import uuid
from app.core.database import Base, GUID

# ─────────────────────────────────────────────────
# 1. External Tools (Registered REST APIs)
# ─────────────────────────────────────────────────
class ExternalTool(Base):
    __tablename__ = "external_tools"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String, unique=True, nullable=False)
    description = Column(String, nullable=False)
    url = Column(String, nullable=False)
    method = Column(String, default="GET")
    headers = Column(JSON, default={})
    parameters = Column(JSON, default={})
    sample_json_template = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)

    def __repr__(self):
        return f"<ExternalTool {self.name} ({self.method} {self.url})>"

# ─────────────────────────────────────────────────
# 2. Chat History
# ─────────────────────────────────────────────────
class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    conversation_id = Column(GUID(), default=uuid.uuid4, index=True)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self):
        return f"<ChatHistory {self.role} ({str(self.id)[:8]})>"

# ─────────────────────────────────────────────────
# 3. Usage & Billing Logs
# ─────────────────────────────────────────────────
class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    total_cost = Column(Float, default=0.0)
    request_type = Column(String, default="rag_simulation")
    user_id = Column(GUID(), nullable=True)

    def __repr__(self):
        return f"<UsageLog {self.request_type} tokens={self.prompt_tokens}>"

# NOTE: ApiKey model is defined in models/api_key.py (single source of truth)