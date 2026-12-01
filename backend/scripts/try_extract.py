"""Standalone CLI script to inspect heuristic/LLM extraction on a file without DB."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.extraction import get_extractor  # noqa: E402


def _json_default(obj: object) -> object:
    if isinstance(obj, Decimal):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def main() -> int:
    if len(sys.argv) < 2:
        print("Uso: python backend/scripts/try_extract.py <caminho>", file=sys.stderr)
        return 2

    file_path = Path(sys.argv[1])
    if not file_path.exists():
        print(f"Arquivo não encontrado: {file_path}", file=sys.stderr)
        return 1

    suffix = file_path.suffix.lower()
    extractor = get_extractor()

    if suffix in {".xlsx", ".xls"}:
        result = extractor.extract(
            origem_tipo="xlsx",
            data=file_path.read_bytes(),
            filename=file_path.name,
        )
    elif suffix == ".pdf":
        result = extractor.extract(
            origem_tipo="pdf",
            data=file_path.read_bytes(),
            filename=file_path.name,
        )
    else:
        result = extractor.extract(
            origem_tipo="texto",
            text=file_path.read_text(encoding="utf-8", errors="replace"),
            filename=file_path.name,
        )

    print(json.dumps(asdict(result), indent=2, ensure_ascii=False, default=_json_default))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
