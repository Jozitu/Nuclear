"""Tests for largest-remainder proportional allocation."""

from decimal import Decimal

from app.services.allocation import ratear_por_valor


def test_ratear_por_valor_soma_exata() -> None:
    res = ratear_por_valor(Decimal("100.00"), [Decimal("1"), Decimal("1"), Decimal("1")])
    assert sum(res) == Decimal("100.00")
    assert sorted(res) == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]


def test_ratear_por_valor_pesos_zerados_e_vazio() -> None:
    assert ratear_por_valor(Decimal("50.00"), []) == []
    res = ratear_por_valor(Decimal("10.00"), [Decimal("0"), Decimal("0")])
    assert res == [Decimal("5.00"), Decimal("5.00")]
