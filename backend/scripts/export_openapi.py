"""Export FastAPI OpenAPI schema to contracts/openapi.json."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402


def export_openapi(output_path: Path | None = None) -> Path:
    """Generate OpenAPI JSON from FastAPI app and write it to contracts/openapi.json."""
    target = output_path or (REPO_ROOT / "contracts" / "openapi.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    schema = app.openapi()
    target.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return target


if __name__ == "__main__":
    written = export_openapi()
    print(f"OpenAPI schema exported to {written}")
