"""Deterministic Incoterm cost adjustments and divergence alerts."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from app.services.parsing import format_decimal_plain, normalize_incoterm

CENT = Decimal("0.01")


@dataclass(frozen=True)
class AjusteIncoterm:
    """Normalized freight, insurance, origin cost, tax flag, and warnings per line."""

    frete_brl: Decimal
    seguro_brl: Decimal
    custos_origem_brl: Decimal
    tributos_inclusos: bool
    alertas: list[str]


def _round_brl(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def ajustar_por_incoterm(
    incoterm: str,
    *,
    valor_mercadoria_brl: Decimal,
    frete_brl: Decimal | None,
    seguro_brl: Decimal | None,
    custos_origem_brl: Decimal | None,
    seguro_pct_padrao: Decimal,
) -> AjusteIncoterm:
    """Normalize shipping/insurance/origin adders and generate Incoterm warnings."""
    code = normalize_incoterm(incoterm)
    alertas: list[str] = []

    frete_val = _round_brl(frete_brl) if frete_brl is not None else Decimal("0.00")
    origem_val = _round_brl(custos_origem_brl) if custos_origem_brl is not None else Decimal("0.00")

    def _resolve_seguro() -> Decimal:
        if seguro_brl is not None:
            return _round_brl(seguro_brl)
        estimado = _round_brl(Decimal(str(valor_mercadoria_brl)) * Decimal(str(seguro_pct_padrao)))
        pct_display = format_decimal_plain(Decimal(str(seguro_pct_padrao)) * Decimal("100"))
        alertas.append(f"seguro estimado ({pct_display}%)")
        return estimado

    if code == "EXW":
        if custos_origem_brl is None or origem_val <= 0:
            alertas.append("EXW: custos de origem não informados — TCO subestimado")
        if frete_brl is None or frete_val <= 0:
            alertas.append("frete internacional não informado — TCO subestimado")
        return AjusteIncoterm(
            frete_brl=frete_val,
            seguro_brl=_resolve_seguro(),
            custos_origem_brl=origem_val,
            tributos_inclusos=False,
            alertas=alertas,
        )

    if code in {"FCA", "FOB"}:
        if frete_brl is None or frete_val <= 0:
            alertas.append("frete internacional não informado — TCO subestimado")
        return AjusteIncoterm(
            frete_brl=frete_val,
            seguro_brl=_resolve_seguro(),
            custos_origem_brl=Decimal("0.00"),
            tributos_inclusos=False,
            alertas=alertas,
        )

    if code in {"CFR", "CPT"}:
        return AjusteIncoterm(
            frete_brl=Decimal("0.00"),
            seguro_brl=_resolve_seguro(),
            custos_origem_brl=Decimal("0.00"),
            tributos_inclusos=False,
            alertas=alertas,
        )

    if code in {"CIF", "CIP", "DAP"}:
        return AjusteIncoterm(
            frete_brl=Decimal("0.00"),
            seguro_brl=Decimal("0.00"),
            custos_origem_brl=Decimal("0.00"),
            tributos_inclusos=False,
            alertas=alertas,
        )

    # DDP
    alertas.append("DDP: tributos já inclusos pelo fornecedor")
    return AjusteIncoterm(
        frete_brl=Decimal("0.00"),
        seguro_brl=Decimal("0.00"),
        custos_origem_brl=Decimal("0.00"),
        tributos_inclusos=True,
        alertas=alertas,
    )
