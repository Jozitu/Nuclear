"""Deterministic Landed Cost calculations in pure Python (never LLM math)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def _round_brl(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class TaxRates:
    """Import tax rates as decimals (e.g. 0.14 = 14%)."""

    ii: Decimal = Decimal("0.00")
    ipi: Decimal = Decimal("0.00")
    pis_cofins: Decimal = Decimal("0.00")
    icms: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class LandedCostResult:
    """Deterministic Landed Cost breakdown in BRL."""

    valor_mercadoria_brl: Decimal
    frete_rateado_brl: Decimal
    seguro_rateado_brl: Decimal
    tributos_brl: Decimal
    custo_total_landed_brl: Decimal
    custo_unitario_landed_brl: Decimal
    valor_aduaneiro_brl: Decimal = Decimal("0.00")
    ii_brl: Decimal = Decimal("0.00")
    ipi_brl: Decimal = Decimal("0.00")
    pis_cofins_brl: Decimal = Decimal("0.00")
    icms_brl: Decimal = Decimal("0.00")
    despesas_brl: Decimal = Decimal("0.00")
    afrmm_brl: Decimal = Decimal("0.00")
    custos_origem_brl: Decimal = Decimal("0.00")


def calcular_landed_cost(
    *,
    preco_unitario_original: Decimal | float | str,
    quantidade: Decimal | float | str,
    taxa_cambio_para_brl: Decimal | float | str,
    frete_rateado_brl: Decimal | float | str = 0,
    seguro_rateado_brl: Decimal | float | str = 0,
    aliquotas: TaxRates | None = None,
    despesas_aduaneiras_brl: Decimal | float | str = 0,
    afrmm_brl: Decimal | float | str = 0,
    custos_origem_brl: Decimal | float | str = 0,
    tributos_inclusos: bool = False,
) -> LandedCostResult:
    """Compute deterministic Landed Cost (valor aduaneiro + cascata tributária)."""
    preco = Decimal(str(preco_unitario_original))
    qtd = Decimal(str(quantidade))
    cambio = Decimal(str(taxa_cambio_para_brl))
    frete = Decimal(str(frete_rateado_brl))
    seguro = Decimal(str(seguro_rateado_brl))
    despesas = Decimal(str(despesas_aduaneiras_brl))
    afrmm = Decimal(str(afrmm_brl))
    origem = Decimal(str(custos_origem_brl))
    rates = aliquotas or TaxRates()

    if (
        preco < 0
        or qtd <= 0
        or cambio <= 0
        or frete < 0
        or seguro < 0
        or despesas < 0
        or afrmm < 0
        or origem < 0
    ):
        raise ValueError("Parâmetros numéricos inválidos para cálculo de Landed Cost.")

    valor_mercadoria = _round_brl(preco * qtd * cambio)
    valor_aduaneiro = _round_brl(valor_mercadoria + frete + seguro + origem)

    if rates.icms >= Decimal("1"):
        raise ValueError("Alíquota de ICMS deve ser menor que 100%.")

    if tributos_inclusos:
        ii_valor = Decimal("0.00")
        ipi_valor = Decimal("0.00")
        pis_cofins_valor = Decimal("0.00")
        icms_valor = Decimal("0.00")
        tributos = Decimal("0.00")
    else:
        ii_valor = valor_aduaneiro * rates.ii
        ipi_valor = (valor_aduaneiro + ii_valor) * rates.ipi
        pis_cofins_valor = valor_aduaneiro * rates.pis_cofins
        base_sem_icms = valor_aduaneiro + ii_valor + ipi_valor + pis_cofins_valor + despesas + afrmm
        icms_valor = (
            (base_sem_icms / (Decimal("1") - rates.icms)) * rates.icms
            if rates.icms > 0
            else Decimal("0.00")
        )
        tributos = _round_brl(ii_valor + ipi_valor + pis_cofins_valor + icms_valor)

    custo_total = _round_brl(valor_aduaneiro + tributos + despesas + afrmm)
    custo_unitario = _round_brl(custo_total / qtd)

    return LandedCostResult(
        valor_mercadoria_brl=valor_mercadoria,
        frete_rateado_brl=_round_brl(frete),
        seguro_rateado_brl=_round_brl(seguro),
        tributos_brl=tributos,
        custo_total_landed_brl=custo_total,
        custo_unitario_landed_brl=custo_unitario,
        valor_aduaneiro_brl=valor_aduaneiro,
        ii_brl=_round_brl(ii_valor),
        ipi_brl=_round_brl(ipi_valor),
        pis_cofins_brl=_round_brl(pis_cofins_valor),
        icms_brl=_round_brl(icms_valor),
        despesas_brl=_round_brl(despesas),
        afrmm_brl=_round_brl(afrmm),
        custos_origem_brl=_round_brl(origem),
    )
