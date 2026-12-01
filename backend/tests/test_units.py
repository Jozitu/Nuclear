"""Tests for unit normalization and dimension compatibility."""

from decimal import Decimal

from app.services.units import fator_unidade, mesma_dimensao, normalizar_unidade


def test_normalizar_comprimento() -> None:
    qtd, unit, dim = normalizar_unidade(Decimal("2"), "km")
    assert (qtd, unit, dim) == (Decimal("2000"), "m", "comprimento")

    qtd_cm, unit_cm, _ = normalizar_unidade(Decimal("150"), "cm.")
    assert (qtd_cm, unit_cm) == (Decimal("1.50"), "m")

    qtd_zh, unit_zh, _ = normalizar_unidade(Decimal("500"), "米")
    assert (qtd_zh, unit_zh) == (Decimal("500"), "m")


def test_normalizar_massa_e_contagem() -> None:
    assert normalizar_unidade(Decimal("2"), "ton") == (Decimal("2000"), "kg", "massa")
    assert normalizar_unidade(Decimal("3"), "dz") == (Decimal("36"), "un", "contagem")
    assert normalizar_unidade(Decimal("100"), "pcs") == (Decimal("100"), "un", "contagem")


def test_dimensoes_proprias_e_desconhecida() -> None:
    assert normalizar_unidade(Decimal("5"), "pair") == (Decimal("5"), "par", "par")
    assert normalizar_unidade(Decimal("2"), "kit") == (Decimal("2"), "set", "set")
    assert normalizar_unidade(Decimal("4"), "ctn") == (Decimal("4"), "caixa", "caixa")
    assert normalizar_unidade(Decimal("10"), "tambores") == (Decimal("10"), "tambores", "desconhecida")


def test_mesma_dimensao_e_fator() -> None:
    assert mesma_dimensao("km", "ft") is True
    assert mesma_dimensao("pcs", "par") is False
    assert fator_unidade("dozen") == Decimal("12")
