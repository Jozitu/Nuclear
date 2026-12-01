"""Pydantic v2 domain schemas for RFQ Normalizer MVP."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MoedaCode = Literal["BRL", "USD", "EUR", "CNY"]
IncotermCode = Literal["EXW", "FOB", "CIF", "CFR", "FCA", "DDP"]
ModalTransporte = Literal["maritimo", "aereo", "rodoviario"]
OrigemTipo = Literal["pdf", "xlsx", "texto"]
ProjetoStatus = Literal["rascunho", "em_analise", "concluido"]
ExtracaoStatus = Literal["recebida", "extraida", "erro"]


class CotacaoProjetoCreate(BaseModel):
    """Payload to create a new RFQ quotation project."""

    nome: str = Field(min_length=1, max_length=200)
    moeda_alvo: MoedaCode = "BRL"
    uf_destino: str = Field(default="SP", min_length=2, max_length=2)
    taxa_cambio_usd_brl: float = Field(default=5.5, gt=0)
    modal: ModalTransporte = "maritimo"


class CotacaoProjeto(BaseModel):
    """RFQ quotation project entity."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    nome: str
    moeda_alvo: MoedaCode = "BRL"
    uf_destino: str = Field(min_length=2, max_length=2)
    taxa_cambio_usd_brl: float = Field(gt=0)
    modal: ModalTransporte = "maritimo"
    status: ProjetoStatus = "rascunho"
    created_at: datetime


class ItemRequisitadoCreate(BaseModel):
    """Payload to register a requested SKU line item for a project."""

    codigo_sku: str = Field(min_length=1, max_length=100)
    descricao: str = Field(min_length=1, max_length=500)
    part_number: str | None = Field(default=None, max_length=120)
    ncm: str | None = Field(default=None, max_length=20)
    quantidade: float = Field(gt=0)
    unidade: str = Field(default="un", min_length=1, max_length=30)


class ItemRequisitado(BaseModel):
    """Requested SKU line item in a quotation project."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    projeto_id: str
    codigo_sku: str
    descricao: str
    part_number: str | None = None
    ncm: str | None = None
    quantidade: float = Field(gt=0)
    unidade: str
    created_at: datetime


class PropostaBruta(BaseModel):
    """Raw supplier quotation upload (PDF, XLSX, or pasted text)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    projeto_id: str
    fornecedor: str
    origem_tipo: OrigemTipo
    nome_arquivo: str | None = None
    conteudo_bruto: str | None = None
    moeda_original: MoedaCode = "USD"
    incoterm: IncotermCode = "FOB"
    status_extracao: ExtracaoStatus = "recebida"
    created_at: datetime


class LinhaNormalizada(BaseModel):
    """Normalized quotation line item with deterministic Landed Cost breakdown."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    projeto_id: str
    proposta_id: str
    item_requisitado_id: str | None = None
    fornecedor: str
    descricao_original: str
    part_number: str | None = None
    ncm: str | None = None
    quantidade: float = Field(gt=0)
    unidade_normalizada: str
    preco_unitario_original: float = Field(ge=0)
    moeda_original: MoedaCode
    incoterm_original: IncotermCode
    frete_rateado_brl: float = Field(ge=0)
    seguro_rateado_brl: float = Field(ge=0)
    tributos_brl: float = Field(ge=0)
    custo_unitario_landed_brl: float = Field(ge=0)
    custo_total_landed_brl: float = Field(ge=0)
    confianca_pareamento: float = Field(ge=0.0, le=1.0)
    alerta_divergencia: str | None = None
    origem_referencia: str
    created_at: datetime


class HealthResponse(BaseModel):
    """Healthcheck response payload."""

    status: Literal["ok"]
    service: str
    database: Literal["ok"]


class QuoteUploadResponse(BaseModel):
    """Response returned after uploading a supplier quotation."""

    proposta: PropostaBruta
    linhas_criadas: int = Field(ge=0)
    mensagem: str


class ProjectMatrixResponse(BaseModel):
    """Comparative Landed Cost matrix payload for a quotation project."""

    projeto: CotacaoProjeto
    itens: list[ItemRequisitado]
    propostas: list[PropostaBruta]
    linhas: list[LinhaNormalizada]
