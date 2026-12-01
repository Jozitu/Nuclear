"""Tests for heuristic XLSX quotation extraction."""

from decimal import Decimal
from io import BytesIO

import openpyxl

from app.extraction import HeuristicExtractor
from app.extraction.xlsx import extract_xlsx


def _wb_bytes(wb: openpyxl.Workbook) -> bytes:
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_extract_xlsx_english_header_row_3() -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Quote"
    ws.append(["ACME Industrial Co."])
    ws.append(["Quotation #2026-01"])
    ws.append(["Part No", "Description", "Qty", "Unit", "FOB Price (USD)", "Amount"])
    ws.append(["PN-100", "ADSS Fiber Cable 6FO", 2000, "m", 0.42, 840.00])
    ws.append(["PN-200", "Optical Splice Closure", 50, "pcs", "18.50", 925.00])

    res = extract_xlsx(_wb_bytes(wb))
    assert res.erro is None
    assert res.moeda_detectada == "USD"
    assert res.incoterm_detectado == "FOB"
    assert len(res.linhas) == 2

    first = res.linhas[0]
    assert first.part_number == "PN-100"
    assert first.descricao == "ADSS Fiber Cable 6FO"
    assert first.quantidade == Decimal("2000")
    assert first.unidade == "m"
    assert first.preco_unitario == Decimal("0.42")
    assert first.origem_referencia == "xlsx:Quote!E4"


def test_extract_xlsx_chinese_header_and_total_row() -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "报价单"
    ws.append(["品名", "型号", "数量", "单位", "单价", "金额"])
    ws.append(["太阳能路灯", "LD-066", 100, "套", "¥120.50", 12050.00])
    ws.append(["锂电池组", "BAT-48V", 100, "件", "¥80.00", 8500.00])
    ws.append(["合计", "", "", "", "", 20550.00])

    res = extract_xlsx(_wb_bytes(wb))
    assert res.erro is None
    assert len(res.linhas) == 2
    assert res.linhas[0].part_number == "LD-066"
    assert res.linhas[0].moeda == "CNY"
    assert any("total ignorada" in a.lower() for a in res.avisos)
    assert any("Divergência >1%" in a for a in res.avisos)


def test_extract_xls_legacy_rejected() -> None:
    res = HeuristicExtractor().extract(origem_tipo="xlsx", data=b"legacy", filename="old.xls")
    assert res.erro is not None
    assert ".xls" in res.erro


def test_extract_xlsx_incoterm_price_column_and_subheader() -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "PriceList"
    ws.append(["ACME TOOLS LTD"])
    ws.append(["ITEM NO.", "DESCRIPTION", "FOB NINGBO", "QTY"])
    ws.append([None, None, None, "CTN"])
    ws.append(["TL-100", "Laser Distance Meter 100m", 14.40, 50])

    res = extract_xlsx(_wb_bytes(wb))
    assert res.erro is None
    assert res.incoterm_detectado == "FOB"
    assert len(res.linhas) == 1
    assert res.linhas[0].part_number == "TL-100"
    assert res.linhas[0].preco_unitario == Decimal("14.40")
    assert res.linhas[0].quantidade == Decimal("50")
