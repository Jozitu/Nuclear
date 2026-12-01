"""Tests for tax defaults, NCM lookup, AFRMM, and extended Landed Cost."""

import sqlite3
from decimal import Decimal

from app.services.landed_cost import TaxRates, calcular_landed_cost
from app.services.taxes import calcular_afrmm, normalizar_ncm, resolver_aliquotas


def test_normalizar_ncm_e_afrmm() -> None:
    assert normalizar_ncm("8544.70-10") == "85447010"
    assert normalizar_ncm("1234") is None
    assert calcular_afrmm(Decimal("100.00"), "maritimo") == Decimal("8.00")
    assert calcular_afrmm(Decimal("100.00"), "aereo") == Decimal("0.00")


def test_resolver_aliquotas_fallback_e_tabela() -> None:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "CREATE TABLE ncm_aliquotas (codigo TEXT PRIMARY KEY, descricao TEXT, ii REAL, ipi REAL, pis REAL, cofins REAL, updated_at TEXT)"
    )
    conn.execute(
        "INSERT INTO ncm_aliquotas VALUES ('85447010', 'Fibra', 0.16, 0.05, 0.021, 0.0965, '2026-01-01')"
    )

    rates_custom, est_custom = resolver_aliquotas(conn, "8544.70.10", "RJ")
    assert est_custom is False
    assert rates_custom.ii == Decimal("0.16")
    assert rates_custom.icms == Decimal("0.22")

    rates_fb, est_fb = resolver_aliquotas(conn, "99999999", "SC")
    assert est_fb is True
    assert rates_fb.ii == Decimal("0.14")
    assert rates_fb.icms == Decimal("0.17")


def test_landed_cost_com_despesas_e_afrmm() -> None:
    # Cálculo manual:
    # Mercadoria: 100.00 * 1 * 5.00 = 500.00; Frete = 100.00; Seguro = 0.00 -> VA = 600.00
    # AFRMM (8% sobre frete 100) = 8.00; Despesas aduaneiras = 50.00
    # II (10% VA) = 60.00; IPI (5% sobre VA+II=660) = 33.00; PIS/COFINS (11.75% VA) = 70.50
    # Base sem ICMS = 600 + 60 + 33 + 70.50 + 50 + 8 = 821.50
    # ICMS por dentro (18%) = (821.50 / 0.82) * 0.18 = 180.329268... -> 180.33
    # Tributos = 60 + 33 + 70.50 + 180.329268... = 343.83
    # Total = 600.00 + 343.83 + 50.00 + 8.00 = 1001.83
    afrmm = calcular_afrmm(Decimal("100.00"), "maritimo")
    res = calcular_landed_cost(
        preco_unitario_original="100.00",
        quantidade=1,
        taxa_cambio_para_brl="5.00",
        frete_rateado_brl="100.00",
        seguro_rateado_brl="0.00",
        despesas_aduaneiras_brl="50.00",
        afrmm_brl=afrmm,
        aliquotas=TaxRates(
            ii=Decimal("0.10"),
            ipi=Decimal("0.05"),
            pis_cofins=Decimal("0.1175"),
            icms=Decimal("0.18"),
        ),
    )

    assert res.valor_aduaneiro_brl == Decimal("600.00")
    assert res.afrmm_brl == Decimal("8.00")
    assert res.despesas_brl == Decimal("50.00")
    assert res.ii_brl == Decimal("60.00")
    assert res.ipi_brl == Decimal("33.00")
    assert res.pis_cofins_brl == Decimal("70.50")
    assert res.icms_brl == Decimal("180.33")
    assert res.tributos_brl == Decimal("343.83")
    assert res.custo_total_landed_brl == Decimal("1001.83")
