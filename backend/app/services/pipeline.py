"""End-to-end quote extraction, SKU matching, and deterministic normalization pipeline."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from app.extraction import get_extractor
from app.models import CotacaoProjeto, ItemRequisitado, PropostaBruta
from app.repository import row_to_item, row_to_linha, row_to_projeto, row_to_proposta
from app.services.allocation import ratear_por_valor
from app.services.fx import converter_para_brl, taxa_para_brl
from app.services.incoterms import ajustar_por_incoterm
from app.services.landed_cost import calcular_landed_cost
from app.services.matching import parear
from app.services.parsing import format_decimal_plain, normalize_currency, normalize_incoterm
from app.services.taxes import calcular_afrmm, resolver_aliquotas
from app.services.units import fator_unidade, mesma_dimensao, normalizar_unidade
from app.storage import ler_upload

CENT = Decimal("0.01")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _safe_currency(raw: str | None, fallback: str) -> str:
    if not raw:
        return fallback
    try:
        return normalize_currency(raw)
    except ValueError:
        return fallback


def _safe_incoterm(raw: str | None, fallback: str) -> str:
    if not raw:
        return fallback
    try:
        return normalize_incoterm(raw)
    except ValueError:
        return fallback


def _load_itens(conn: sqlite3.Connection, projeto_id: str) -> list[ItemRequisitado]:
    rows = conn.execute(
        "SELECT * FROM itens_requisitados WHERE projeto_id = ? ORDER BY created_at ASC",
        (projeto_id,),
    ).fetchall()
    return [row_to_item(r) for r in rows]


def processar_proposta(
    conn: sqlite3.Connection,
    projeto_id: str,
    proposta_id: str,
) -> tuple[int, list[str]]:
    """Run extraction, SKU matching, and deterministic normalization for one proposal."""
    proj_row = conn.execute(
        "SELECT * FROM cotacao_projetos WHERE id = ?",
        (projeto_id,),
    ).fetchone()
    prop_row = conn.execute(
        "SELECT * FROM propostas_brutas WHERE id = ? AND projeto_id = ?",
        (proposta_id, projeto_id),
    ).fetchone()
    if proj_row is None or prop_row is None:
        return 0, []

    projeto = row_to_projeto(proj_row)
    proposta = row_to_proposta(prop_row)
    arquivo_path = prop_row["arquivo_path"]
    raw_bytes = ler_upload(arquivo_path) if arquivo_path else None

    result = get_extractor().extract(
        origem_tipo=proposta.origem_tipo,
        data=raw_bytes,
        text=prop_row["conteudo_bruto"],
        filename=proposta.nome_arquivo,
    )

    conn.execute("DELETE FROM linhas_normalizadas WHERE proposta_id = ?", (proposta_id,))

    if result.erro:
        conn.execute(
            """
            UPDATE propostas_brutas
               SET status_extracao = 'erro',
                   erro_extracao = ?,
                   avisos = ?
             WHERE id = ?
            """,
            (result.erro, json.dumps(result.avisos, ensure_ascii=False), proposta_id),
        )
        return 0, result.avisos

    itens = _load_itens(conn, projeto_id)
    created_at = _now_iso()

    for line in result.linhas:
        item_id, confianca, revisao = parear(line, itens)
        moeda_linha = _safe_currency(
            line.moeda or result.moeda_detectada, proposta.moeda_original
        )
        incoterm_linha = _safe_incoterm(
            line.incoterm or result.incoterm_detectado, proposta.incoterm
        )
        qtd_orig = float(line.quantidade) if line.quantidade is not None else None
        if qtd_orig is None or qtd_orig <= 0:
            revisao = True

        conn.execute(
            """
            INSERT INTO linhas_normalizadas (
                id, projeto_id, proposta_id, item_requisitado_id,
                fornecedor, descricao_original, part_number, ncm,
                quantidade, unidade_normalizada, preco_unitario_original,
                moeda_original, incoterm_original,
                frete_rateado_brl, seguro_rateado_brl, tributos_brl,
                custo_unitario_landed_brl, custo_total_landed_brl,
                confianca_pareamento, alerta_divergencia, origem_referencia,
                created_at, quantidade_original, unidade_original,
                origem_trecho, revisao_necessaria, pareamento_manual,
                aliquotas_estimadas, alertas
            ) VALUES (
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?,
                ?, ?,
                0.0, 0.0, 0.0,
                0.0, 0.0,
                ?, NULL, ?,
                ?, ?, ?,
                ?, ?, 0,
                0, '[]'
            )
            """,
            (
                uuid4().hex,
                projeto_id,
                proposta_id,
                item_id,
                proposta.fornecedor,
                line.descricao,
                line.part_number,
                line.ncm,
                qtd_orig if qtd_orig and qtd_orig > 0 else 1.0,
                line.unidade or "un",
                float(line.preco_unitario),
                moeda_linha,
                incoterm_linha,
                confianca,
                line.origem_referencia or f"{proposta.origem_tipo}:l1",
                created_at,
                qtd_orig,
                line.unidade or "un",
                line.origem_trecho,
                1 if revisao else 0,
            ),
        )

    conn.execute(
        """
        UPDATE propostas_brutas
           SET status_extracao = 'extraida',
               erro_extracao = NULL,
               avisos = ?
         WHERE id = ?
        """,
        (json.dumps(result.avisos, ensure_ascii=False), proposta_id),
    )

    recalcular_proposta(conn, projeto, proposta)
    return len(result.linhas), result.avisos


def recalcular_proposta(
    conn: sqlite3.Connection,
    projeto: CotacaoProjeto,
    proposta: PropostaBruta,
) -> None:
    """Deterministically recalculate Landed Cost for all lines of a proposal."""
    rows = conn.execute(
        "SELECT * FROM linhas_normalizadas WHERE proposta_id = ? ORDER BY created_at ASC, id ASC",
        (proposta.id,),
    ).fetchall()
    if not rows:
        return

    itens_by_id = {item.id: item for item in _load_itens(conn, projeto.id)}
    linhas = [row_to_linha(r) for r in rows]

    item_counts = Counter(
        l.item_requisitado_id for l in linhas if l.item_requisitado_id is not None
    )

    projeto_taxas = {
        "USD": Decimal(str(projeto.taxa_cambio_usd_brl)),
        "EUR": Decimal(str(projeto.taxa_cambio_eur_brl)),
        "CNY": Decimal(str(projeto.taxa_cambio_cny_brl)),
    }

    prepared: list[dict] = []
    for linha in linhas:
        line_alertas: list[str] = []
        revisao = linha.revisao_necessaria

        if linha.quantidade_original is None or linha.quantidade_original <= 0:
            qtd_orig = Decimal("1")
            revisao = True
            line_alertas.append("quantidade não informada — usando 1 unidade")
        else:
            qtd_orig = Decimal(str(linha.quantidade_original))

        unit_orig = linha.unidade_original or linha.unidade_normalizada or "un"
        qtd_ofertada_base, unit_ofertada_base, _ = normalizar_unidade(qtd_orig, unit_orig)
        fator = fator_unidade(unit_orig)

        desconto_pct = Decimal(str(proposta.desconto_global_pct or 0.0))
        preco_orig = Decimal(str(linha.preco_unitario_original))
        preco_unit_base = (preco_orig * (Decimal("1") - desconto_pct)) / fator

        item = itens_by_id.get(linha.item_requisitado_id) if linha.item_requisitado_id else None
        if item is not None:
            if item_counts[item.id] > 1:
                line_alertas.append("item pareado mais de uma vez nesta proposta")
            qtd_item_base, unit_item_base, _ = normalizar_unidade(
                Decimal(str(item.quantidade)), item.unidade
            )
            if mesma_dimensao(unit_orig, item.unidade):
                qtd_comparavel = qtd_item_base
                unidade_norm = unit_item_base
                if qtd_ofertada_base != qtd_item_base:
                    line_alertas.append(
                        f"quantidade ofertada ({format_decimal_plain(qtd_ofertada_base)} {unit_ofertada_base}) "
                        f"diverge da requisitada ({format_decimal_plain(qtd_item_base)} {unit_item_base})"
                    )
            else:
                qtd_comparavel = qtd_ofertada_base
                unidade_norm = unit_ofertada_base
                line_alertas.append(
                    f"unidade incompatível com item requisitado ({unit_orig} vs {item.unidade})"
                )
        else:
            qtd_comparavel = qtd_ofertada_base
            unidade_norm = unit_ofertada_base

        taxa_brl = taxa_para_brl(linha.moeda_original, projeto_taxas)
        preco_unit_brl = (preco_unit_base * taxa_brl).quantize(CENT, rounding=ROUND_HALF_UP)
        valor_mercadoria_brl = (preco_unit_base * qtd_comparavel * taxa_brl).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        prepared.append(
            {
                "linha": linha,
                "item": item,
                "qtd_comparavel": qtd_comparavel,
                "unidade_norm": unidade_norm,
                "preco_unit_base": preco_unit_base,
                "preco_unit_brl": preco_unit_brl,
                "taxa_brl": taxa_brl,
                "valor_mercadoria_brl": valor_mercadoria_brl,
                "revisao": revisao,
                "alertas": line_alertas,
            }
        )

    pesos = [p["valor_mercadoria_brl"] for p in prepared]

    frete_total_brl = (
        converter_para_brl(proposta.frete_internacional, proposta.moeda_original, projeto_taxas)
        if proposta.frete_internacional is not None
        else None
    )
    seguro_total_brl = (
        converter_para_brl(proposta.seguro, proposta.moeda_original, projeto_taxas)
        if proposta.seguro is not None
        else None
    )
    origem_total_brl = (
        converter_para_brl(proposta.custos_origem, proposta.moeda_original, projeto_taxas)
        if proposta.custos_origem is not None
        else None
    )

    fretes = (
        ratear_por_valor(frete_total_brl, pesos)
        if frete_total_brl is not None
        else [None] * len(prepared)
    )
    seguros = (
        ratear_por_valor(seguro_total_brl, pesos)
        if seguro_total_brl is not None
        else [None] * len(prepared)
    )
    origens = (
        ratear_por_valor(origem_total_brl, pesos)
        if origem_total_brl is not None
        else [None] * len(prepared)
    )

    # Cada proposta representa um cenário alternativo de compra; portanto as despesas
    # aduaneiras do projeto aplicam-se integralmente a cada proposta, rateadas pelo
    # valor da mercadoria entre as linhas dessa proposta.
    despesas_projeto = Decimal(str(projeto.despesas_aduaneiras_brl or 0.0))
    despesas_rateadas = ratear_por_valor(despesas_projeto, pesos)

    seguro_pct_padrao = Decimal(str(projeto.seguro_pct_padrao))

    for idx, entry in enumerate(prepared):
        linha = entry["linha"]
        item = entry["item"]

        ajuste = ajustar_por_incoterm(
            linha.incoterm_original,
            valor_mercadoria_brl=entry["valor_mercadoria_brl"],
            frete_brl=fretes[idx],
            seguro_brl=seguros[idx],
            custos_origem_brl=origens[idx],
            seguro_pct_padrao=seguro_pct_padrao,
        )
        afrmm_brl = calcular_afrmm(ajuste.frete_brl, projeto.modal)
        ncm_efetivo = linha.ncm or (item.ncm if item is not None else None)
        rates, aliquotas_estimadas = resolver_aliquotas(conn, ncm_efetivo, projeto.uf_destino)

        lc = calcular_landed_cost(
            preco_unitario_original=entry["preco_unit_base"],
            quantidade=entry["qtd_comparavel"],
            taxa_cambio_para_brl=entry["taxa_brl"],
            frete_rateado_brl=ajuste.frete_brl,
            seguro_rateado_brl=ajuste.seguro_brl,
            aliquotas=rates,
            despesas_aduaneiras_brl=despesas_rateadas[idx],
            afrmm_brl=afrmm_brl,
            custos_origem_brl=ajuste.custos_origem_brl,
            tributos_inclusos=ajuste.tributos_inclusos,
        )

        alertas = _dedupe(entry["alertas"] + ajuste.alertas)
        alerta_divergencia = "; ".join(alertas) if alertas else None

        conn.execute(
            """
            UPDATE linhas_normalizadas
               SET quantidade = ?,
                   unidade_normalizada = ?,
                   preco_unitario_brl = ?,
                   frete_rateado_brl = ?,
                   seguro_rateado_brl = ?,
                   tributos_brl = ?,
                   custo_unitario_landed_brl = ?,
                   custo_total_landed_brl = ?,
                   valor_aduaneiro_brl = ?,
                   ii_brl = ?,
                   ipi_brl = ?,
                   pis_cofins_brl = ?,
                   icms_brl = ?,
                   despesas_brl = ?,
                   afrmm_brl = ?,
                   custos_origem_brl = ?,
                   revisao_necessaria = ?,
                   aliquotas_estimadas = ?,
                   alertas = ?,
                   alerta_divergencia = ?
             WHERE id = ?
            """,
            (
                float(entry["qtd_comparavel"]),
                entry["unidade_norm"],
                float(entry["preco_unit_brl"]),
                float(lc.frete_rateado_brl),
                float(lc.seguro_rateado_brl),
                float(lc.tributos_brl),
                float(lc.custo_unitario_landed_brl),
                float(lc.custo_total_landed_brl),
                float(lc.valor_aduaneiro_brl),
                float(lc.ii_brl),
                float(lc.ipi_brl),
                float(lc.pis_cofins_brl),
                float(lc.icms_brl),
                float(lc.despesas_brl),
                float(lc.afrmm_brl),
                float(lc.custos_origem_brl),
                1 if entry["revisao"] else 0,
                1 if aliquotas_estimadas else 0,
                json.dumps(alertas, ensure_ascii=False),
                alerta_divergencia,
                linha.id,
            ),
        )


def recalcular_projeto(conn: sqlite3.Connection, projeto_id: str) -> None:
    """Recalculate all proposals belonging to a project."""
    proj_row = conn.execute(
        "SELECT * FROM cotacao_projetos WHERE id = ?",
        (projeto_id,),
    ).fetchone()
    if proj_row is None:
        return
    projeto = row_to_projeto(proj_row)

    prop_rows = conn.execute(
        "SELECT * FROM propostas_brutas WHERE projeto_id = ?",
        (projeto_id,),
    ).fetchall()
    for p_row in prop_rows:
        recalcular_proposta(conn, projeto, row_to_proposta(p_row))


def rematch_projeto(conn: sqlite3.Connection, projeto_id: str) -> None:
    """Re-run SKU matching for non-manual lines and recalculate the whole project."""
    itens = _load_itens(conn, projeto_id)
    rows = conn.execute(
        "SELECT * FROM linhas_normalizadas WHERE projeto_id = ? AND pareamento_manual = 0",
        (projeto_id,),
    ).fetchall()

    for row in rows:
        linha = row_to_linha(row)
        item_id, confianca, revisao = parear(linha, itens)
        if linha.quantidade_original is None or linha.quantidade_original <= 0:
            revisao = True
        conn.execute(
            """
            UPDATE linhas_normalizadas
               SET item_requisitado_id = ?,
                   confianca_pareamento = ?,
                   revisao_necessaria = ?
             WHERE id = ?
            """,
            (item_id, confianca, 1 if revisao else 0, linha.id),
        )

    recalcular_projeto(conn, projeto_id)
