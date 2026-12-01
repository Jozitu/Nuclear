"""Tests for FX conversion to BRL."""

from decimal import Decimal

import pytest

from app.services.fx import converter_para_brl, taxa_para_brl


def test_converter_para_brl() -> None:
    taxas = {"USD": Decimal("5.50"), "EUR": Decimal("6.00"), "CNY": Decimal("0.77")}
    assert taxa_para_brl("BRL", taxas) == Decimal("1")
    assert converter_para_brl("100", "USD", taxas) == Decimal("550.00")
    assert converter_para_brl("100", "RMB", taxas) == Decimal("77.00")
    assert converter_para_brl("10", "EUR", {"taxa_cambio_eur_brl": 6.1}) == Decimal("61.0")


def test_taxa_invalida() -> None:
    with pytest.raises(ValueError):
        taxa_para_brl("USD", {"USD": 0})
