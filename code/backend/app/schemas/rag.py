from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class ChatRequest(BaseModel):
    message: str
    # Optional thread id. When provided, conversation history is scoped to it
    # so context does not bleed across users/conversations. Echoed back in the
    # response so clients can continue the same thread.
    conversation_id: Optional[str] = None

class RetrievedChunk(BaseModel):
    filename: str
    content: str
    score: float

class ChatResponse(BaseModel):
    query: str
    conversation_id: Optional[str] = None
    retrieved_chunks: List[RetrievedChunk]
    tool_calls: List[Dict[str, Any]] = []
    constructed_prompt: List[Dict[str, Any]]
    ai_response: str
    token_count: int
    cost_usd: float
    from_cache: bool
    cache_similarity: Optional[float] = None
    retrieval_ms: int = 0
    tools_ms: int = 0
    context_ms: int = 0
    llm_ms: int = 0
    total_ms: int = 0
