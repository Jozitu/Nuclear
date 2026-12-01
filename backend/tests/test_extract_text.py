"""Tests for WhatsApp/e-mail raw text quotation extraction."""

from decimal import Decimal

from app.extraction.text import parse_text_lines


def test_parse_whatsapp_three_items_ignores_greeting() -> None:
    sample = """Bom dia! Segue nossa cotação FOB Shenzhen:
ADSS 6FO 2000m USD 0.42/m
Drop 1FO 5000m $0.11/m
Caixa CTO 16F 40 pcs 18.50 USD/pc
Qualquer dúvida me avise."""

    res = parse_text_lines(sample, ref_prefix="texto")
    assert res.erro is None
    assert res.incoterm_detectado == "FOB"
    assert res.moeda_detectada == "USD"
    assert len(res.linhas) == 3

    assert res.linhas[0].quantidade == Decimal("2000")
    assert res.linhas[0].unidade == "m"
    assert res.linhas[0].preco_unitario == Decimal("0.42")
    assert res.linhas[0].origem_referencia == "texto:l2"

    assert res.linhas[1].preco_unitario == Decimal("0.11")
    assert res.linhas[1].origem_referencia == "texto:l3"

    assert res.linhas[2].quantidade == Decimal("40")
    assert res.linhas[2].unidade == "pcs"
    assert res.linhas[2].preco_unitario == Decimal("18.50")
    assert res.linhas[2].origem_referencia == "texto:l4"


def test_parse_text_prefers_quantity_closest_before_price() -> None:
    res = parse_text_lines(
        "PN-6FO-80 Cabo Optico ADSS 80m 6FO 2000m USD 0.42/m FOB",
        ref_prefix="texto",
    )
    assert len(res.linhas) == 1
    assert res.linhas[0].quantidade == Decimal("2000")
    assert res.linhas[0].unidade == "m"
    assert "80m" in res.linhas[0].descricao
