"""Pydantic v2 domain schemas for RFQ Normalizer MVP."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MoedaCode = Literal["BRL", "USD", "EUR", "CNY"]
IncotermCode = Literal["EXW", "FCA", "FOB", "CFR", "CPT", "CIF", "CIP", "DAP", "DDP"]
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
    taxa_cambio_eur_brl: float = Field(default=6.0, gt=0)
    taxa_cambio_cny_brl: float = Field(default=0.77, gt=0)
    seguro_pct_padrao: float = Field(default=0.005, ge=0, le=1)
    despesas_aduaneiras_brl: float = Field(default=0.0, ge=0)


class CotacaoProjetoUpdate(BaseModel):
    """Payload to update project parameters and trigger recalculation."""

    nome: str | None = Field(default=None, min_length=1, max_length=200)
    uf_destino: str | None = Field(default=None, min_length=2, max_length=2)
    modal: ModalTransporte | None = None
    taxa_cambio_usd_brl: float | None = Field(default=None, gt=0)
    taxa_cambio_eur_brl: float | None = Field(default=None, gt=0)
    taxa_cambio_cny_brl: float | None = Field(default=None, gt=0)
    seguro_pct_padrao: float | None = Field(default=None, ge=0, le=1)
    despesas_aduaneiras_brl: float | None = Field(default=None, ge=0)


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
    taxa_cambio_eur_brl: float = Field(default=6.0, gt=0)
    taxa_cambio_cny_brl: float = Field(default=0.77, gt=0)
    seguro_pct_padrao: float = Field(default=0.005, ge=0, le=1)
    despesas_aduaneiras_brl: float = Field(default=0.0, ge=0)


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
    frete_internacional: float | None = None
    seguro: float | None = None
    custos_origem: float | None = None
    desconto_global_pct: float = 0.0
    avisos: list[str] = Field(default_factory=list)
    erro_extracao: str | None = None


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
    quantidade_original: float | None = None
    unidade_original: str | None = None
    preco_unitario_brl: float | None = None
    valor_aduaneiro_brl: float = 0.0
    ii_brl: float = 0.0
    ipi_brl: float = 0.0
    pis_cofins_brl: float = 0.0
    icms_brl: float = 0.0
    despesas_brl: float = 0.0
    afrmm_brl: float = 0.0
    custos_origem_brl: float = 0.0
    origem_trecho: str | None = None
    revisao_necessaria: bool = False
    pareamento_manual: bool = False
    aliquotas_estimadas: bool = False
    alertas: list[str] = Field(default_factory=list)


class LinhaUpdate(BaseModel):
    """Payload to manually adjust SKU matching or extracted values of a normalized line."""

    item_requisitado_id: str | None = None
    ncm: str | None = Field(default=None, max_length=20)
    quantidade_original: float | None = Field(default=None, gt=0)
    unidade_original: str | None = Field(default=None, min_length=1, max_length=30)
    preco_unitario_original: float | None = Field(default=None, ge=0)
    descricao_original: str | None = Field(default=None, min_length=1, max_length=500)


class HealthResponse(BaseModel):
    """Healthcheck response payload."""

    status: Literal["ok"]
    service: str
    database: Literal["ok"]


class QuoteUploadResponse(BaseModel):
    """Response returned after uploading or reprocessing a supplier quotation."""

    proposta: PropostaBruta
    linhas_criadas: int = Field(ge=0)
    mensagem: str
    avisos: list[str] = Field(default_factory=list)
    linhas_revisao: int = Field(default=0, ge=0)


class PropostaDetalhe(BaseModel):
    """Detailed view of a supplier quotation and its extracted lines."""

    proposta: PropostaBruta
    linhas: list[LinhaNormalizada]


class NcmAliquotaUpsert(BaseModel):
    """Payload to register or update tax rates for an 8-digit NCM code."""

    descricao: str | None = Field(default=None, max_length=300)
    ii: float = Field(ge=0, le=1)
    ipi: float = Field(ge=0, le=1)
    pis: float = Field(default=0.021, ge=0, le=1)
    cofins: float = Field(default=0.0965, ge=0, le=1)


class NcmAliquota(BaseModel):
    """Stored import tax rates for an 8-digit NCM code."""

    model_config = ConfigDict(from_attributes=True)

    codigo: str
    descricao: str | None = None
    ii: float
    ipi: float
    pis: float
    cofins: float
    updated_at: datetime


class ResumoItem(BaseModel):
    """Summary of the best offer and Incoterms for one requested item."""

    item_id: str
    melhor_linha_id: str | None = None
    melhor_fornecedor: str | None = None
    menor_custo_total_brl: float | None = None
    fornecedores_cotados: int = 0
    incoterms: list[IncotermCode] = Field(default_factory=list)
    alerta_incoterm: bool = False


class ResumoFornecedor(BaseModel):
    """Aggregated totals and coverage per supplier."""

    fornecedor: str
    total_brl: float = 0.0
    itens_cobertos: int = 0
    linhas_revisao: int = 0


class ProjectMatrixResponse(BaseModel):
    """Comparative Landed Cost matrix payload for a quotation project."""

    projeto: CotacaoProjeto
    itens: list[ItemRequisitado]
    propostas: list[PropostaBruta]
    linhas: list[LinhaNormalizada]
    resumo: list[ResumoItem] = Field(default_factory=list)
    fornecedores: list[ResumoFornecedor] = Field(default_factory=list)
    alertas: list[str] = Field(default_factory=list)
