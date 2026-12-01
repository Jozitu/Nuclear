"""SQLite row-to-schema mapping helpers."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from app.models import (
    CotacaoProjeto,
    ItemRequisitado,
    LinhaNormalizada,
    NcmAliquota,
    PropostaBruta,
)


def _parse_json_list(raw: Any) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x) for x in raw]
    try:
        loaded = json.loads(raw)
        return [str(x) for x in loaded] if isinstance(loaded, list) else []
    except (ValueError, TypeError):
        return []


def row_to_projeto(row: sqlite3.Row) -> CotacaoProjeto:
    """Convert a SQLite row into CotacaoProjeto with migration defaults."""
    data = dict(row)
    if data.get("taxa_cambio_eur_brl") is None:
        data["taxa_cambio_eur_brl"] = 6.0
    if data.get("taxa_cambio_cny_brl") is None:
        data["taxa_cambio_cny_brl"] = 0.77
    if data.get("seguro_pct_padrao") is None:
        data["seguro_pct_padrao"] = 0.005
    if data.get("despesas_aduaneiras_brl") is None:
        data["despesas_aduaneiras_brl"] = 0.0
    return CotacaoProjeto.model_validate(data)


def row_to_item(row: sqlite3.Row) -> ItemRequisitado:
    """Convert a SQLite row into ItemRequisitado."""
    return ItemRequisitado.model_validate(dict(row))


def row_to_proposta(row: sqlite3.Row) -> PropostaBruta:
    """Convert a SQLite row into PropostaBruta, decoding JSON avisos."""
    data = dict(row)
    data.pop("arquivo_path", None)
    data["avisos"] = _parse_json_list(data.get("avisos"))
    if data.get("desconto_global_pct") is None:
        data["desconto_global_pct"] = 0.0
    return PropostaBruta.model_validate(data)


def row_to_linha(row: sqlite3.Row) -> LinhaNormalizada:
    """Convert a SQLite row into LinhaNormalizada, decoding JSON alertas and booleans."""
    data = dict(row)
    alertas = _parse_json_list(data.get("alertas"))
    data["alertas"] = alertas
    if not data.get("alerta_divergencia") and alertas:
        data["alerta_divergencia"] = "; ".join(alertas)
    for bool_field in ("revisao_necessaria", "pareamento_manual", "aliquotas_estimadas"):
        data[bool_field] = bool(data.get(bool_field) or 0)
    for float_field in (
        "valor_aduaneiro_brl",
        "ii_brl",
        "ipi_brl",
        "pis_cofins_brl",
        "icms_brl",
        "despesas_brl",
        "afrmm_brl",
        "custos_origem_brl",
    ):
        if data.get(float_field) is None:
            data[float_field] = 0.0
    return LinhaNormalizada.model_validate(data)


def row_to_ncm(row: sqlite3.Row) -> NcmAliquota:
    """Convert a SQLite row into NcmAliquota."""
    return NcmAliquota.model_validate(dict(row))
