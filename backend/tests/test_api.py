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
    monkeypatch.setenv("RFQ_DB_PATH", str(db_file))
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
    assert item_resp.json()["codigo_sku"] == "ADSS-80-6FO"

    # Upload via texto bruto (WhatsApp / e-mail)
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
    assert txt_resp.json()["proposta"]["origem_tipo"] == "texto"

    # Upload via arquivo .xlsx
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
    assert xlsx_resp.json()["proposta"]["origem_tipo"] == "xlsx"
    assert xlsx_resp.json()["proposta"]["nome_arquivo"] == "cotacao_ningbo.xlsx"

    matrix_resp = client.get(f"/projects/{project_id}/matrix")
    assert matrix_resp.status_code == 200
    matrix = matrix_resp.json()
    assert matrix["projeto"]["id"] == project_id
    assert len(matrix["itens"]) == 1
    assert len(matrix["propostas"]) == 2
    assert matrix["linhas"] == []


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
