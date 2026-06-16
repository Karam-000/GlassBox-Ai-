# app/core/config.py
"""
Central configuration — loads environment variables and validates critical ones.
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

# ── Storage ─────────────────────────────────────
STORAGE_PATH = os.getenv("STORAGE_PATH", "app/storage")
MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))

# ── Database ────────────────────────────────────
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    print("\n[CRITICAL ERROR] DATABASE_URL is missing from environment variables.")
    print("Cannot start. Please set a valid PostgreSQL DATABASE_URL in .env\n")
    sys.exit(1)

# ── Security ────────────────────────────────────
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    print("\n[CRITICAL ERROR] SECRET_KEY is missing from environment variables.")
    print("Cannot start in insecure mode. Please set SECRET_KEY in .env\n")
    sys.exit(1)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# ── Logging ─────────────────────────────────────
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()