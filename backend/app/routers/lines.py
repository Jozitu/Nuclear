"""Normalized line manual review and adjustment routes."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.db import get_connection
from app.models import LinhaNormalizada, LinhaUpdate
from app.repository import row_to_linha, row_to_proposta
from app.routers.projects import fetch_project_or_404
from app.services.pipeline import recalcular_proposta

router = APIRouter(prefix="/projects/{project_id}/lines", tags=["lines"])


@router.patch("/{linha_id}", response_model=LinhaNormalizada)
def update_line(project_id: str, linha_id: str, payload: LinhaUpdate) -> LinhaNormalizada:
    """Manually update line matching or extracted attributes and recalculate proposal."""
    with get_connection() as conn:
        projeto = fetch_project_or_404(conn, project_id)
        line_row = conn.execute(
            "SELECT * FROM linhas_normalizadas WHERE id = ? AND projeto_id = ?",
            (linha_id, project_id),
        ).fetchone()
        if line_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Linha '{linha_id}' não encontrada no projeto '{project_id}'.",
            )

        updates: dict[str, object] = {}
        if "item_requisitado_id" in payload.model_fields_set:
            item_id = payload.item_requisitado_id
            if item_id is not None:
                item_exists = conn.execute(
                    "SELECT id FROM itens_requisitados WHERE id = ? AND projeto_id = ?",
                    (item_id, project_id),
                ).fetchone()
                if item_exists is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Item '{item_id}' não encontrado no projeto '{project_id}'.",
                    )
            updates["item_requisitado_id"] = item_id
            updates["pareamento_manual"] = 1
            updates["confianca_pareamento"] = 1.0
            updates["revisao_necessaria"] = 0

        for field in (
            "ncm",
            "quantidade_original",
            "unidade_original",
            "preco_unitario_original",
            "descricao_original",
        ):
            if field in payload.model_fields_set:
                val = getattr(payload, field)
                if val is not None or field == "ncm":
                    updates[field] = val

        if updates:
            assignments = ", ".join(f"{col} = ?" for col in updates)
            conn.execute(
                f"UPDATE linhas_normalizadas SET {assignments} WHERE id = ?",
                (*updates.values(), linha_id),
            )
            prop_row = conn.execute(
                "SELECT * FROM propostas_brutas WHERE id = ?",
                (line_row["proposta_id"],),
            ).fetchone()
            if prop_row is not None:
                recalcular_proposta(conn, projeto, row_to_proposta(prop_row))

        updated_row = conn.execute(
            "SELECT * FROM linhas_normalizadas WHERE id = ?",
            (linha_id,),
        ).fetchone()
    return row_to_linha(updated_row)
