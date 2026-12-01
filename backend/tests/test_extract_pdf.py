"""Tests for PDF quotation extraction using fpdf2 synthetic fixtures."""

from decimal import Decimal

from fpdf import FPDF

from app.extraction.pdf import extract_pdf


def test_extract_pdf_with_text() -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 8, "Quotation CIF Santos", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "Ball Bearing 6205 1000 pcs USD 1.45/pc", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, "Steel Shaft 20mm 500 m USD 4.20/m", new_x="LMARGIN", new_y="NEXT")
    pdf_bytes = bytes(pdf.output())

    res = extract_pdf(pdf_bytes)
    assert res.erro is None
    assert res.incoterm_detectado == "CIF"
    assert res.moeda_detectada == "USD"
    assert len(res.linhas) == 2
    assert res.linhas[0].preco_unitario == Decimal("1.45")
    assert res.linhas[0].quantidade == Decimal("1000")
    assert res.linhas[0].origem_referencia.startswith("pdf:p1:l")


def test_extract_pdf_sem_texto_retorna_erro() -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf_bytes = bytes(pdf.output())

    res = extract_pdf(pdf_bytes)
    assert res.erro is not None
    assert "escaneado" in res.erro
