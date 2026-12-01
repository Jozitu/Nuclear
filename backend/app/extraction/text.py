"""Heuristic text extractor for WhatsApp/e-mail snippets and PDF page lines."""

from __future__ import annotations

import re

from app.extraction.base import ExtractedLine, ExtractionResult
from app.services.parsing import detect_currency, detect_incoterm, parse_decimal
from app.services.units import KNOWN_UNIT_TOKENS

_UNIT_PATTERN = "|".join(
    sorted((re.escape(u) for u in KNOWN_UNIT_TOKENS), key=len, reverse=True)
)

# Price glued to currency or followed by per-unit suffix
_PRICE_CURRENCY_BEFORE_RE = re.compile(
    r"(?:R\$|US\$|USD|BRL|EUR|CNY|RMB|\$|€|¥)\s*(\d[\d.,]*)",
    re.IGNORECASE,
)
_PRICE_CURRENCY_AFTER_RE = re.compile(
    r"(\d[\d.,]*)\s*(?:USD|BRL|EUR|CNY|RMB|元)(?=\b|/)",
    re.IGNORECASE,
)
_PRICE_PER_UNIT_RE = re.compile(
    rf"(\d[\d.,]*)\s*(?:/\s*(?:{_UNIT_PATTERN})|\b(?:each|per\s+(?:{_UNIT_PATTERN}))\b)",
    re.IGNORECASE,
)

_QTY_UNIT_RE = re.compile(
    rf"\b(\d[\d.,]*)\s*({_UNIT_PATTERN})\.?(?=\b|\s|$|[-,;:])",
    re.IGNORECASE,
)


def _extract_price(line: str) -> tuple[str | None, str | None, tuple[int, int] | None]:
    for regex in (_PRICE_CURRENCY_BEFORE_RE, _PRICE_CURRENCY_AFTER_RE, _PRICE_PER_UNIT_RE):
        match = regex.search(line)
        if match:
            span = match.span()
            currency = detect_currency(match.group(0))
            return match.group(1), currency, span
    return None, None, None


def parse_text_lines(text: str, ref_prefix: str = "texto") -> ExtractionResult:
    """Extract structured quotation lines from unstructured text."""
    moeda_global = detect_currency(text)
    incoterm_global = detect_incoterm(text)
    linhas: list[ExtractedLine] = []
    avisos: list[str] = []

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        price_num_str, price_currency, price_span = _extract_price(line)
        if price_num_str is None or price_span is None:
            continue

        preco = parse_decimal(price_num_str)
        if preco is None or preco < 0:
            continue

        # Remove full price (+ optional '/unit' suffix) before scanning quantity
        rest = (line[: price_span[0]] + " " + line[price_span[1] :]).strip()
        rest = re.sub(rf"^\s*/\s*(?:{_UNIT_PATTERN})\b", " ", rest, flags=re.IGNORECASE)
        rest = re.sub(rf"\s+/\s*(?:{_UNIT_PATTERN})\b", " ", rest, flags=re.IGNORECASE)

        qty_val = None
        unit_str = "un"
        matches = list(_QTY_UNIT_RE.finditer(rest))
        if matches:
            before_price = [m for m in matches if m.start() < price_span[0]]
            qty_match = before_price[-1] if before_price else matches[0]
            qty_val = parse_decimal(qty_match.group(1))
            unit_str = qty_match.group(2)
            rest = (rest[: qty_match.start()] + " " + rest[qty_match.end() :]).strip()

        line_incoterm = detect_incoterm(line) or incoterm_global
        line_currency = price_currency or detect_currency(line) or moeda_global

        # Clean leftover incoterm / punctuation from description
        desc = re.sub(
            r"\b(EXW|FCA|FOB|CFR|CPT|CIF|CIP|DAP|DDP)\b(?:\s+[A-Z][a-zA-Z]+)?",
            " ",
            rest,
            flags=re.IGNORECASE,
        )
        desc = re.sub(r"[\s\-:@/|]+", " ", desc).strip(" .,-:;")
        if not desc:
            desc = line[:120]

        linhas.append(
            ExtractedLine(
                descricao=desc,
                part_number=None,
                quantidade=qty_val if qty_val is not None and qty_val > 0 else None,
                unidade=unit_str,
                preco_unitario=preco,
                moeda=line_currency,
                incoterm=line_incoterm,
                ncm=None,
                valor_total=None,
                origem_referencia=f"{ref_prefix}:l{line_no}",
                origem_trecho=line[:500],
            )
        )

    return ExtractionResult(
        linhas=linhas,
        moeda_detectada=moeda_global,
        incoterm_detectado=incoterm_global,
        avisos=avisos,
    )
