"""Optional Gemini structured extractor with strict JSON Schema and heuristic fallback."""

from __future__ import annotations

import json
import os
from decimal import Decimal

import httpx
from pydantic import BaseModel, Field

from app.extraction.base import ExtractedLine, ExtractionResult, Extractor
from app.extraction.pdf import pdf_to_marked_lines
from app.extraction.xlsx import xlsx_to_marked_lines
from app.services.parsing import parse_decimal

_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "moeda_detectada": {"type": "STRING", "nullable": True},
        "incoterm_detectado": {"type": "STRING", "nullable": True},
        "avisos": {"type": "ARRAY", "items": {"type": "STRING"}},
        "linhas": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "descricao": {"type": "STRING"},
                    "part_number": {"type": "STRING", "nullable": True},
                    "quantidade": {"type": "STRING", "nullable": True},
                    "unidade": {"type": "STRING"},
                    "preco_unitario": {"type": "STRING"},
                    "moeda": {"type": "STRING", "nullable": True},
                    "incoterm": {"type": "STRING", "nullable": True},
                    "ncm": {"type": "STRING", "nullable": True},
                    "valor_total": {"type": "STRING", "nullable": True},
                    "origem_referencia": {"type": "STRING"},
                    "origem_trecho": {"type": "STRING"},
                },
                "required": [
                    "descricao",
                    "unidade",
                    "preco_unitario",
                    "origem_referencia",
                    "origem_trecho",
                ],
            },
        },
    },
    "required": ["linhas", "avisos"],
}


class _LlmLineSchema(BaseModel):
    descricao: str = Field(min_length=1)
    part_number: str | None = None
    quantidade: str | None = None
    unidade: str = "un"
    preco_unitario: str
    moeda: str | None = None
    incoterm: str | None = None
    ncm: str | None = None
    valor_total: str | None = None
    origem_referencia: str = Field(min_length=1)
    origem_trecho: str = ""


class _LlmResponseSchema(BaseModel):
    moeda_detectada: str | None = None
    incoterm_detectado: str | None = None
    avisos: list[str] = Field(default_factory=list)
    linhas: list[_LlmLineSchema] = Field(default_factory=list)


def _build_marked_input(
    *,
    origem_tipo: str,
    data: bytes | None,
    text: str | None,
) -> tuple[list[str], set[str]]:
    if origem_tipo == "xlsx" and data is not None:
        lines = xlsx_to_marked_lines(data)
    elif origem_tipo == "pdf" and data is not None:
        lines = pdf_to_marked_lines(data)
    else:
        raw = text or ""
        lines = [
            f"[texto:l{idx}] {line.strip()}"
            for idx, line in enumerate(raw.splitlines(), start=1)
            if line.strip()
        ]

    markers = {
        line[1 : line.index("]")]
        for line in lines
        if line.startswith("[") and "]" in line
    }
    return lines, markers


class GeminiExtractor:
    """Optional Gemini REST extractor with strict schema validation and fallback."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-2.5-flash",
        fallback: Extractor,
        client: httpx.Client | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._fallback = fallback
        self._client = client

    def extract(
        self,
        *,
        origem_tipo: str,
        data: bytes | None = None,
        text: str | None = None,
        filename: str | None = None,
    ) -> ExtractionResult:
        """Extract via Gemini API; fall back cleanly to heuristic extractor on any failure."""
        if origem_tipo == "xlsx" and filename and filename.lower().endswith(".xls"):
            return self._fallback.extract(
                origem_tipo=origem_tipo, data=data, text=text, filename=filename
            )

        try:
            marked_lines, valid_markers = _build_marked_input(
                origem_tipo=origem_tipo, data=data, text=text
            )
            if not marked_lines:
                return self._fallback.extract(
                    origem_tipo=origem_tipo, data=data, text=text, filename=filename
                )

            prompt = (
                "Extraia apenas os itens cotados com preço unitário. "
                "NÃO calcule totais nem impostos. "
                "Em origem_referencia, repita exatamente o marcador entre colchetes da linha de origem.\n\n"
                + "\n".join(marked_lines[:300])
            )
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self._model}:generateContent?key={self._api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseSchema": _RESPONSE_SCHEMA,
                    "temperature": 0.0,
                },
            }

            if self._client is not None:
                resp = self._client.post(url, json=payload, timeout=30.0)
            else:
                with httpx.Client(timeout=30.0) as client:
                    resp = client.post(url, json=payload)

            resp.raise_for_status()
            body = resp.json()
            raw_json = body["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _LlmResponseSchema.model_validate(json.loads(raw_json))

            extracted_lines: list[ExtractedLine] = []
            for item in parsed.linhas:
                ref = item.origem_referencia.strip("[] ")
                if ref not in valid_markers:
                    raise ValueError(f"Marcador de origem inválido retornado pelo LLM: {ref}")
                preco = parse_decimal(item.preco_unitario)
                if preco is None or preco < 0:
                    raise ValueError(f"Preço inválido retornado pelo LLM: {item.preco_unitario}")
                qtd = parse_decimal(item.quantidade) if item.quantidade else None
                total = parse_decimal(item.valor_total) if item.valor_total else None
                extracted_lines.append(
                    ExtractedLine(
                        descricao=item.descricao.strip(),
                        part_number=item.part_number,
                        quantidade=qtd if qtd is not None and qtd > 0 else None,
                        unidade=item.unidade.strip() or "un",
                        preco_unitario=preco,
                        moeda=item.moeda,
                        incoterm=item.incoterm,
                        ncm=item.ncm,
                        valor_total=total,
                        origem_referencia=ref,
                        origem_trecho=item.origem_trecho[:500],
                    )
                )

            return ExtractionResult(
                linhas=extracted_lines,
                moeda_detectada=parsed.moeda_detectada,
                incoterm_detectado=parsed.incoterm_detectado,
                avisos=list(parsed.avisos),
            )
        except Exception:
            fb_res = self._fallback.extract(
                origem_tipo=origem_tipo, data=data, text=text, filename=filename
            )
            fb_res.avisos.insert(0, "LLM indisponível, usado extrator heurístico")
            return fb_res


def build_gemini_from_env(fallback: Extractor) -> Extractor:
    """Instantiate GeminiExtractor if configured via env vars, else return fallback."""
    provider = os.getenv("RFQ_LLM_PROVIDER", "").strip().lower()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if provider == "gemini" and api_key:
        model = os.getenv("RFQ_LLM_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        return GeminiExtractor(api_key=api_key, model=model, fallback=fallback)
    return fallback
