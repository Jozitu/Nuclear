"""Deterministic parsing helpers for numbers, currencies, and Incoterms."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

VALID_CURRENCIES = frozenset({"BRL", "USD", "EUR", "CNY"})
VALID_INCOTERMS = frozenset({"EXW", "FCA", "FOB", "CFR", "CPT", "CIF", "CIP", "DAP", "DDP"})

_CURRENCY_ALIASES = {
    "BRL": "BRL",
    "R$": "BRL",
    "USD": "USD",
    "US$": "USD",
    "$": "USD",
    "CNY": "CNY",
    "RMB": "CNY",
    "¥": "CNY",
    "元": "CNY",
    "EUR": "EUR",
    "€": "EUR",
}

_INCOTERM_RE = re.compile(r"\b(EXW|FCA|FOB|CFR|CPT|CIF|CIP|DAP|DDP)\b", re.IGNORECASE)
_NUMBER_TOKEN_RE = re.compile(r"-?\d[\d.,]*")
_THOUSANDS_COMMA_RE = re.compile(r"^-?\d{1,3}(?:,\d{3})+$")


def parse_decimal(value: str | int | float | Decimal | None) -> Decimal | None:
    """Parse international numeric formats (BR/US) into Decimal, or return None."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))

    cleaned = str(value).replace("\xa0", " ").strip()
    if not cleaned:
        return None

    for token in ("R$", "US$", "USD", "BRL", "EUR", "CNY", "RMB", "$", "€", "¥", "元"):
        cleaned = cleaned.replace(token, " ")
    cleaned = cleaned.strip()

    match = _NUMBER_TOKEN_RE.search(cleaned)
    if not match:
        return None

    raw_num = match.group(0).rstrip(".,")
    if not raw_num or raw_num == "-":
        return None

    has_comma = "," in raw_num
    has_dot = "." in raw_num

    if has_comma and has_dot:
        if raw_num.rfind(",") > raw_num.rfind("."):
            normalized = raw_num.replace(".", "").replace(",", ".")
        else:
            normalized = raw_num.replace(",", "")
    elif has_comma:
        if raw_num.count(",") > 1 or _THOUSANDS_COMMA_RE.match(raw_num):
            normalized = raw_num.replace(",", "")
        else:
            normalized = raw_num.replace(",", ".")
    elif has_dot:
        if raw_num.count(".") > 1:
            normalized = raw_num.replace(".", "")
        else:
            normalized = raw_num
    else:
        normalized = raw_num

    try:
        return Decimal(normalized)
    except InvalidOperation:
        return None


def detect_currency(text: str | None) -> str | None:
    """Detect currency code from free text, checking R$ before $."""
    if not text:
        return None

    upper = text.upper()
    if "R$" in upper or re.search(r"\bBRL\b", upper):
        return "BRL"
    if "US$" in upper or re.search(r"\bUSD\b", upper):
        return "USD"
    if re.search(r"\b(?:RMB|CNY)\b", upper) or "¥" in text or "元" in text:
        return "CNY"
    if re.search(r"\bEUR\b", upper) or "€" in text:
        return "EUR"
    if "$" in text:
        return "USD"
    return None


def normalize_currency(value: str) -> str:
    """Normalize currency symbols/aliases to ISO code or raise ValueError."""
    key = value.strip().upper()
    if key in _CURRENCY_ALIASES:
        return _CURRENCY_ALIASES[key]
    if key in VALID_CURRENCIES:
        return key
    raise ValueError(f"Moeda não suportada: '{value}'. Use BRL, USD, EUR ou CNY.")


def normalize_incoterm(value: str) -> str:
    """Normalize Incoterm string or raise ValueError."""
    key = value.strip().upper()
    if key in VALID_INCOTERMS:
        return key
    raise ValueError(
        f"Incoterm não suportado: '{value}'. Use {', '.join(sorted(VALID_INCOTERMS))}."
    )


def detect_incoterm(text: str | None) -> str | None:
    """Return the first Incoterm found in text, uppercased, or None."""
    if not text:
        return None
    match = _INCOTERM_RE.search(text)
    return match.group(1).upper() if match else None


def format_decimal_plain(value: Decimal) -> str:
    """Format Decimal without scientific notation or trailing fractional zeros."""
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"
