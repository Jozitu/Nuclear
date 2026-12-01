"""Tests for Incoterm adjustments and warnings."""

from decimal import Decimal

from app.services.incoterms import ajustar_por_incoterm


def test_incoterm_fob_sem_frete_gera_alerta_e_seguro_estimado() -> None:
    ajuste = ajustar_por_incoterm(
        "FOB",
        valor_mercadoria_brl=Decimal("1000.00"),
        frete_brl=None,
        seguro_brl=None,
        custos_origem_brl=None,
        seguro_pct_padrao=Decimal("0.005"),
    )
    assert ajuste.frete_brl == Decimal("0.00")
    assert ajuste.seguro_brl == Decimal("5.00")
    assert ajuste.tributos_inclusos is False
    assert any("frete internacional não informado" in a for a in ajuste.alertas)
    assert any("seguro estimado" in a for a in ajuste.alertas)


def test_incoterm_cif_e_ddp() -> None:
    cif = ajustar_por_incoterm(
        "CIF",
        valor_mercadoria_brl=Decimal("1000.00"),
        frete_brl=Decimal("200.00"),
        seguro_brl=Decimal("20.00"),
        custos_origem_brl=Decimal("50.00"),
        seguro_pct_padrao=Decimal("0.005"),
    )
    assert (cif.frete_brl, cif.seguro_brl, cif.custos_origem_brl) == (
        Decimal("0.00"),
        Decimal("0.00"),
        Decimal("0.00"),
    )

    ddp = ajustar_por_incoterm(
        "DDP",
        valor_mercadoria_brl=Decimal("1000.00"),
        frete_brl=None,
        seguro_brl=None,
        custos_origem_brl=None,
        seguro_pct_padrao=Decimal("0.005"),
    )
    assert ddp.tributos_inclusos is True
    assert any("DDP" in a for a in ddp.alertas)


def test_seguro_estimado_sem_notacao_cientifica() -> None:
    ajuste = ajustar_por_incoterm(
        "FOB",
        valor_mercadoria_brl=Decimal("1000.00"),
        frete_brl=Decimal("100.00"),
        seguro_brl=None,
        custos_origem_brl=None,
        seguro_pct_padrao=Decimal("0.10"),
    )
    assert "seguro estimado (10%)" in ajuste.alertas
