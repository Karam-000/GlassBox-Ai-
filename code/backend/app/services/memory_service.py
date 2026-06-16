# app/services/memory_service.py
"""
Long-term model memory service (v2).

Manages the small, capped store of durable notes the assistant keeps across
conversations. Responsibilities:
- read the active config (enabled flag, max entries, per-entry char limit)
- expose current memories for prompt injection
- save new memories the model emitted, with truncation, de-duplication, and
  FIFO eviction of the oldest *unpinned* entries once the cap is exceeded
"""
import logging
from difflib import SequenceMatcher
from sqlalchemy.orm import Session

from app.models.settings import SystemSetting
from app.models.memory import ModelMemory

logger = logging.getLogger("memory_service")

# Defaults mirror admin_settings.DEFAULT_SETTINGS so behavior is sane even if
# the settings rows have not been seeded yet.
DEFAULT_ENABLED = True
DEFAULT_MAX_ENTRIES = 20
DEFAULT_MAX_CHARS = 200


def _get_setting(db: Session, key: str, default: str) -> str:
    s = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    return s.value if s and s.value is not None else default


def get_config(db: Session) -> dict:
    enabled = _get_setting(db, "memory_enabled", "true" if DEFAULT_ENABLED else "false")
    try:
        max_entries = int(_get_setting(db, "max_memory_entries", str(DEFAULT_MAX_ENTRIES)))
    except (TypeError, ValueError):
        max_entries = DEFAULT_MAX_ENTRIES
    try:
        max_chars = int(_get_setting(db, "memory_max_chars", str(DEFAULT_MAX_CHARS)))
    except (TypeError, ValueError):
        max_chars = DEFAULT_MAX_CHARS
    return {
        "enabled": str(enabled).strip().lower() in ("true", "1", "yes", "on"),
        "max_entries": max(1, max_entries),
        "max_chars": max(20, max_chars),
    }


def is_enabled(db: Session) -> bool:
    return get_config(db)["enabled"]


def list_memories(db: Session) -> list[ModelMemory]:
    """Pinned first, then most recent — the order used for prompt injection."""
    return (
        db.query(ModelMemory)
        .order_by(ModelMemory.is_pinned.desc(), ModelMemory.created_at.desc())
        .all()
    )


def format_for_prompt(db: Session) -> str:
    """Render current memories as a compact bulleted block for the system prompt."""
    if not is_enabled(db):
        return ""
    memories = list_memories(db)
    if not memories:
        return ""
    lines = [f"- {m.content}" for m in memories]
    return "\n".join(lines)


def _is_duplicate(content: str, existing: list[ModelMemory], threshold: float = 0.9) -> bool:
    norm = content.strip().lower()
    for m in existing:
        if SequenceMatcher(None, norm, (m.content or "").strip().lower()).ratio() >= threshold:
            return True
    return False


def _enforce_limit(db: Session, max_entries: int):
    """Evict the oldest *unpinned* memories until within the cap."""
    total = db.query(ModelMemory).count()
    overflow = total - max_entries
    if overflow <= 0:
        return
    victims = (
        db.query(ModelMemory)
        .filter(ModelMemory.is_pinned == False)  # noqa: E712
        .order_by(ModelMemory.created_at.asc())
        .limit(overflow)
        .all()
    )
    for v in victims:
        db.delete(v)


def save_memories(db: Session, contents: list[str], conversation_id=None) -> int:
    """
    Persist new auto-memories emitted by the model. Returns how many were saved.
    Best-effort: never raises into the caller (the chat must still succeed).
    """
    cfg = get_config(db)
    if not cfg["enabled"] or not contents:
        return 0

    try:
        existing = db.query(ModelMemory).all()
        saved = 0
        for raw in contents:
            content = (raw or "").strip()[: cfg["max_chars"]].strip()
            if len(content) < 3:
                continue
            if _is_duplicate(content, existing):
                continue
            entry = ModelMemory(
                content=content,
                source_conversation_id=conversation_id,
                origin="auto",
            )
            db.add(entry)
            existing.append(entry)
            saved += 1

        if saved:
            db.flush()
            _enforce_limit(db, cfg["max_entries"])
            db.commit()
            logger.info(f"Saved {saved} new memory entr(y/ies)")
        return saved
    except Exception as e:
        db.rollback()
        logger.warning(f"Failed to save memories: {e}")
        return 0
