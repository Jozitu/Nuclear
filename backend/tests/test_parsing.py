"""Tests for international number, currency, and Incoterm parsing."""

from decimal import Decimal

import pytest

from app.services.parsing import (
    detect_currency,
    detect_incoterm,
    normalize_currency,
    normalize_incoterm,
    parse_decimal,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0.425", Decimal("0.425")),
        ("1,234.56", Decimal("1234.56")),
        ("1.234,56", Decimal("1234.56")),
        ("1,234", Decimal("1234")),
        ("10,50", Decimal("10.50")),
        ("1.234.567", Decimal("1234567")),
        ("1,234,567", Decimal("1234567")),
        ("R$\xa010,50", Decimal("10.50")),
        ("USD 2,500.00", Decimal("2500.00")),
        ("¥3.5", Decimal("3.5")),
        ("", None),
        ("N/A", None),
        (None, None),
    ],
)
def test_parse_decimal(raw, expected) -> None:
    assert parse_decimal(raw) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("R$ 10,50", "BRL"),
        ("Total em BRL", "BRL"),
        ("US$ 120.00", "USD"),
        ("$0.42/m", "USD"),
        ("Price in RMB", "CNY"),
        ("¥3.50/pc", "CNY"),
        ("150元", "CNY"),
        ("€ 45,00", "EUR"),
        ("sem moeda", None),
    ],
)
def test_detect_currency(text, expected) -> None:
    assert detect_currency(text) == expected


def test_normalize_currency_and_incoterm() -> None:
    assert normalize_currency("rmb") == "CNY"
    assert normalize_currency("us$") == "USD"
    assert normalize_incoterm("cip") == "CIP"

    with pytest.raises(ValueError):
        normalize_currency("GBP")
    with pytest.raises(ValueError):
        normalize_incoterm("XYZ")


def test_detect_incoterm() -> None:
    assert detect_incoterm("FOB Shenzhen Price (USD)") == "FOB"
    assert detect_incoterm("Quote dap Sao Paulo") == "DAP"
    assert detect_incoterm("sem termo") is None
