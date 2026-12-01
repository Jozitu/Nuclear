"""Base extraction types and Extractor protocol."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class ExtractedLine:
    """Single quotation line item extracted from XLSX, PDF, or raw text."""

    descricao: str
    preco_unitario: Decimal
    part_number: str | None = None
    quantidade: Decimal | None = None
    unidade: str = "un"
    moeda: str | None = None
    incoterm: str | None = None
    ncm: str | None = None
    valor_total: Decimal | None = None
    origem_referencia: str = ""
    origem_trecho: str = ""


@dataclass
class ExtractionResult:
    """Structured extraction output with audit warnings or fatal error."""

    linhas: list[ExtractedLine] = field(default_factory=list)
    moeda_detectada: str | None = None
    incoterm_detectado: str | None = None
    avisos: list[str] = field(default_factory=list)
    erro: str | None = None


class Extractor(Protocol):
    """Protocol implemented by heuristic and optional LLM extractors."""

    def extract(
        self,
        *,
        origem_tipo: str,
        data: bytes | None = None,
        text: str | None = None,
        filename: str | None = None,
    ) -> ExtractionResult:
        """Extract quotation lines from raw bytes or text."""
        ...
