# app/main.py
"""
GlassBox AI — FastAPI entrypoint.
Initializes database, storage, default admin, and system settings.
"""
import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import STORAGE_PATH, LOG_LEVEL
from app.core.database import engine, Base, SessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.settings import SystemSetting

# Import all models so Base.metadata is populated before table creation
from app.models import user, document, chunk, job, settings, rag_components
from app.models import api_key, audit, memory

from app.routers import (
    admin_documents, auth, admin_settings, admin_rag,
    public_api, admin_tools, admin_history, admin_db_manager,
    admin_cache, admin_users, admin_memory,
)

# ── Logging ─────────────────────────────────────
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger("glassbox")


# ── Lifespan (replaces deprecated on_event) ─────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Run startup initialization, yield to app, then cleanup."""
    _initialize_system()
    yield
    logger.info("GlassBox AI shutting down")


app = FastAPI(title="Glassbox Admin", lifespan=lifespan)


# ── CORS ────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health Check ────────────────────────────────
@app.get("/health", tags=["System"])
def health_check():
    """Quick liveness probe for orchestration tools."""
    return {"status": "ok", "service": "glassbox-ai"}


# ── Global Error Handler ────────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error on {request.method} {request.url}: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# ── Initialization ──────────────────────────────
def _initialize_system():
    """Initialize storage, database tables, pgvector, default admin, and settings."""
    import time
    from sqlalchemy import text

    logger.info("Ensuring required storage directories exist...")
    os.makedirs(os.path.join(STORAGE_PATH, "documents"), exist_ok=True)

    max_retries = 10
    retry_delay = 2

    for attempt in range(max_retries):
        try:
            db = SessionLocal()
            try:
                db.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                db.commit()
                logger.info("✓ pgvector extension enabled")

                Base.metadata.create_all(bind=engine)

                count = db.query(User).count()
                if count == 0:
                    admin = User(
                        email="admin@glassbox.ai",
                        hashed_password=get_password_hash("admin123"),
                        is_active=True,
                        role="admin",
                        full_name="Default Admin",
                    )
                    db.add(admin)
                    db.commit()
                    logger.info("✓ Default admin created: admin@glassbox.ai / admin123")
                else:
                    logger.info(f"✓ Database initialized with {count} user(s)")

                _seed_default_settings(db)
                break
            except Exception as e:
                db.rollback()
                if attempt < max_retries - 1:
                    logger.warning(f"Database not ready (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                    time.sleep(retry_delay)
                else:
                    logger.error(f"Failed to initialize database after {max_retries} attempts: {e}")
                    raise
            finally:
                db.close()
        except Exception as e:
            if attempt == max_retries - 1:
                logger.critical(f"Database initialization failed: {e}")
            else:
                time.sleep(retry_delay)


def _seed_default_settings(db):
    """Seed default system settings if they don't exist."""
    try:
        default_settings = [
            {"key": "min_similarity_score", "value": "0.30", "value_type": "float", "description": "Minimum vector similarity (0.0 - 1.0)"},
            {"key": "max_retrieved_chunks", "value": "5", "value_type": "int", "description": "Maximum chunks to retrieve"},
            {"key": "prompt_mode", "value": "friendly", "value_type": "string", "description": "AI Persona: friendly, strict, or analysis"},
        ]
        for ds in default_settings:
            existing = db.query(SystemSetting).filter(SystemSetting.key == ds["key"]).first()
            if not existing:
                db.add(SystemSetting(**ds))

        db.query(SystemSetting).filter(
            SystemSetting.key.in_(["chunk_size", "chunk_overlap"])
        ).delete(synchronize_session=False)

        db.commit()
        logger.info("✓ Default settings seeded")
    except Exception as e:
        logger.warning(f"Failed to seed settings: {e}")
        db.rollback()


# ── Register Routers ────────────────────────────
app.include_router(auth.router)
app.include_router(admin_documents.router)
app.include_router(admin_settings.router)
app.include_router(admin_rag.router)
app.include_router(public_api.router)
app.include_router(admin_tools.router)
app.include_router(admin_history.router)
app.include_router(admin_db_manager.router)
app.include_router(admin_cache.router)
app.include_router(admin_users.router)
app.include_router(admin_memory.router)