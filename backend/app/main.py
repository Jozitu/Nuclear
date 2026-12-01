"""FastAPI application entry point for RFQ Normalizer MVP."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware

from app.config import ALLOWED_ORIGINS
from app.db import get_connection, init_db
from app.models import (
    CotacaoProjeto,
    CotacaoProjetoCreate,
    HealthResponse,
    IncotermCode,
    ItemRequisitado,
    ItemRequisitadoCreate,
    LinhaNormalizada,
    MoedaCode,
    OrigemTipo,
    ProjectMatrixResponse,
    PropostaBruta,
    QuoteUploadResponse,
)

MAX_PREVIEW_CHARS = 4000


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite schema on application startup."""
    init_db()
    yield


app = FastAPI(
    title="RFQ Normalizer API",
    version="0.1.0",
    description="API determinística para normalização de cotações B2B e cálculo de Landed Cost.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _detect_origem_tipo(filename: str | None) -> OrigemTipo:
    if not filename:
        return "texto"
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    if suffix in {".xlsx", ".xls"}:
        return "xlsx"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Formato não suportado. Envie arquivo .pdf, .xlsx/.xls ou texto bruto.",
    )


def _fetch_project_or_404(conn, project_id: str) -> CotacaoProjeto:
    row = conn.execute(
        "SELECT * FROM cotacao_projetos WHERE id = ?",
        (project_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Projeto '{project_id}' não encontrado.",
        )
    return CotacaoProjeto.model_validate(dict(row))


@app.get("/health", response_model=HealthResponse, tags=["system"])
def healthcheck() -> HealthResponse:
    """Verify API and SQLite database availability."""
    init_db()
    with get_connection() as conn:
        conn.execute("SELECT 1").fetchone()
    return HealthResponse(status="ok", service="rfq-normalizer-backend", database="ok")


@app.post(
    "/projects",
    response_model=CotacaoProjeto,
    status_code=status.HTTP_201_CREATED,
    tags=["projects"],
)
def create_project(payload: CotacaoProjetoCreate) -> CotacaoProjeto:
    """Create a new RFQ quotation project."""
    project_id = uuid4().hex
    created_at = _now_iso()
    uf = payload.uf_destino.upper()

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO cotacao_projetos (
                id, nome, moeda_alvo, uf_destino, taxa_cambio_usd_brl, modal, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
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
            ),
        )
        return _fetch_project_or_404(conn, project_id)


@app.get("/projects", response_model=list[CotacaoProjeto], tags=["projects"])
def list_projects() -> list[CotacaoProjeto]:
    """List RFQ quotation projects ordered by creation timestamp descending."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM cotacao_projetos ORDER BY created_at DESC"
        ).fetchall()
    return [CotacaoProjeto.model_validate(dict(r)) for r in rows]


@app.get("/projects/{project_id}", response_model=CotacaoProjeto, tags=["projects"])
def get_project(project_id: str) -> CotacaoProjeto:
    """Fetch a single RFQ quotation project by ID."""
    with get_connection() as conn:
        return _fetch_project_or_404(conn, project_id)


@app.post(
    "/projects/{project_id}/items",
    response_model=ItemRequisitado,
    status_code=status.HTTP_201_CREATED,
    tags=["items"],
)
def add_requested_item(project_id: str, payload: ItemRequisitadoCreate) -> ItemRequisitado:
    """Add a requested SKU line item to a project."""
    item_id = uuid4().hex
    created_at = _now_iso()

    with get_connection() as conn:
        _fetch_project_or_404(conn, project_id)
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
        row = conn.execute(
            "SELECT * FROM itens_requisitados WHERE id = ?",
            (item_id,),
        ).fetchone()
    return ItemRequisitado.model_validate(dict(row))


@app.post(
    "/projects/{project_id}/quotes/upload",
    response_model=QuoteUploadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["quotes"],
)
async def upload_quote(
    project_id: str,
    fornecedor: Annotated[str, Form(min_length=1, max_length=200)],
    moeda_original: Annotated[MoedaCode, Form()] = "USD",
    incoterm: Annotated[IncotermCode, Form()] = "FOB",
    raw_text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> QuoteUploadResponse:
    """Receive a supplier quotation via PDF, XLSX, or raw WhatsApp/e-mail text."""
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

    if has_file and file is not None:
        nome_arquivo = Path(file.filename or "").name
        origem_tipo = _detect_origem_tipo(nome_arquivo)
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="O arquivo enviado está vazio.",
            )
        if conteudo_bruto is None:
            conteudo_bruto = f"[binary:{len(raw_bytes)} bytes]"
    else:
        origem_tipo = "texto"
        if conteudo_bruto is not None:
            conteudo_bruto = conteudo_bruto[:MAX_PREVIEW_CHARS]

    proposta_id = uuid4().hex
    created_at = _now_iso()

    with get_connection() as conn:
        _fetch_project_or_404(conn, project_id)
        conn.execute(
            """
            INSERT INTO propostas_brutas (
                id, projeto_id, fornecedor, origem_tipo, nome_arquivo,
                conteudo_bruto, moeda_original, incoterm, status_extracao, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                proposta_id,
                project_id,
                fornecedor.strip(),
                origem_tipo,
                nome_arquivo,
                conteudo_bruto,
                moeda_original,
                incoterm,
                "recebida",
                created_at,
            ),
        )
        row = conn.execute(
            "SELECT * FROM propostas_brutas WHERE id = ?",
            (proposta_id,),
        ).fetchone()

    proposta = PropostaBruta.model_validate(dict(row))
    return QuoteUploadResponse(
        proposta=proposta,
        linhas_criadas=0,
        mensagem="Cotação recebida e registrada para extração estruturada.",
    )


@app.get(
    "/projects/{project_id}/matrix",
    response_model=ProjectMatrixResponse,
    tags=["matrix"],
)
def get_project_matrix(project_id: str) -> ProjectMatrixResponse:
    """Return the project overview, requested items, raw quotes, and normalized lines."""
    with get_connection() as conn:
        projeto = _fetch_project_or_404(conn, project_id)
        itens = [
            ItemRequisitado.model_validate(dict(r))
            for r in conn.execute(
                "SELECT * FROM itens_requisitados WHERE projeto_id = ? ORDER BY created_at ASC",
                (project_id,),
            ).fetchall()
        ]
        propostas = [
            PropostaBruta.model_validate(dict(r))
            for r in conn.execute(
                "SELECT * FROM propostas_brutas WHERE projeto_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        ]
        linhas = [
            LinhaNormalizada.model_validate(dict(r))
            for r in conn.execute(
                "SELECT * FROM linhas_normalizadas WHERE projeto_id = ? ORDER BY custo_total_landed_brl ASC",
                (project_id,),
            ).fetchall()
        ]

    return ProjectMatrixResponse(
        projeto=projeto,
        itens=itens,
        propostas=propostas,
        linhas=linhas,
    )
