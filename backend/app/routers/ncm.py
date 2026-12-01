"""NCM import tax rates management routes."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status

from app.db import get_connection
from app.models import NcmAliquota, NcmAliquotaUpsert
from app.repository import row_to_ncm
from app.services.pipeline import recalcular_projeto
from app.services.taxes import normalizar_ncm

router = APIRouter(prefix="/ncm", tags=["ncm"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_valid_ncm(codigo: str) -> str:
    norm = normalizar_ncm(codigo)
    if norm is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"NCM inválido: '{codigo}'. Informe exatamente 8 dígitos.",
        )
    return norm


@router.get("", response_model=list[NcmAliquota])
def list_ncm() -> list[NcmAliquota]:
    """List all registered NCM tax rates."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM ncm_aliquotas ORDER BY codigo ASC"
        ).fetchall()
    return [row_to_ncm(r) for r in rows]


@router.get("/{codigo}", response_model=NcmAliquota)
def get_ncm(codigo: str) -> NcmAliquota:
    """Fetch tax rates for an 8-digit NCM code."""
    norm = _require_valid_ncm(codigo)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM ncm_aliquotas WHERE codigo = ?",
            (norm,),
        ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"NCM '{norm}' não cadastrado.",
        )
    return row_to_ncm(row)


@router.put("/{codigo}", response_model=NcmAliquota)
def upsert_ncm(codigo: str, payload: NcmAliquotaUpsert) -> NcmAliquota:
    """Create or update NCM tax rates and recalculate projects."""
    norm = _require_valid_ncm(codigo)
    updated_at = _now_iso()

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO ncm_aliquotas (codigo, descricao, ii, ipi, pis, cofins, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(codigo) DO UPDATE SET
                descricao = excluded.descricao,
                ii = excluded.ii,
                ipi = excluded.ipi,
                pis = excluded.pis,
                cofins = excluded.cofins,
                updated_at = excluded.updated_at
            """,
            (
                norm,
                payload.descricao,
                payload.ii,
                payload.ipi,
                payload.pis,
                payload.cofins,
                updated_at,
            ),
        )
        project_rows = conn.execute("SELECT id FROM cotacao_projetos").fetchall()
        for proj in project_rows:
            recalcular_projeto(conn, proj["id"])

        row = conn.execute(
            "SELECT * FROM ncm_aliquotas WHERE codigo = ?",
            (norm,),
        ).fetchone()
    return row_to_ncm(row)
