# app/routers/admin_settings.py
"""
Admin Settings API — manage all system configuration values.

Exposes endpoints for reading and updating system settings stored in the
database (LLM provider, temperature, RAG thresholds, API keys, etc.).
Settings are seeded from DEFAULT_SETTINGS on first read, ensuring zero-config
startup. Also provides an LLM connection test endpoint.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.settings import SystemSetting
from app.schemas.settings import SettingResponse, SettingUpdate
from app.routers.auth import get_current_admin
from app.models.user import User
from app.services.chat_storage import enforce_storage_limit
from app.services import audit_service
from app.services import llm_service
import time

router = APIRouter(
    prefix="/admin/settings",
    tags=["Admin Settings"]
)

# --- CONFIGURATION DEFAULTS ---
# Each key maps to a dict with default value, type, and UI description.
# On first access, any missing setting is auto-created in the database.
DEFAULT_SETTINGS = {
    "chunk_size": {
        "val": "800", 
        "type": "int", 
        "desc": "Character count per text chunk (100-4000)."
    },
    "chunk_overlap": {
        "val": "100", 
        "type": "int", 
        "desc": "Overlap between chunks to preserve context (0-500)."
    },
    "max_retrieved_chunks": {
        "val": "5",
        "type": "int",
        "desc": "Number of results to fetch from the database (1-20)."
    },
    "min_similarity_score": {
        "val": "0.30",
        "type": "float",
        "desc": "Minimum accuracy match (0.0 to 1.0)."
    },
    "semantic_cache_min_similarity": {
        "val": "0.70",
        "type": "float",
        "desc": "Minimum similarity for cache hits (0.0 to 1.0)."
    },
    "max_chat_history_storage_mb": {
        "val": "50",
        "type": "int",
        "desc": "Max storage for chat history (MB)."
    },
    "llm_temperature": {
        "val": "0.7",
        "type": "float",
        "desc": "Creativity of the model (0.0 to 1.0)."
    },
    "llm_max_tokens": {
        "val": "1500",
        "type": "int",
        "desc": "Maximum number of tokens to generate."
    },
    "deepseek_api_key": {
        "val": "",
        "type": "string",
        "desc": "API Key for DeepSeek LLM."
    },
    "huggingface_api_key": {
        "val": "",
        "type": "string",
        "desc": "API Key for Hugging Face Inference API."
    },
    "openai_api_key": {
        "val": "",
        "type": "string",
        "desc": "API Key for OpenAI."
    },
    "ollama_url": {
        "val": "http://127.0.0.1:11434/v1/chat/completions",
        "type": "string",
        "desc": "Ollama OpenAI API URL (e.g. http://127.0.0.1:11434/v1/chat/completions)."
    },
    "ollama_model": {
        "val": "qwen2.5:1.5b-instruct",
        "type": "string",
        "desc": "Ollama local model name."
    },
    "llm_provider": {
        "val": "huggingface",
        "type": "string",
        "desc": "Provider to use: 'deepseek', 'huggingface', 'openai', 'ollama', or 'simulation'."
    },
    "prompt_mode": {
        "val": "friendly",
        "type": "string",
        "desc": "Active prompt personality: 'friendly', 'strict', or 'analysis'."
    },
    "memory_enabled": {
        "val": "true",
        "type": "bool",
        "desc": "Enable long-term model memory (v2). When on, the assistant may save durable notes across conversations."
    },
    "max_memory_entries": {
        "val": "20",
        "type": "int",
        "desc": "Maximum number of long-term memory entries to keep (1-200). Oldest unpinned entries are evicted first."
    },
    "memory_max_chars": {
        "val": "200",
        "type": "int",
        "desc": "Maximum characters per memory entry (20-1000)."
    }
}

@router.get("/", response_model=list[SettingResponse])
def get_settings(
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_admin)
):
    """Return all system settings, auto-creating missing defaults."""
    results = []
    for key, default in DEFAULT_SETTINGS.items():
        setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if not setting:
            setting = SystemSetting(
                key=key, 
                value=default["val"], 
                value_type=default["type"], 
                description=default["desc"]
            )
            db.add(setting)
            db.commit()
            db.refresh(setting)
        
        # Sync descriptions if code updated
        if setting.description != default["desc"]:
             setting.description = default["desc"]
             db.add(setting)
             db.commit()

        results.append(setting)
    return results

@router.put("/{key}", response_model=SettingResponse)
def update_setting(
    key: str, 
    update: SettingUpdate, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Update a single system setting by key with server-side validation."""
    # Validation
    try:
        val_str = update.value
        if key == "chunk_size":
            if int(val_str) < 100 or int(val_str) > 4000: raise ValueError()
        elif key == "chunk_overlap":
            if int(val_str) < 0 or int(val_str) > 500: raise ValueError()
        elif key == "max_retrieved_chunks":
            if int(val_str) < 1 or int(val_str) > 50: raise ValueError()
        elif key == "min_similarity_score" or key == "semantic_cache_min_similarity" or key == "llm_temperature":
            if float(val_str) < 0.0 or float(val_str) > 1.0: raise ValueError()
        elif key == "llm_max_tokens":
            if int(val_str) < 100 or int(val_str) > 32000: raise ValueError()
        elif key == "max_chat_history_storage_mb":
            if int(val_str) < 1: raise ValueError()
        elif key == "max_memory_entries":
            if int(val_str) < 1 or int(val_str) > 200: raise ValueError()
        elif key == "memory_max_chars":
            if int(val_str) < 20 or int(val_str) > 1000: raise ValueError()
        elif key == "memory_enabled":
            if str(val_str).strip().lower() not in ("true", "false", "1", "0", "yes", "no", "on", "off"): raise ValueError()
    except ValueError:
         raise HTTPException(status_code=400, detail=f"Invalid value for {key}")

    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    
    if not setting:
         setting = SystemSetting(key=key, value=update.value, value_type="string", description="Custom Setting")
         db.add(setting)
    else:
        setting.value = update.value
    
    db.commit()
    db.refresh(setting)
    
    if key == "max_chat_history_storage_mb":
        enforce_storage_limit(db)
    
    audit_service.log_action(
        db, 
        action="UPDATE_SETTING", 
        user=current_user, 
        entity_type="SystemSetting", 
        entity_id=None,
        meta={"key": key, "new_value": update.value}
    )

    return setting

@router.post("/test-llm")
async def test_llm_connection(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_admin)
):
    """Send a test prompt to the configured LLM provider and return diagnostics."""
    provider_setting = db.query(SystemSetting).filter(SystemSetting.key == "llm_provider").first()
    provider = provider_setting.value if provider_setting else "simulation"
    messages = [{"role": "user", "content": "Connection test from admin panel"}]
    start = time.time()
    try:
        response_text = await llm_service.get_llm_response(messages, db)
        duration_ms = int((time.time() - start) * 1000)
        preview = response_text[:400] if isinstance(response_text, str) else str(response_text)[:400]
        return {
            "status": "ok",
            "provider": provider,
            "duration_ms": duration_ms,
            "preview": preview
        }
    except Exception as e:
        duration_ms = int((time.time() - start) * 1000)
        return {
            "status": "error",
            "provider": provider,
            "duration_ms": duration_ms,
            "error": str(e)
        }
