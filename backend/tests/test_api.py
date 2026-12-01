"""Integration tests for FastAPI endpoints and OpenAPI contract export."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from scripts.export_openapi import export_openapi


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_rfq.db"
    storage_dir = tmp_path / "storage"
    monkeypatch.setenv("RFQ_DB_PATH", str(db_file))
    monkeypatch.setenv("RFQ_STORAGE_DIR", str(storage_dir))
    with TestClient(app) as test_client:
        yield test_client


def test_healthcheck(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "rfq-normalizer-backend",
        "database": "ok",
    }


def test_create_project_and_upload_quotes(client: TestClient) -> None:
    proj_resp = client.post(
        "/projects",
        json={
            "nome": "Cabos Fibra ADSS",
            "moeda_alvo": "BRL",
            "uf_destino": "sp",
            "taxa_cambio_usd_brl": 5.65,
            "modal": "maritimo",
        },
    )
    assert proj_resp.status_code == 201
    projeto = proj_resp.json()
    assert projeto["uf_destino"] == "SP"
    project_id = projeto["id"]

    item_resp = client.post(
        f"/projects/{project_id}/items",
        json={
            "codigo_sku": "ADSS-80-6FO",
            "descricao": "Cabo Óptico ADSS 80m 6FO",
            "part_number": "PN-6FO-80",
            "ncm": "8544.70.10",
            "quantidade": 2000,
            "unidade": "m",
        },
    )
    assert item_resp.status_code == 201
    item_id = item_resp.json()["id"]
    assert item_resp.json()["codigo_sku"] == "ADSS-80-6FO"

    # Upload via texto bruto (WhatsApp / e-mail) -> extrai e pareia 1 linha ao item ADSS-80-6FO
    txt_resp = client.post(
        f"/projects/{project_id}/quotes/upload",
        data={
            "fornecedor": "Shenzhen Fiber Co",
            "moeda_original": "USD",
            "incoterm": "FOB",
            "raw_text": "ADSS 6FO 2000m USD 0.42/m FOB Shenzhen",
        },
    )
    assert txt_resp.status_code == 201
    txt_body = txt_resp.json()
    assert txt_body["proposta"]["origem_tipo"] == "texto"
    assert txt_body["proposta"]["status_extracao"] == "extraida"
    assert txt_body["linhas_criadas"] == 1

    # Upload via bytes inválidos de .xlsx -> retorna 201 com status_extracao == "erro"
    xlsx_resp = client.post(
        f"/projects/{project_id}/quotes/upload",
        data={
            "fornecedor": "Ningbo Optics Ltd",
            "moeda_original": "USD",
            "incoterm": "CIF",
        },
        files={
            "file": (
                "cotacao_ningbo.xlsx",
                b"PK\x03\x04dummy-xlsx-bytes",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert xlsx_resp.status_code == 201
    xlsx_body = xlsx_resp.json()
    assert xlsx_body["proposta"]["origem_tipo"] == "xlsx"
    assert xlsx_body["proposta"]["nome_arquivo"] == "cotacao_ningbo.xlsx"
    assert xlsx_body["proposta"]["status_extracao"] == "erro"
    assert xlsx_body["linhas_criadas"] == 0

    matrix_resp = client.get(f"/projects/{project_id}/matrix")
    assert matrix_resp.status_code == 200
    matrix = matrix_resp.json()
    assert matrix["projeto"]["id"] == project_id
    assert len(matrix["itens"]) == 1
    assert len(matrix["propostas"]) == 2
    assert len(matrix["linhas"]) == 1
    assert matrix["linhas"][0]["item_requisitado_id"] == item_id


def test_upload_quote_validation_errors(client: TestClient) -> None:
    proj_resp = client.post("/projects", json={"nome": "Projeto Teste"})
    project_id = proj_resp.json()["id"]

    empty_resp = client.post(
        f"/projects/{project_id}/quotes/upload",
        data={"fornecedor": "Fornecedor X"},
    )
    assert empty_resp.status_code == 400

    bad_ext = client.post(
        f"/projects/{project_id}/quotes/upload",
        data={"fornecedor": "Fornecedor X"},
        files={"file": ("nota.txt", b"hello", "text/plain")},
    )
    assert bad_ext.status_code == 400

    not_found = client.post(
        "/projects/inexistente/quotes/upload",
        data={"fornecedor": "Fornecedor X", "raw_text": "item 1"},
    )
    assert not_found.status_code == 404


def test_export_openapi_contains_core_schemas(tmp_path: Path) -> None:
    target = tmp_path / "openapi.json"
    written = export_openapi(target)
    data = json.loads(written.read_text(encoding="utf-8"))

    schemas = data["components"]["schemas"]
    for model_name in (
        "CotacaoProjeto",
        "ItemRequisitado",
        "PropostaBruta",
        "LinhaNormalizada",
    ):
        assert model_name in schemas

    assert "/health" in data["paths"]
    assert "/projects/{project_id}/quotes/upload" in data["paths"]
