"""Quotation extractors dispatcher (heuristic + optional Gemini fallback)."""

from __future__ import annotations

from app.extraction.base import ExtractedLine, ExtractionResult, Extractor
from app.extraction.llm import GeminiExtractor, build_gemini_from_env
from app.extraction.pdf import extract_pdf
from app.extraction.text import parse_text_lines
from app.extraction.xlsx import extract_xlsx


class HeuristicExtractor:
    """Deterministic extractor dispatching XLSX, PDF, and raw text."""

    def extract(
        self,
        *,
        origem_tipo: str,
        data: bytes | None = None,
        text: str | None = None,
        filename: str | None = None,
    ) -> ExtractionResult:
        """Dispatch extraction based on source format."""
        if origem_tipo == "xlsx":
            if filename and filename.lower().endswith(".xls"):
                return ExtractionResult(
                    erro="Formato .xls legado não suportado; salve como .xlsx"
                )
            return extract_xlsx(data or b"")

        if origem_tipo == "pdf":
            return extract_pdf(data or b"")

        if origem_tipo == "texto":
            if not text or not text.strip():
                return ExtractionResult(erro="Texto bruto vazio.")
            return parse_text_lines(text, ref_prefix="texto")

        return ExtractionResult(erro=f"Tipo de origem desconhecido: {origem_tipo}")


def get_extractor() -> Extractor:
    """Return configured Extractor (Gemini with fallback if enabled, else heuristic)."""
    heuristic = HeuristicExtractor()
    return build_gemini_from_env(heuristic)


__all__ = [
    "ExtractedLine",
    "ExtractionResult",
    "Extractor",
    "GeminiExtractor",
    "HeuristicExtractor",
    "get_extractor",
]
