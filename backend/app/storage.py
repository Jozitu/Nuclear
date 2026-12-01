"""Local disk storage helpers for uploaded quotation files."""

from __future__ import annotations

from pathlib import Path

from app.config import get_storage_dir


def salvar_upload(proposta_id: str, ext: str, data: bytes) -> Path:
    """Persist raw upload bytes to storage directory and return the saved Path."""
    clean_ext = ext if ext.startswith(".") or not ext else f".{ext}"
    storage_dir = get_storage_dir()
    storage_dir.mkdir(parents=True, exist_ok=True)
    target = storage_dir / f"{proposta_id}{clean_ext.lower()}"
    target.write_bytes(data)
    return target


def ler_upload(path: str | Path) -> bytes:
    """Read raw upload bytes from disk."""
    return Path(path).read_bytes()


def remover_upload(path: str | Path | None) -> None:
    """Delete a stored upload file if it exists."""
    if not path:
        return
    target = Path(path)
    if target.exists():
        target.unlink()
