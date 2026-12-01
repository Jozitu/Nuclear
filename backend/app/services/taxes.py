"""Brazilian import tax defaults, NCM lookup, and AFRMM calculation."""

from __future__ import annotations

import re
import sqlite3
from decimal import Decimal, ROUND_HALF_UP

from app.services.landed_cost import TaxRates

CENT = Decimal("0.01")

# Valores de referência editáveis — validar com despachante
ICMS_UF: dict[str, Decimal] = {
    "SP": Decimal("0.18"),
    "RJ": Decimal("0.22"),
    "MG": Decimal("0.18"),
    "PR": Decimal("0.195"),
    "SC": Decimal("0.17"),
    "RS": Decimal("0.17"),
    "ES": Decimal("0.17"),
    "BA": Decimal("0.205"),
    "PE": Decimal("0.205"),
    "CE": Decimal("0.20"),
    "GO": Decimal("0.19"),
    "DF": Decimal("0.20"),
    "AM": Decimal("0.20"),
}
ICMS_PADRAO = Decimal("0.18")

PIS_PADRAO = Decimal("0.021")
COFINS_PADRAO = Decimal("0.0965")
II_PADRAO = Decimal("0.14")
IPI_PADRAO = Decimal("0.10")
AFRMM_MARITIMO = Decimal("0.08")


def normalizar_ncm(s: str | None) -> str | None:
    """Keep digits only; return 8-digit NCM or None."""
    if not s:
        return None
    digits = re.sub(r"\D", "", s)
    return digits if len(digits) == 8 else None


def calcular_afrmm(frete_brl: Decimal, modal: str) -> Decimal:
    """Compute 8% AFRMM on ocean freight in BRL when modal == 'maritimo'."""
    if modal.strip().lower() == "maritimo" and frete_brl > 0:
        return (Decimal(str(frete_brl)) * AFRMM_MARITIMO).quantize(CENT, rounding=ROUND_HALF_UP)
    return Decimal("0.00")


def resolver_aliquotas(
    conn: sqlite3.Connection | None,
    ncm: str | None,
    uf: str,
) -> tuple[TaxRates, bool]:
    """Resolve TaxRates for (ncm, uf). Returns (rates, aliquotas_estimadas)."""
    icms = ICMS_UF.get(uf.strip().upper(), ICMS_PADRAO)
    ncm_norm = normalizar_ncm(ncm)

    if conn is not None and ncm_norm is not None:
        row = conn.execute(
            "SELECT ii, ipi, pis, cofins FROM ncm_aliquotas WHERE codigo = ?",
            (ncm_norm,),
        ).fetchone()
        if row is not None:
            ii = Decimal(str(row["ii"]))
            ipi = Decimal(str(row["ipi"]))
            pis = Decimal(str(row["pis"]))
            cofins = Decimal(str(row["cofins"]))
            return (
                TaxRates(
                    ii=ii,
                    ipi=ipi,
                    pis_cofins=pis + cofins,
                    icms=icms,
                ),
                False,
            )

    return (
        TaxRates(
            ii=II_PADRAO,
            ipi=IPI_PADRAO,
            pis_cofins=PIS_PADRAO + COFINS_PADRAO,
            icms=icms,
        ),
        True,
    )
