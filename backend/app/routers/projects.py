"""Project CRUD and recalculation routes."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response, status

from app.db import get_connection
from app.models import CotacaoProjeto, CotacaoProjetoCreate, CotacaoProjetoUpdate
from app.repository import row_to_projeto
from app.services.pipeline import recalcular_projeto
from app.storage import remover_upload

router = APIRouter(prefix="/projects", tags=["projects"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def fetch_project_or_404(conn: sqlite3.Connection, project_id: str) -> CotacaoProjeto:
    """Fetch a project by ID or raise HTTP 404."""
    row = conn.execute(
        "SELECT * FROM cotacao_projetos WHERE id = ?",
        (project_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Projeto '{project_id}' não encontrado.",
        )
    return row_to_projeto(row)


@router.post("", response_model=CotacaoProjeto, status_code=status.HTTP_201_CREATED)
def create_project(payload: CotacaoProjetoCreate) -> CotacaoProjeto:
    """Create a new RFQ quotation project."""
    project_id = uuid4().hex
    created_at = _now_iso()
    uf = payload.uf_destino.upper()

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO cotacao_projetos (
                id, nome, moeda_alvo, uf_destino, taxa_cambio_usd_brl, modal, status, created_at,
                taxa_cambio_eur_brl, taxa_cambio_cny_brl, seguro_pct_padrao, despesas_aduaneiras_brl
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project_id,
                payload.nome.strip(),
                payload.moeda_alvo,
                uf,
                payload.taxa_cambio_usd_brl,
                payload.modal,
                "rascunho",
                created_at,
                payload.taxa_cambio_eur_brl,
                payload.taxa_cambio_cny_brl,
                payload.seguro_pct_padrao,
                payload.despesas_aduaneiras_brl,
            ),
        )
        return fetch_project_or_404(conn, project_id)


@router.get("", response_model=list[CotacaoProjeto])
def list_projects() -> list[CotacaoProjeto]:
    """List RFQ quotation projects ordered by creation timestamp descending."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM cotacao_projetos ORDER BY created_at DESC"
        ).fetchall()
    return [row_to_projeto(r) for r in rows]


@router.get("/{project_id}", response_model=CotacaoProjeto)
def get_project(project_id: str) -> CotacaoProjeto:
    """Fetch a single RFQ quotation project by ID."""
    with get_connection() as conn:
        return fetch_project_or_404(conn, project_id)


@router.patch("/{project_id}", response_model=CotacaoProjeto)
def update_project(project_id: str, payload: CotacaoProjetoUpdate) -> CotacaoProjeto:
    """Update project parameters and recalculate all proposals."""
    updates: dict[str, object] = {}
    for field in payload.model_fields_set:
        val = getattr(payload, field)
        if val is None:
            continue
        if field == "nome":
            val = str(val).strip()
        elif field == "uf_destino":
            val = str(val).upper()
        updates[field] = val

    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        if updates:
            assignments = ", ".join(f"{col} = ?" for col in updates)
            conn.execute(
                f"UPDATE cotacao_projetos SET {assignments} WHERE id = ?",
                (*updates.values(), project_id),
            )
            recalcular_projeto(conn, project_id)
        return fetch_project_or_404(conn, project_id)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str) -> Response:
    """Delete a project and any stored quotation files."""
    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        paths = conn.execute(
            "SELECT arquivo_path FROM propostas_brutas WHERE projeto_id = ?",
            (project_id,),
        ).fetchall()
        for row in paths:
            remover_upload(row["arquivo_path"])
        conn.execute("DELETE FROM cotacao_projetos WHERE id = ?", (project_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
