"""Deterministic proportional allocation in cents (largest remainder method)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def ratear_por_valor(total: Decimal, pesos: list[Decimal]) -> list[Decimal]:
    """Allocate `total` across `pesos` in exact cents so sum(result) == round(total, 2)."""
    if not pesos:
        return []

    total_quantized = Decimal(str(total)).quantize(CENT, rounding=ROUND_HALF_UP)
    total_cents = int((total_quantized * 100).to_integral_value(rounding=ROUND_HALF_UP))
    if total_cents == 0:
        return [Decimal("0.00") for _ in pesos]

    clean_weights = [max(Decimal(str(w)), Decimal("0")) for w in pesos]
    weight_sum = sum(clean_weights, Decimal("0"))
    if weight_sum == 0:
        clean_weights = [Decimal("1") for _ in pesos]
        weight_sum = Decimal(len(pesos))

    exact_cents = [Decimal(total_cents) * w / weight_sum for w in clean_weights]
    floored = [int(val) for val in exact_cents]
    remainder = total_cents - sum(floored)

    if remainder != 0:
        step = 1 if remainder > 0 else -1
        fractions = sorted(
            range(len(exact_cents)),
            key=lambda idx: exact_cents[idx] - floored[idx],
            reverse=(remainder > 0),
        )
        for idx in fractions[: abs(remainder)]:
            floored[idx] += step

    return [(Decimal(c) / Decimal("100")).quantize(CENT) for c in floored]
