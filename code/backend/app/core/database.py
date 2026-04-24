# app/core/database.py
"""
Database engine, session, custom types (GUID, Vector), and dependency injection.
"""
from sqlalchemy import create_engine, JSON
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
import uuid

from app.core.config import DATABASE_URL

try:
    from pgvector.sqlalchemy import Vector as PgVectorType
except ImportError:
    PgVectorType = None

# ── Engine with connection pooling ──────────────
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    pool_recycle=1800,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


# ── Custom Types ────────────────────────────────

class GUID(TypeDecorator):
    """Platform-independent UUID type.
    Uses PostgreSQL's native UUID, falls back to CHAR(36).
    """
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        if dialect.name == "postgresql":
            return str(value)
        if not isinstance(value, uuid.UUID):
            return str(uuid.UUID(str(value)))
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        if not isinstance(value, uuid.UUID):
            value = uuid.UUID(value)
        return value


class Vector(TypeDecorator):
    """Platform-independent Vector type.
    Uses pgvector on PostgreSQL, falls back to JSON.
    """
    impl = JSON
    cache_ok = True

    def __init__(self, dim):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql" and PgVectorType:
            return dialect.type_descriptor(PgVectorType(self.dim))
        return dialect.type_descriptor(JSON())


# ── Dependency Injection ────────────────────────

def get_db():
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()