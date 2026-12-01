"""Heuristic PDF quotation extractor using pypdf."""

from __future__ import annotations

from io import BytesIO

from pypdf import PdfReader

from app.extraction.base import ExtractionResult
from app.extraction.text import parse_text_lines


def extract_pdf(data: bytes) -> ExtractionResult:
    """Extract text per PDF page via pypdf and parse quotation lines."""
    if not data:
        return ExtractionResult(erro="Arquivo PDF vazio.")

    try:
        reader = PdfReader(BytesIO(data))
    except Exception as exc:
        return ExtractionResult(erro=f"Não foi possível abrir o arquivo PDF: {exc}")

    linhas = []
    avisos: list[str] = []
    moeda_doc: str | None = None
    incoterm_doc: str | None = None
    has_text = False

    for page_idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception as exc:
            avisos.append(f"Falha ao extrair texto da página {page_idx}: {exc}")
            continue

        if page_text.strip():
            has_text = True
            page_res = parse_text_lines(page_text, ref_prefix=f"pdf:p{page_idx}")
            linhas.extend(page_res.linhas)
            avisos.extend(page_res.avisos)
            moeda_doc = moeda_doc or page_res.moeda_detectada
            incoterm_doc = incoterm_doc or page_res.incoterm_detectado

    if not has_text:
        return ExtractionResult(
            avisos=avisos,
            erro="PDF sem texto extraível (escaneado; OCR não suportado no MVP)",
        )

    return ExtractionResult(
        linhas=linhas,
        moeda_detectada=moeda_doc,
        incoterm_detectado=incoterm_doc,
        avisos=avisos,
    )


def pdf_to_marked_lines(data: bytes) -> list[str]:
    """Serialize PDF pages into `[pdf:pP:lL] ...` markers for optional LLM input."""
    reader = PdfReader(BytesIO(data))
    marked: list[str] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        for line_no, line in enumerate(page_text.splitlines(), start=1):
            clean = line.strip()
            if clean:
                marked.append(f"[pdf:p{page_idx}:l{line_no}] {clean}")
    return marked
