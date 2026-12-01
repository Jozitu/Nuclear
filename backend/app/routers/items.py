"""Requested SKU items routes."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response, status

from app.db import get_connection
from app.models import ItemRequisitado, ItemRequisitadoCreate
from app.repository import row_to_item
from app.routers.projects import fetch_project_or_404
from app.services.pipeline import rematch_projeto

router = APIRouter(prefix="/projects/{project_id}/items", tags=["items"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("", response_model=ItemRequisitado, status_code=status.HTTP_201_CREATED)
def add_requested_item(project_id: str, payload: ItemRequisitadoCreate) -> ItemRequisitado:
    """Add a requested SKU line item to a project and rematch existing quotes."""
    item_id = uuid4().hex
    created_at = _now_iso()

    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        conn.execute(
            """
            INSERT INTO itens_requisitados (
                id, projeto_id, codigo_sku, descricao, part_number, ncm, quantidade, unidade, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item_id,
                project_id,
                payload.codigo_sku.strip(),
                payload.descricao.strip(),
                payload.part_number,
                payload.ncm,
                payload.quantidade,
                payload.unidade.strip(),
                created_at,
            ),
        )
        rematch_projeto(conn, project_id)
        row = conn.execute(
            "SELECT * FROM itens_requisitados WHERE id = ?",
            (item_id,),
        ).fetchone()
    return row_to_item(row)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_requested_item(project_id: str, item_id: str) -> Response:
    """Delete a requested SKU item and rematch remaining lines."""
    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        existing = conn.execute(
            "SELECT id FROM itens_requisitados WHERE id = ? AND projeto_id = ?",
            (item_id, project_id),
        ).fetchone()
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Item '{item_id}' não encontrado no projeto '{project_id}'.",
            )
        conn.execute("DELETE FROM itens_requisitados WHERE id = ?", (item_id,))
        rematch_projeto(conn, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
