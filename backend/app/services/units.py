"""Deterministic unit normalization and dimension checks."""

from __future__ import annotations

from decimal import Decimal

# Map normalized unit token -> (base_unit, dimension, factor_to_base)
_UNIT_SPECS: dict[str, tuple[str, str, Decimal]] = {
    # Comprimento -> m
    "m": ("m", "comprimento", Decimal("1")),
    "metro": ("m", "comprimento", Decimal("1")),
    "metros": ("m", "comprimento", Decimal("1")),
    "meter": ("m", "comprimento", Decimal("1")),
    "meters": ("m", "comprimento", Decimal("1")),
    "米": ("m", "comprimento", Decimal("1")),
    "km": ("m", "comprimento", Decimal("1000")),
    "cm": ("m", "comprimento", Decimal("0.01")),
    "mm": ("m", "comprimento", Decimal("0.001")),
    "ft": ("m", "comprimento", Decimal("0.3048")),
    "in": ("m", "comprimento", Decimal("0.0254")),
    "yd": ("m", "comprimento", Decimal("0.9144")),
    # Massa -> kg
    "kg": ("kg", "massa", Decimal("1")),
    "kgs": ("kg", "massa", Decimal("1")),
    "公斤": ("kg", "massa", Decimal("1")),
    "g": ("kg", "massa", Decimal("0.001")),
    "t": ("kg", "massa", Decimal("1000")),
    "ton": ("kg", "massa", Decimal("1000")),
    "tons": ("kg", "massa", Decimal("1000")),
    "lb": ("kg", "massa", Decimal("0.45359237")),
    "lbs": ("kg", "massa", Decimal("0.45359237")),
    # Contagem -> un
    "un": ("un", "contagem", Decimal("1")),
    "unid": ("un", "contagem", Decimal("1")),
    "und": ("un", "contagem", Decimal("1")),
    "pc": ("un", "contagem", Decimal("1")),
    "pcs": ("un", "contagem", Decimal("1")),
    "piece": ("un", "contagem", Decimal("1")),
    "pieces": ("un", "contagem", Decimal("1")),
    "ea": ("un", "contagem", Decimal("1")),
    "each": ("un", "contagem", Decimal("1")),
    "unit": ("un", "contagem", Decimal("1")),
    "units": ("un", "contagem", Decimal("1")),
    "个": ("un", "contagem", Decimal("1")),
    "件": ("un", "contagem", Decimal("1")),
    "只": ("un", "contagem", Decimal("1")),
    "台": ("un", "contagem", Decimal("1")),
    "dz": ("un", "contagem", Decimal("12")),
    "dozen": ("un", "contagem", Decimal("12")),
    "打": ("un", "contagem", Decimal("12")),
    # Dimensões próprias com fator 1
    "par": ("par", "par", Decimal("1")),
    "pair": ("par", "par", Decimal("1")),
    "pairs": ("par", "par", Decimal("1")),
    "双": ("par", "par", Decimal("1")),
    "set": ("set", "set", Decimal("1")),
    "sets": ("set", "set", Decimal("1")),
    "kit": ("set", "set", Decimal("1")),
    "kits": ("set", "set", Decimal("1")),
    "套": ("set", "set", Decimal("1")),
    "roll": ("rolo", "rolo", Decimal("1")),
    "rolls": ("rolo", "rolo", Decimal("1")),
    "rolo": ("rolo", "rolo", Decimal("1")),
    "rolos": ("rolo", "rolo", Decimal("1")),
    "卷": ("rolo", "rolo", Decimal("1")),
    "box": ("caixa", "caixa", Decimal("1")),
    "boxes": ("caixa", "caixa", Decimal("1")),
    "caixa": ("caixa", "caixa", Decimal("1")),
    "caixas": ("caixa", "caixa", Decimal("1")),
    "ctn": ("caixa", "caixa", Decimal("1")),
    "ctns": ("caixa", "caixa", Decimal("1")),
    "carton": ("caixa", "caixa", Decimal("1")),
    "cartons": ("caixa", "caixa", Decimal("1")),
    "箱": ("caixa", "caixa", Decimal("1")),
}

KNOWN_UNIT_TOKENS = frozenset(_UNIT_SPECS.keys())


def _clean_unit(unidade: str) -> str:
    return unidade.strip().lower().rstrip(".")


def fator_unidade(unidade: str) -> Decimal:
    """Return conversion factor to base unit (1 for unknown units)."""
    spec = _UNIT_SPECS.get(_clean_unit(unidade))
    return spec[2] if spec else Decimal("1")


def normalizar_unidade(qtd: Decimal, unidade: str) -> tuple[Decimal, str, str]:
    """Convert quantity and unit into (qtd_base, unidade_base, dimensao)."""
    cleaned = _clean_unit(unidade)
    spec = _UNIT_SPECS.get(cleaned)
    if spec is None:
        return qtd, (unidade.strip() or "un"), "desconhecida"
    unidade_base, dimensao, fator = spec
    return qtd * fator, unidade_base, dimensao


def mesma_dimensao(a: str, b: str) -> bool:
    """Return True if units a and b belong to the same known dimension (or match literally)."""
    spec_a = _UNIT_SPECS.get(_clean_unit(a))
    spec_b = _UNIT_SPECS.get(_clean_unit(b))
    if spec_a and spec_b:
        return spec_a[1] == spec_b[1]
    if not spec_a and not spec_b:
        return _clean_unit(a) == _clean_unit(b)
    return False
