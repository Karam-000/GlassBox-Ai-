# app/services/rag_service.py
"""
Central RAG pipeline — shared by Admin UI and Public API.
Flow: Query → Cache Check → Retrieval → Tool Selection → Context → LLM → Response
"""
import time
import uuid
import json
import re
import asyncio
import logging
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.core.database import engine
from app.models.settings import SystemSetting
from app.models.rag_components import ChatHistory, ExternalTool, UsageLog
from app.core.models import model
from app.services import cache_service as cache
from app.services import llm_service
from app.services.prompt_service import build_messages_prompt
from app.schemas.rag import ChatRequest, ChatResponse, RetrievedChunk
from app.services.external_tool_connector import execute_tool_robust

from urllib.parse import urlparse, urlencode
from difflib import SequenceMatcher

logger = logging.getLogger("rag_service")


# ── Helpers ─────────────────────────────────────

def _extract_json_from_text(raw: str) -> dict | None:
    """Extract a JSON object from LLM text output (handles ```json blocks)."""
    try:
        match = re.search(r"```json\s*(\{.*?\})\s*```", raw, re.DOTALL)
        if match:
            return json.loads(match.group(1))
        match = re.search(r"(\{.*\})", raw, re.DOTALL)
        if match:
            return json.loads(match.group(1))
    except (json.JSONDecodeError, TypeError) as e:
        logger.debug(f"JSON extraction failed: {e}")
    return None


def _estimate_tokens(text: str) -> int:
    """Rough token estimation: ~4 chars per token for English text."""
    return max(1, len(text) // 4)


# ── Tool Selection ──────────────────────────────

async def _smart_tool_selection(query: str, tools: list[ExternalTool], db: Session) -> list[dict]:
    """Use the LLM to decide which tool (if any) to call for the query."""
    if not tools:
        return []

    tools_def = [
        {
            "tool_name": t.name,
            "ai_instructions": t.description,
            "expected_parameters": t.parameters,
        }
        for t in tools
        if t.is_active
    ]

    system_prompt = (
        f"You are an API Routing Agent.\n"
        f"AVAILABLE TOOLS: {json.dumps(tools_def)}\n"
        f"INSTRUCTIONS: Extract dynamic values from the user's query and replace "
        f"placeholder values in 'expected_parameters'.\n"
        f'Return ONLY valid JSON: {{ "tool_name": "...", "parameters": {{ "param1": "extracted" }} }}\n'
        f"If no tool is needed, return {{}}"
    )

    try:
        ai_decision_text = await llm_service.get_llm_response(
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": query}],
            db,
            temperature=0.0,
        )
        decision = _extract_json_from_text(ai_decision_text)
        if decision and decision.get("tool_name"):
            selected_tool = next(
                (t for t in tools if t.name.lower() == decision["tool_name"].lower()),
                None,
            )
            if selected_tool:
                return [{"tool": selected_tool, "params": decision.get("parameters", {})}]
    except Exception as e:
        logger.warning(f"Smart tool selection failed: {e}")

    return []


def _select_tools_fuzzy(message: str, tools: list[ExternalTool]) -> list[ExternalTool]:
    """Fallback: select tools by explicit tool:name syntax in the query."""
    msg_lower = message.lower()
    chosen = []
    for t in tools:
        if not t.is_active:
            continue
        tool_name = (t.name or "").lower()
        if f"tool:{tool_name}" in msg_lower:
            chosen.append(t)
    return list({t.id: t for t in chosen}.values())


# ── Main Pipeline ───────────────────────────────

async def execute_rag_pipeline(
    payload: ChatRequest,
    db: Session,
    request_type: str,
    user_id=None,
) -> ChatResponse:
    """The central RAG logic. Used by both Admin UI and Public API."""
    t_total_start = time.time()

    # 1. Encode query
    query_vec = []
    try:
        query_vec = model.encode(payload.message).tolist()
    except Exception as e:
        logger.error(f"Query encoding failed: {e}")

    # 2. Semantic Cache check
    if query_vec:
        cache_setting = db.query(SystemSetting).filter(
            SystemSetting.key == "semantic_cache_min_similarity"
        ).first()
        min_cache_sim = float(cache_setting.value) if cache_setting else 0.85

        try:
            cached_items = cache.semantic_lookup_cosine(query_vec, top_k=1)
            if cached_items and cached_items[0][1] >= min_cache_sim:
                key, sim, cached_data = cached_items[0]
                try:
                    cache.mark_hit(key)
                except Exception:
                    pass
                return ChatResponse(
                    query=payload.message,
                    retrieved_chunks=[RetrievedChunk(**c) for c in cached_data.get("retrieved_chunks", [])],
                    tool_calls=cached_data.get("tool_calls", []),
                    constructed_prompt=cached_data.get("constructed_prompt", []),
                    ai_response=cached_data.get("ai_response", ""),
                    token_count=cached_data.get("token_count", 0),
                    cost_usd=cached_data.get("cost_usd", 0.0),
                    from_cache=True,
                    cache_similarity=sim,
                    retrieval_ms=0, tools_ms=0, context_ms=0, llm_ms=0,
                    total_ms=int((time.time() - t_total_start) * 1000),
                )
        except Exception as e:
            logger.debug(f"Cache lookup unavailable: {e}")

    # 3. Retrieval (Hybrid: vector + keyword)
    t_retrieval_start = time.time()

    score_setting = db.query(SystemSetting).filter(SystemSetting.key == "min_similarity_score").first()
    min_score = float(score_setting.value) if score_setting else 0.30
    top_k_setting = db.query(SystemSetting).filter(SystemSetting.key == "max_retrieved_chunks").first()
    top_k = int(top_k_setting.value) if top_k_setting else 5

    valid_chunks = []
    seen_chunk_signatures = set()
    chunks_for_prompt = []

    # 3a. Vector search
    if query_vec and engine.dialect.name == "postgresql":
        try:
            sql = text(
                """SELECT c.content, dv.filename, 1 - (c.embedding <=> :vector) as similarity
                   FROM document_chunks c
                   JOIN document_versions dv ON c.document_version_id = dv.id
                   ORDER BY c.embedding <=> :vector
                   LIMIT :top_k"""
            )
            for row in db.execute(sql, {"vector": str(query_vec), "top_k": top_k}).fetchall():
                chunk_sig = row[0][:50]
                if float(row[2]) >= min_score and chunk_sig not in seen_chunk_signatures:
                    valid_chunks.append(RetrievedChunk(content=row[0], filename=row[1], score=float(row[2])))
                    chunks_for_prompt.append({"content": row[0], "filename": row[1]})
                    seen_chunk_signatures.add(chunk_sig)
        except Exception as e:
            logger.warning(f"Vector retrieval failed: {e}")
            db.rollback()

    # 3b. Keyword fallback
    keyword_score = 0.60
    if keyword_score >= min_score:
        try:
            stop_words = {
                "what", "is", "the", "of", "to", "in", "and", "how", "many",
                "does", "which", "are", "for", "on", "with", "can", "about",
                "maximum", "minimum",
            }
            clean_query = re.sub(r"[^\w\s.\-]", "", payload.message.lower())
            keywords = sorted(
                [w for w in clean_query.split() if w not in stop_words and len(w) > 1],
                key=lambda x: 100 if any(c.isdigit() for c in x) else len(x),
                reverse=True,
            )[:4]

            if keywords:
                conditions = " OR ".join([f"c.content ILIKE :w_{i}" for i in range(len(keywords))])
                params = {f"w_{i}": f"%{w}%" for i, w in enumerate(keywords)}
                params["top_k"] = top_k
                sql = text(
                    f"""SELECT c.content, dv.filename
                        FROM document_chunks c
                        JOIN document_versions dv ON c.document_version_id = dv.id
                        WHERE {conditions}
                        LIMIT :top_k"""
                )
                for row in db.execute(sql, params).fetchall():
                    chunk_sig = row[0][:50]
                    if chunk_sig not in seen_chunk_signatures:
                        valid_chunks.append(RetrievedChunk(content=row[0], filename=row[1], score=keyword_score))
                        chunks_for_prompt.append({"content": row[0], "filename": row[1]})
                        seen_chunk_signatures.add(chunk_sig)
        except Exception as e:
            logger.warning(f"Keyword retrieval failed: {e}")
            db.rollback()

    valid_chunks = sorted(valid_chunks, key=lambda x: x.score, reverse=True)[:top_k]
    chunks_for_prompt = chunks_for_prompt[:top_k]
    retrieval_ms = int((time.time() - t_retrieval_start) * 1000)

    # 4. Tool Execution
    t_tools_start = time.time()
    tools = db.query(ExternalTool).filter(ExternalTool.is_active == True).all()
    tool_decisions = await _smart_tool_selection(payload.message, tools, db)

    if tool_decisions:
        tasks = [execute_tool_robust(item["tool"], item["params"]) for item in tool_decisions]
    else:
        fuzzy_matches = _select_tools_fuzzy(payload.message, tools)
        tasks = [execute_tool_robust(t, {}) for t in fuzzy_matches]

    tool_runs = await asyncio.gather(*tasks) if tasks else []
    tools_ms = int((time.time() - t_tools_start) * 1000)

    # 5. Context Assembly & LLM Call
    t_context_start = time.time()
    history = db.query(ChatHistory).order_by(ChatHistory.timestamp.desc()).limit(5).all()
    history_fmt = [{"role": h.role, "content": h.content} for h in reversed(history)]

    tool_definitions = {"definitions": [{"name": t.name, "description": t.description} for t in tools]}
    messages = build_messages_prompt(db, payload.message, chunks_for_prompt, history_fmt, tool_definitions, tool_runs)
    context_ms = int((time.time() - t_context_start) * 1000)

    t_gen_start = time.time()
    ai_response_text = await llm_service.get_llm_response(messages, db)
    llm_ms = int((time.time() - t_gen_start) * 1000)

    # 6. Auditing & Persistence
    prompt_text = json.dumps(messages)
    tokens = _estimate_tokens(prompt_text) + _estimate_tokens(ai_response_text)
    cost = tokens * 0.0000015

    cid = uuid.uuid4()
    db.add_all([
        ChatHistory(role="user", content=payload.message, conversation_id=cid),
        ChatHistory(role="assistant", content=ai_response_text, conversation_id=cid),
        UsageLog(
            prompt_tokens=tokens, completion_tokens=0,
            total_cost=cost, request_type=request_type, user_id=user_id,
        ),
    ])
    db.commit()

    # 7. Cache the result
    if query_vec:
        try:
            cache.set_semantic(
                key=str(uuid.uuid4()),
                value={
                    "retrieved_chunks": [c.dict() for c in valid_chunks],
                    "tool_calls": tool_runs,
                    "constructed_prompt": messages,
                    "ai_response": ai_response_text,
                    "token_count": tokens,
                    "cost_usd": cost,
                },
                embedding=query_vec,
                text=payload.message,
            )
        except Exception as e:
            logger.debug(f"Cache write unavailable: {e}")

    return ChatResponse(
        query=payload.message,
        retrieved_chunks=valid_chunks,
        tool_calls=tool_runs,
        constructed_prompt=messages,
        ai_response=ai_response_text,
        token_count=tokens,
        cost_usd=cost,
        from_cache=False,
        retrieval_ms=retrieval_ms,
        tools_ms=tools_ms,
        context_ms=context_ms,
        llm_ms=llm_ms,
        total_ms=int((time.time() - t_total_start) * 1000),
    )