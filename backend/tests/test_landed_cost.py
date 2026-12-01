"""Tests for deterministic Landed Cost calculations."""

from decimal import Decimal

import pytest

from app.services.landed_cost import TaxRates, calcular_landed_cost


def test_calcular_landed_cost_sem_tributos() -> None:
    result = calcular_landed_cost(
        preco_unitario_original="10.00",
        quantidade=5,
        taxa_cambio_para_brl="5.50",
        frete_rateado_brl="100.00",
        seguro_rateado_brl="25.00",
    )

    assert result.valor_mercadoria_brl == Decimal("275.00")
    assert result.tributos_brl == Decimal("0.00")
    assert result.custo_total_landed_brl == Decimal("400.00")
    assert result.custo_unitario_landed_brl == Decimal("80.00")


def test_calcular_landed_cost_com_cascata_tributaria() -> None:
    result = calcular_landed_cost(
        preco_unitario_original="100.00",
        quantidade=1,
        taxa_cambio_para_brl="5.00",
        frete_rateado_brl="50.00",
        seguro_rateado_brl="0.00",
        aliquotas=TaxRates(
            ii=Decimal("0.10"),
            ipi=Decimal("0.05"),
            pis_cofins=Decimal("0.1175"),
            icms=Decimal("0.18"),
        ),
    )

    # VA = 550.00; II = 55.00; IPI = (550+55)*0.05 = 30.25; PIS/COFINS = 550*0.1175 = 64.625
    # Base sem ICMS = 699.875 -> ICMS por dentro 18% = (699.875 / 0.82) * 0.18 = 153.631097...
    # Tributos = 303.51; Total = 853.51
    assert result.valor_mercadoria_brl == Decimal("500.00")
    assert result.tributos_brl == Decimal("303.51")
    assert result.custo_total_landed_brl == Decimal("853.51")
    assert result.custo_unitario_landed_brl == Decimal("853.51")


def test_calcular_landed_cost_rejeita_parametros_invalidos() -> None:
    with pytest.raises(ValueError):
        calcular_landed_cost(
            preco_unitario_original="-1",
            quantidade=1,
            taxa_cambio_para_brl="5.0",
        )
