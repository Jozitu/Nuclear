"""Heuristic XLSX quotation table extractor using openpyxl."""

from __future__ import annotations

import re
import unicodedata
import warnings
from decimal import Decimal
from io import BytesIO

import openpyxl
from openpyxl.utils import get_column_letter

from app.extraction.base import ExtractedLine, ExtractionResult
from app.services.parsing import detect_currency, detect_incoterm, parse_decimal

_TOTAL_MARKERS = ("total", "subtotal", "grand total", "合计", "总计", "小计")

_HEADER_KEYWORDS: dict[str, tuple[str, ...]] = {
    "desc": (
        "description",
        "descricao",
        "produto",
        "product",
        "item",
        "name",
        "品名",
        "产品名称",
        "名称",
        "描述",
        "规格",
    ),
    "pn": (
        "part no",
        "part number",
        "item no",
        "item code",
        "art no",
        "p/n",
        "pn",
        "model",
        "modelo",
        "型号",
        "货号",
        "codigo",
        "code",
        "sku",
        "ref",
    ),
    "qty": ("qty", "quantity", "quantidade", "qtd", "数量"),
    "unit": ("unit", "unidade", "un", "uom", "单位"),
    "price_exact": ("unit price", "unit cost", "preco unit", "valor unit", "单价"),
    "price": ("price", "preco", "valor", "价格"),
    "amount": ("amount", "total", "valor total", "金额", "总价"),
    "ncm": ("ncm", "hs code", "hs", "海关编码"),
}

_INCOTERM_PRICE_COL_RE = re.compile(r"^(?:exw|fca|fob|cfr|cpt|cif|cip|dap|ddp)\b")


def _norm_header(val: object) -> str:
    if val is None:
        return ""
    raw = str(val).strip().lower()
    decomposed = unicodedata.normalize("NFKD", raw)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _cell_str(val: object) -> str:
    if val is None:
        return ""
    return str(val).strip()


def _match_column(cell_norm: str) -> str | None:
    if not cell_norm:
        return None
    # Check amount before price/unit so "total amount" isn't confused
    for kw in _HEADER_KEYWORDS["amount"]:
        if kw in cell_norm and "unit" not in cell_norm and "单价" not in cell_norm:
            return "amount"
    # Check exact unit-price phrases before generic unit or price
    for kw in _HEADER_KEYWORDS["price_exact"]:
        if kw in cell_norm:
            return "price"
    for kw in _HEADER_KEYWORDS["price"]:
        if kw in cell_norm:
            return "price"
    if _INCOTERM_PRICE_COL_RE.match(cell_norm) and "incoterm" not in cell_norm:
        return "price"
    for field in ("ncm", "pn", "qty", "unit", "desc"):
        for kw in _HEADER_KEYWORDS[field]:
            if kw in cell_norm:
                return field
    return None


def _detect_header(rows: list[tuple[object, ...]]) -> tuple[int, dict[str, int], str | None, str | None] | None:
    best: tuple[int, int, dict[str, int], str | None, str | None] | None = None

    for row_idx, row in enumerate(rows[:30]):
        col_map: dict[str, int] = {}
        score = 0
        header_texts: list[str] = []

        for col_idx, val in enumerate(row):
            raw_text = _cell_str(val)
            if raw_text:
                header_texts.append(raw_text)
            norm = _norm_header(val)
            col_kind = _match_column(norm)
            if col_kind and col_kind not in col_map:
                col_map[col_kind] = col_idx
                score += 2 if col_kind in {"desc", "price"} else 1

        if "desc" in col_map and "price" in col_map:
            joined = " ".join(header_texts)
            moeda = detect_currency(joined)
            incoterm = detect_incoterm(joined)
            if best is None or score > best[0]:
                best = (score, row_idx, col_map, moeda, incoterm)

    if best is None:
        return None
    _, row_idx, col_map, moeda, incoterm = best
    return row_idx, col_map, moeda, incoterm


def extract_xlsx(data: bytes) -> ExtractionResult:
    """Extract quotation lines from an .xlsx workbook."""
    if not data:
        return ExtractionResult(erro="Arquivo XLSX vazio.")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        try:
            wb = openpyxl.load_workbook(BytesIO(data), data_only=True, read_only=True)
        except Exception as exc:
            return ExtractionResult(erro=f"Não foi possível abrir o arquivo XLSX: {exc}")

        return _extract_from_workbook(wb)


def _extract_from_workbook(wb: openpyxl.Workbook) -> ExtractionResult:
    linhas: list[ExtractedLine] = []
    avisos: list[str] = []
    moeda_doc: str | None = None
    incoterm_doc: str | None = None

    try:
        for sheet in wb.worksheets:
            raw_rows = list(sheet.iter_rows(values_only=True))
            if not raw_rows:
                continue

            # Scan preamble (first 10 rows) for document currency / incoterm hints
            for pre_row in raw_rows[:10]:
                pre_text = " ".join(_cell_str(v) for v in pre_row if v is not None)
                if not moeda_doc:
                    moeda_doc = detect_currency(pre_text)
                if not incoterm_doc:
                    incoterm_doc = detect_incoterm(pre_text)

            header_info = _detect_header(raw_rows)
            if header_info is None:
                continue

            header_idx, col_map, header_moeda, header_incoterm = header_info
            moeda_aba = header_moeda or moeda_doc
            incoterm_aba = header_incoterm or incoterm_doc
            moeda_doc = moeda_doc or moeda_aba
            incoterm_doc = incoterm_doc or incoterm_aba

            empty_streak = 0
            for offset, row in enumerate(raw_rows[header_idx + 1 :], start=header_idx + 2):
                values = [_cell_str(v) for v in row]
                if not any(values):
                    empty_streak += 1
                    if empty_streak >= 5:
                        break
                    continue
                empty_streak = 0

                def _get(field: str) -> object:
                    idx = col_map.get(field)
                    return row[idx] if idx is not None and idx < len(row) else None

                desc_raw = _cell_str(_get("desc"))
                pn_raw = _cell_str(_get("pn")) or None
                row_norm = _norm_header(" ".join(v for v in values if v))
                desc_norm = _norm_header(desc_raw)

                if any(marker in desc_norm for marker in _TOTAL_MARKERS) or any(
                    _norm_header(_cell_str(v)) in _TOTAL_MARKERS for v in row[:3]
                ):
                    avisos.append(f"Linha de total ignorada em {sheet.title}!r{offset}")
                    continue

                price_val = _get("price")
                preco = parse_decimal(price_val)
                if preco is None or preco < 0:
                    continue

                if not desc_raw and pn_raw:
                    desc_raw = pn_raw
                if not desc_raw:
                    continue

                qty_val = parse_decimal(_get("qty"))
                unit_raw = _cell_str(_get("unit")) or "un"
                amount_val = parse_decimal(_get("amount"))
                ncm_raw = _cell_str(_get("ncm")) or None
                moeda_linha = detect_currency(_cell_str(price_val)) or moeda_aba
                incoterm_linha = detect_incoterm(row_norm) or incoterm_aba

                if qty_val is not None and qty_val > 0 and amount_val is not None and amount_val > 0:
                    expected = qty_val * preco
                    if expected > 0 and abs(expected - amount_val) / expected > Decimal("0.01"):
                        avisos.append(
                            f"Divergência >1% entre qtd×preço ({expected}) e total ({amount_val}) em {sheet.title}!r{offset}"
                        )

                price_col_letter = get_column_letter(col_map["price"] + 1)
                origem_ref = f"xlsx:{sheet.title}!{price_col_letter}{offset}"
                origem_trecho = " | ".join(v for v in values if v)

                linhas.append(
                    ExtractedLine(
                        descricao=desc_raw,
                        part_number=pn_raw,
                        quantidade=qty_val if qty_val is not None and qty_val > 0 else None,
                        unidade=unit_raw,
                        preco_unitario=preco,
                        moeda=moeda_linha,
                        incoterm=incoterm_linha,
                        ncm=ncm_raw,
                        valor_total=amount_val,
                        origem_referencia=origem_ref,
                        origem_trecho=origem_trecho[:500],
                    )
                )
    finally:
        wb.close()

    if not linhas and not avisos:
        avisos.append("Nenhuma tabela com descrição e preço unitário identificada no XLSX.")

    return ExtractionResult(
        linhas=linhas,
        moeda_detectada=moeda_doc,
        incoterm_detectado=incoterm_doc,
        avisos=avisos,
    )


def xlsx_to_marked_lines(data: bytes) -> list[str]:
    """Serialize XLSX rows into `[xlsx:Sheet!rN] ...` markers for optional LLM input."""
    wb = openpyxl.load_workbook(BytesIO(data), data_only=True, read_only=True)
    marked: list[str] = []
    try:
        for sheet in wb.worksheets:
            for idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                vals = [_cell_str(v) for v in row if v is not None and _cell_str(v)]
                if vals:
                    marked.append(f"[xlsx:{sheet.title}!r{idx}] {' | '.join(vals)}")
    finally:
        wb.close()
    return marked
