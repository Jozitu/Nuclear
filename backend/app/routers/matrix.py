"""Comparative Landed Cost matrix route."""

from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter

from app.db import get_connection
from app.models import (
    IncotermCode,
    LinhaNormalizada,
    ProjectMatrixResponse,
    ResumoFornecedor,
    ResumoItem,
)
from app.repository import row_to_item, row_to_linha, row_to_proposta
from app.routers.projects import fetch_project_or_404

router = APIRouter(prefix="/projects/{project_id}/matrix", tags=["matrix"])


@router.get("", response_model=ProjectMatrixResponse)
def get_project_matrix(project_id: str) -> ProjectMatrixResponse:
    """Return project overview, items, quotes, normalized lines, and comparative summaries."""
    with get_connection() as conn:
        projeto = fetch_project_or_404(conn, project_id)
        itens = [
            row_to_item(r)
            for r in conn.execute(
                "SELECT * FROM itens_requisitados WHERE projeto_id = ? ORDER BY created_at ASC",
                (project_id,),
            ).fetchall()
        ]
        propostas = [
            row_to_proposta(r)
            for r in conn.execute(
                "SELECT * FROM propostas_brutas WHERE projeto_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        ]
        linhas = [
            row_to_linha(r)
            for r in conn.execute(
                "SELECT * FROM linhas_normalizadas WHERE projeto_id = ? ORDER BY custo_total_landed_brl ASC",
                (project_id,),
            ).fetchall()
        ]

    fornecedores_nomes = list(
        dict.fromkeys([p.fornecedor for p in propostas] + [l.fornecedor for l in linhas])
    )
    linhas_por_item: dict[str, list[LinhaNormalizada]] = defaultdict(list)
    sem_par = 0
    for linha in linhas:
        if linha.item_requisitado_id:
            linhas_por_item[linha.item_requisitado_id].append(linha)
        else:
            sem_par += 1

    resumo: list[ResumoItem] = []
    totais_fornecedor: dict[str, float] = {f: 0.0 for f in fornecedores_nomes}
    itens_cobertos: dict[str, int] = {f: 0 for f in fornecedores_nomes}
    incoterm_divergente_count = 0

    for item in itens:
        item_linhas = linhas_por_item.get(item.id, [])
        incoterms: list[IncotermCode] = list(
            dict.fromkeys(l.incoterm_original for l in item_linhas)
        )
        alerta_incoterm = len(incoterms) > 1
        if alerta_incoterm:
            incoterm_divergente_count += 1

        best_by_supplier: dict[str, LinhaNormalizada] = {}
        for l in item_linhas:
            cur = best_by_supplier.get(l.fornecedor)
            if cur is None or l.custo_total_landed_brl < cur.custo_total_landed_brl:
                best_by_supplier[l.fornecedor] = l

        for fornecedor_nome, best_line in best_by_supplier.items():
            totais_fornecedor[fornecedor_nome] = round(
                totais_fornecedor.get(fornecedor_nome, 0.0) + best_line.custo_total_landed_brl,
                2,
            )
            itens_cobertos[fornecedor_nome] = itens_cobertos.get(fornecedor_nome, 0) + 1

        melhor = (
            min(item_linhas, key=lambda l: l.custo_total_landed_brl)
            if item_linhas
            else None
        )
        resumo.append(
            ResumoItem(
                item_id=item.id,
                melhor_linha_id=melhor.id if melhor else None,
                melhor_fornecedor=melhor.fornecedor if melhor else None,
                menor_custo_total_brl=melhor.custo_total_landed_brl if melhor else None,
                fornecedores_cotados=len(best_by_supplier),
                incoterms=incoterms,
                alerta_incoterm=alerta_incoterm,
            )
        )

    revisao_por_fornecedor: dict[str, int] = defaultdict(int)
    for l in linhas:
        if l.revisao_necessaria:
            revisao_por_fornecedor[l.fornecedor] += 1

    fornecedores_resumo = [
        ResumoFornecedor(
            fornecedor=f,
            total_brl=totais_fornecedor.get(f, 0.0),
            itens_cobertos=itens_cobertos.get(f, 0),
            linhas_revisao=revisao_por_fornecedor.get(f, 0),
        )
        for f in fornecedores_nomes
    ]

    alertas: list[str] = []
    if incoterm_divergente_count:
        alertas.append(
            f"{incoterm_divergente_count} item(ns) com Incoterms divergentes entre fornecedores."
        )
    propostas_erro = [p.fornecedor for p in propostas if p.status_extracao == "erro"]
    if propostas_erro:
        alertas.append(
            f"Erro de extração em {len(propostas_erro)} proposta(s): {', '.join(propostas_erro)}."
        )
    if sem_par:
        alertas.append(f"{sem_par} linha(s) sem item requisitado pareado.")

    return ProjectMatrixResponse(
        projeto=projeto,
        itens=itens,
        propostas=propostas,
        linhas=linhas,
        resumo=resumo,
        fornecedores=fornecedores_resumo,
        alertas=alertas,
    )
