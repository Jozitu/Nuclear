"""Deterministic currency conversion to BRL."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from app.services.parsing import normalize_currency

_KEY_FALLBACKS = {
    "USD": ("USD", "taxa_cambio_usd_brl"),
    "EUR": ("EUR", "taxa_cambio_eur_brl"),
    "CNY": ("CNY", "taxa_cambio_cny_brl"),
}


def taxa_para_brl(
    moeda: str,
    projeto_taxas: Mapping[str, Decimal | float | int | str],
) -> Decimal:
    """Return exchange rate to BRL for a given currency from project rates."""
    code = normalize_currency(moeda)
    if code == "BRL":
        return Decimal("1")

    for key in _KEY_FALLBACKS[code]:
        if key in projeto_taxas and projeto_taxas[key] is not None:
            rate = Decimal(str(projeto_taxas[key]))
            if rate <= 0:
                raise ValueError(f"Taxa de câmbio inválida para {code}: {rate}")
            return rate

    raise ValueError(f"Taxa de câmbio não configurada para {code}.")


def converter_para_brl(
    valor: Decimal | float | int | str,
    moeda: str,
    taxas: Mapping[str, Decimal | float | int | str],
) -> Decimal:
    """Convert a monetary amount to BRL using project exchange rates."""
    amount = Decimal(str(valor))
    return amount * taxa_para_brl(moeda, taxas)
