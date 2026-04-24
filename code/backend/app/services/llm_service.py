# app/services/llm_service.py
"""
LLM service — routes requests to configured provider (DeepSeek, HuggingFace, OpenAI, or Simulation).
"""
import asyncio
import logging
from sqlalchemy.orm import Session
from app.models.settings import SystemSetting
import aiohttp

DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
HF_API_URL = "https://router.huggingface.co/v1/chat/completions"
OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"

_concurrency_limit = asyncio.Semaphore(20)
logger = logging.getLogger("llm_service")


async def get_llm_response(
    messages: list,
    db: Session,
    model: str = "deepseek-chat",
    temperature: float = 0.7,
) -> str:
    """Route an LLM request to the configured provider and return the response text."""

    # 1. Load provider from settings
    provider = _get_setting(db, "llm_provider") or "simulation"

    # 2. Load tuning parameters
    db_temp = _get_setting(db, "llm_temperature")
    real_temp = float(db_temp) if db_temp else temperature

    db_tokens = _get_setting(db, "llm_max_tokens")
    max_tokens = int(db_tokens) if db_tokens else 1500

    # 3. Route to provider
    if provider == "deepseek":
        api_key = _get_setting(db, "deepseek_api_key")
        if not api_key:
            return _simulate_response(messages, "DeepSeek API Key missing")
        return await _call_openai_compatible(
            DEEPSEEK_API_URL, api_key, "deepseek-chat", messages, real_temp, max_tokens
        )

    elif provider == "huggingface":
        api_key = _get_setting(db, "huggingface_api_key")
        if not api_key:
            return _simulate_response(messages, "Hugging Face Token missing")
        return await _call_openai_compatible(
            HF_API_URL, api_key, "meta-llama/Llama-3.3-70B-Instruct", messages, real_temp, max_tokens
        )

    elif provider == "openai":
        api_key = _get_setting(db, "openai_api_key")
        if not api_key:
            return _simulate_response(messages, "OpenAI API Key missing")
        return await _call_openai_compatible(
            OPENAI_API_URL, api_key, "gpt-4o-mini", messages, real_temp, max_tokens
        )

    elif provider == "ollama":
        ollama_url = _get_setting(db, "ollama_url") or "http://127.0.0.1:11434/v1/chat/completions"
        ollama_model = _get_setting(db, "ollama_model") or "qwen2.5:1.5b-instruct"
        return await _call_openai_compatible(
            ollama_url, "ollama", ollama_model, messages, real_temp, max_tokens
        )

    else:
        return _simulate_response(messages)


# ── Helpers ─────────────────────────────────────

def _get_setting(db: Session, key: str) -> str | None:
    s = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return s.value if s else None


async def _call_openai_compatible(
    url: str, api_key: str, model_name: str,
    messages: list, temperature: float, max_tokens: int,
) -> str:
    """Unified caller for any OpenAI-compatible chat API (DeepSeek, HuggingFace, OpenAI)."""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }

    async with _concurrency_limit:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=headers, json=payload, timeout=aiohttp.ClientTimeout(total=60)) as response:
                    status = response.status
                    if status == 200:
                        data = await response.json()
                        logger.info(f"LLM call OK ({model_name})", extra={"url": url, "status": status})
                        # Parse OpenAI-compatible response
                        try:
                            return data["choices"][0]["message"]["content"].strip()
                        except (KeyError, IndexError, TypeError):
                            return str(data)
                    else:
                        error_text = await response.text()
                        logger.error(f"LLM call failed ({status})", extra={"url": url})
                        return f"Error ({status}): {error_text[:300]}"
        except asyncio.TimeoutError:
            logger.error(f"LLM call timed out", extra={"url": url})
            return "Error: LLM request timed out (60s)"
        except Exception as e:
            logger.error(f"LLM connection failed: {e}", extra={"url": url})
            return f"Connection Failed: {str(e)}"


def _simulate_response(messages: list, reason: str = "Simulation Mode") -> str:
    """Generate a simulated response when no LLM provider is configured."""
    last_msg = messages[-1]["content"] if messages else ""
    chunks_mentioned = "context" in str(messages).lower()

    return (
        f"**[{reason}]**\n\n"
        f"I received your query: *\"{last_msg[:80]}{'...' if len(last_msg) > 80 else ''}\"*\n\n"
        + ("I found relevant context in your documents and would use it to generate a real answer.\n\n" if chunks_mentioned else "")
        + "To enable real AI responses, go to **Settings** and configure an LLM provider:\n"
        "- **HuggingFace** (free) — set your HF token\n"
        "- **DeepSeek** (paid) — set your DeepSeek API key\n"
        "- **OpenAI** (paid) — set your OpenAI API key\n"
        "- **Ollama** (local) — configure your local Ollama details"
    )
