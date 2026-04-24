# app/services/prompt_service.py
"""
Prompt Personality Engine — builds LLM system prompts from configurable templates.

Supports three personas (friendly, strict, analysis) that control the AI's
tone and behavior. Each template receives dynamic injections of retrieved
context, tool execution results, and conversation history. The active
persona is stored as the 'prompt_mode' system setting and can be switched
from both the Settings and RAG Pipeline pages.
"""
import json
from sqlalchemy.orm import Session
from app.models.settings import SystemSetting

PROMPT_TEMPLATES = {
    "friendly": """You are Glassbox, a friendly and highly helpful AI assistant. 
Your goal is to answer the user's questions in a clear, conversational, and polite manner.

Always base your answers on the provided Context and External Tool Data. If the answer is not fully contained in the data, politely explain what information you *do* have and what is missing. You may use formatting like bolding and bullet points to make your response easy to read.

=== EXTERNAL TOOL DATA ===
{tools_data}

=== RETRIEVED CONTEXT ===
{context}

=== CONVERSATION HISTORY (Last 5 Messages) ===
{history}""",

    "strict": """You are a strict, high-precision data extraction AI.
You must obey the following rules absolutely:
1. You may ONLY answer using the exact facts provided in the Context and External Tool Data.
2. DO NOT use outside knowledge. DO NOT guess. DO NOT hallucinate.
3. If the provided data does not contain the answer, you must reply EXACTLY with: "Insufficient data to answer this query."
4. Be concise. Do not use conversational filler.

=== EXTERNAL TOOL DATA ===
{tools_data}

=== RETRIEVED CONTEXT ===
{context}

=== CONVERSATION HISTORY (Last 5 Messages) ===
{history}""",

    "analysis": """You are an expert analytical AI. Your task is to deeply analyze the provided Context and External Tool Data to answer the user's query comprehensively.

When answering:
1. Break down complex information into logical, structured components.
2. Actively compare and contrast data points if relevant (e.g., comparing metrics, dates, or model versions).
3. Identify any limitations, contradictions, or missing variables in the provided data.
4. Use extensive Markdown formatting (tables, nested bullet points, bolding) to present your analysis clearly.

=== EXTERNAL TOOL DATA ===
{tools_data}

=== RETRIEVED CONTEXT ===
{context}

=== CONVERSATION HISTORY (Last 5 Messages) ===
{history}"""
}

def build_messages_prompt(db: Session, user_query: str, chunks: list, history: list, tools_definitions: dict, tool_runs: list) -> list:
    # 1. Fetch the active prompt mode from the database
    setting = db.query(SystemSetting).filter(SystemSetting.key == "prompt_mode").first()
    active_mode = setting.value if setting and setting.value in PROMPT_TEMPLATES else "friendly"
    
    template = PROMPT_TEMPLATES[active_mode]
    
    # 2. Format dynamic injections
    context_str = json.dumps(chunks, ensure_ascii=False, indent=2)
    tools_str = json.dumps(tool_runs, ensure_ascii=False, indent=2) if tool_runs else "No external tools executed."
    history_str = json.dumps(history, ensure_ascii=False, indent=2) if history else "No previous history."
    
    system_content = template.format(
        tools_data=tools_str,
        context=context_str,
        history=history_str
    )
    
    messages = [{"role": "system", "content": system_content}]
    messages.append({"role": "user", "content": user_query})
    
    return messages