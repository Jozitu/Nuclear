"""Supplier quotation upload, detail, reprocess, and delete routes."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile, status

from app.config import MAX_UPLOAD_BYTES
from app.db import get_connection
from app.models import OrigemTipo, PropostaDetalhe, QuoteUploadResponse
from app.repository import row_to_linha, row_to_proposta
from app.routers.projects import fetch_project_or_404
from app.services.parsing import normalize_currency, normalize_incoterm
from app.services.pipeline import processar_proposta
from app.storage import remover_upload, salvar_upload

router = APIRouter(prefix="/projects/{project_id}/quotes", tags=["quotes"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _detect_origem_tipo(filename: str | None) -> tuple[OrigemTipo, str]:
    if not filename:
        return "texto", ""
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return "pdf", ".pdf"
    if suffix in {".xlsx", ".xls"}:
        return "xlsx", suffix
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Formato não suportado. Envie arquivo .pdf, .xlsx/.xls ou texto bruto.",
    )


def _fetch_proposta_row_or_404(conn, project_id: str, proposta_id: str):
    row = conn.execute(
        "SELECT * FROM propostas_brutas WHERE id = ? AND projeto_id = ?",
        (proposta_id, project_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposta '{proposta_id}' não encontrada no projeto '{project_id}'.",
        )
    return row


def _build_upload_response(conn, project_id: str, proposta_id: str) -> QuoteUploadResponse:
    prop_row = _fetch_proposta_row_or_404(conn, project_id, proposta_id)
    proposta = row_to_proposta(prop_row)
    linha_rows = conn.execute(
        "SELECT revisao_necessaria FROM linhas_normalizadas WHERE proposta_id = ?",
        (proposta_id,),
    ).fetchall()
    linhas_criadas = len(linha_rows)
    linhas_revisao = sum(1 for r in linha_rows if r["revisao_necessaria"])

    if proposta.status_extracao == "erro":
        mensagem = proposta.erro_extracao or "Erro ao extrair cotação."
    else:
        mensagem = f"{linhas_criadas} linhas extraídas"

    return QuoteUploadResponse(
        proposta=proposta,
        linhas_criadas=linhas_criadas,
        mensagem=mensagem,
        avisos=proposta.avisos,
        linhas_revisao=linhas_revisao,
    )


@router.post(
    "/upload",
    response_model=QuoteUploadResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_quote(
    project_id: str,
    fornecedor: Annotated[str, Form(min_length=1, max_length=200)],
    moeda_original: Annotated[str, Form()] = "USD",
    incoterm: Annotated[str, Form()] = "FOB",
    raw_text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    frete_internacional: Annotated[float | None, Form()] = None,
    seguro: Annotated[float | None, Form()] = None,
    custos_origem: Annotated[float | None, Form()] = None,
    desconto_global_pct: Annotated[float, Form()] = 0.0,
) -> QuoteUploadResponse:
    """Receive a supplier quotation via PDF, XLSX, or raw text and run normalization."""
    try:
        moeda_norm = normalize_currency(moeda_original)
        incoterm_norm = normalize_incoterm(incoterm)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if not 0.0 <= desconto_global_pct <= 1.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="desconto_global_pct deve estar entre 0 e 1.",
        )

    clean_text = raw_text.strip() if raw_text else None
    has_file = file is not None and bool(file.filename)
    if not has_file and not clean_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Envie um arquivo (.pdf/.xlsx) ou informe raw_text.",
        )

    origem_tipo: OrigemTipo
    nome_arquivo: str | None = None
    conteudo_bruto: str | None = clean_text
    raw_bytes: bytes | None = None
    ext = ""

    if has_file and file is not None:
        nome_arquivo = Path(file.filename or "").name
        origem_tipo, ext = _detect_origem_tipo(nome_arquivo)
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O arquivo enviado está vazio.",
            )
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Arquivo excede o limite de {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
            )
        if conteudo_bruto is None:
            conteudo_bruto = f"[binary:{len(raw_bytes)} bytes]"
    else:
        origem_tipo = "texto"

    proposta_id = uuid4().hex
    created_at = _now_iso()
    saved_path_str: str | None = None

    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        if raw_bytes is not None:
            saved_path_str = str(salvar_upload(proposta_id, ext, raw_bytes))

        conn.execute(
            """
            INSERT INTO propostas_brutas (
                id, projeto_id, fornecedor, origem_tipo, nome_arquivo,
                conteudo_bruto, moeda_original, incoterm, status_extracao, created_at,
                frete_internacional, seguro, custos_origem, desconto_global_pct,
                avisos, erro_extracao, arquivo_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '[]', NULL, ?)
            """,
            (
                proposta_id,
                project_id,
                fornecedor.strip(),
                origem_tipo,
                nome_arquivo,
                conteudo_bruto,
                moeda_norm,
                incoterm_norm,
                "recebida",
                created_at,
                frete_internacional,
                seguro,
                custos_origem,
                desconto_global_pct,
                saved_path_str,
            ),
        )
        processar_proposta(conn, project_id, proposta_id)
        return _build_upload_response(conn, project_id, proposta_id)


@router.get("/{proposta_id}", response_model=PropostaDetalhe)
def get_quote_detail(project_id: str, proposta_id: str) -> PropostaDetalhe:
    """Fetch one proposal and its extracted normalized lines."""
    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        prop_row = _fetch_proposta_row_or_404(conn, project_id, proposta_id)
        linha_rows = conn.execute(
            "SELECT * FROM linhas_normalizadas WHERE proposta_id = ? ORDER BY created_at ASC, id ASC",
            (proposta_id,),
        ).fetchall()
    return PropostaDetalhe(
        proposta=row_to_proposta(prop_row),
        linhas=[row_to_linha(r) for r in linha_rows],
    )


@router.post("/{proposta_id}/reprocess", response_model=QuoteUploadResponse)
def reprocess_quote(project_id: str, proposta_id: str) -> QuoteUploadResponse:
    """Re-run extraction and normalization for an existing proposal."""
    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        _fetch_proposta_row_or_404(conn, project_id, proposta_id)
        processar_proposta(conn, project_id, proposta_id)
        return _build_upload_response(conn, project_id, proposta_id)


@router.delete("/{proposta_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_quote(project_id: str, proposta_id: str) -> Response:
    """Delete a proposal, its normalized lines, and any stored upload file."""
    with get_connection() as conn:
        fetch_project_or_404(conn, project_id)
        prop_row = _fetch_proposta_row_or_404(conn, project_id, proposta_id)
        remover_upload(prop_row["arquivo_path"])
        conn.execute("DELETE FROM propostas_brutas WHERE id = ?", (proposta_id,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
