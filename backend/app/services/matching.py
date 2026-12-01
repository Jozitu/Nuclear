"""Deterministic SKU entity resolution (PN, SKU substring, and text similarity)."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any, Sequence

LIMIAR_ATRIBUICAO = 0.45
LIMIAR_REVISAO = 0.75


def normalizar_texto(value: str | None) -> str:
    """Lowercase, remove accents, and replace non-alphanumeric characters with spaces."""
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value.lower())
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def normalizar_pn(value: str | None) -> str:
    """Keep uppercase alphanumeric characters only for Part Number / SKU comparisons."""
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^A-Za-z0-9]", "", stripped).upper()


def _tokens_relevantes(text_norm: str) -> set[str]:
    return {tok for tok in text_norm.split() if len(tok) >= 2}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def _attr(obj: Any, *names: str) -> str:
    for name in names:
        val = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        if val is not None and str(val).strip():
            return str(val).strip()
    return ""


def parear(linha: Any, itens: Sequence[Any]) -> tuple[str | None, float, bool]:
    """Match an extracted/normalized line against requested items.

    Returns (item_id_or_none, confianca, revisao_necessaria).
    """
    if not itens:
        return None, 0.0, True

    linha_pn = normalizar_pn(_attr(linha, "part_number"))
    linha_desc = _attr(linha, "descricao", "descricao_original")
    linha_desc_norm = normalizar_texto(linha_desc)
    linha_desc_compact = normalizar_pn(linha_desc)
    linha_tokens = _tokens_relevantes(linha_desc_norm)

    best_id: str | None = None
    best_score = 0.0

    for item in itens:
        item_id = _attr(item, "id")
        item_pn = normalizar_pn(_attr(item, "part_number"))
        item_sku = normalizar_pn(_attr(item, "codigo_sku"))
        item_desc_norm = normalizar_texto(_attr(item, "descricao"))

        if linha_pn and (
            (item_pn and linha_pn == item_pn) or (item_sku and linha_pn == item_sku)
        ):
            return item_id, 1.0, False

        score = 0.0
        if (item_pn and len(item_pn) >= 3 and item_pn in linha_desc_compact) or (
            item_sku and len(item_sku) >= 3 and item_sku in linha_desc_compact
        ):
            score = 0.95
        else:
            seq_ratio = SequenceMatcher(None, linha_desc_norm, item_desc_norm).ratio()
            jac = _jaccard(linha_tokens, _tokens_relevantes(item_desc_norm))
            score = 0.6 * seq_ratio + 0.4 * jac

        if score > best_score:
            best_score = score
            best_id = item_id

    confianca = round(max(0.0, min(1.0, best_score)), 4)
    assigned_id = best_id if confianca >= LIMIAR_ATRIBUICAO else None
    revisao = confianca < LIMIAR_REVISAO
    return assigned_id, confianca, revisao
