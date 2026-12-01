"""Application configuration for the RFQ Normalizer backend."""

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BACKEND_DIR / "rfq_normalizer.db"
DEFAULT_STORAGE_DIR = BACKEND_DIR / "storage" / "uploads"
MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def get_db_path() -> Path:
    """Return the configured SQLite database file path."""
    raw = os.getenv("RFQ_DB_PATH")
    return Path(raw) if raw else DEFAULT_DB_PATH


def get_storage_dir() -> Path:
    """Return the configured upload storage directory path."""
    raw = os.getenv("RFQ_STORAGE_DIR")
    return Path(raw) if raw else DEFAULT_STORAGE_DIR


ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
