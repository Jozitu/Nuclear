"""End-to-end API pipeline tests covering XLSX/PDF/text, NCM, matching, and updates."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("RFQ_DB_PATH", str(tmp_path / "pipeline.db"))
    monkeypatch.setenv("RFQ_STORAGE_DIR", str(tmp_path / "storage"))
    with TestClient(app) as test_client:
        yield test_client


def _xlsx_bytes(rows: list[list[object]]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()


def test_end_to_end_xlsx_fob_cif_matrix_and_patch(client: TestClient) -> None:
    ncm_resp = client.put(
        "/ncm/8544.70.10",
        json={
            "descricao": "Cabos ópticos",
            "ii": 0.10,
            "ipi": 0.05,
            "pis": 0.021,
            "cofins": 0.0965,
        },
    )
    assert ncm_resp.status_code == 200
    assert ncm_resp.json()["codigo"] == "85447010"

    proj = client.post(
        "/projects",
        json={
            "nome": "Expansão FTTH",
            "uf_destino": "SP",
            "taxa_cambio_usd_brl": 5.0,
            "modal": "maritimo",
            "seguro_pct_padrao": 0.01,
        },
    ).json()
    pid = proj["id"]

    item_a = client.post(
        f"/projects/{pid}/items",
        json={
            "codigo_sku": "SKU-A",
            "descricao": "Cabo A",
            "part_number": "PN-A",
            "ncm": "85447010",
            "quantidade": 100,
            "unidade": "m",
        },
    ).json()
    item_b = client.post(
        f"/projects/{pid}/items",
        json={
            "codigo_sku": "SKU-B",
            "descricao": "Conector B",
            "part_number": "PN-B",
            "ncm": "85447010",
            "quantidade": 200,
            "unidade": "un",
        },
    ).json()

    # Fornecedor 1: XLSX com 2 itens + frete 300 USD FOB (seguro=0 explícito)
    xlsx_data = _xlsx_bytes(
        [
            ["Part No", "Description", "Qty", "Unit", "Unit Price (USD)"],
            ["PN-A", "Cabo A", 100, "m", 2.00],
            ["PN-B", "Conector B", 200, "un", 2.00],
        ]
    )
    up1 = client.post(
        f"/projects/{pid}/quotes/upload",
        data={
            "fornecedor": "Forn FOB",
            "moeda_original": "USD",
            "incoterm": "FOB",
            "frete_internacional": "300",
            "seguro": "0",
        },
        files={
            "file": (
                "forn_fob.xlsx",
                xlsx_data,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert up1.status_code == 201
    assert up1.json()["linhas_criadas"] == 2
    p1_id = up1.json()["proposta"]["id"]

    det1 = client.get(f"/projects/{pid}/quotes/{p1_id}").json()
    by_item = {l["item_requisitado_id"]: l for l in det1["linhas"]}
    linha_a = by_item[item_a["id"]]
    linha_b = by_item[item_b["id"]]

    # Conferência exata calculada à mão (ver plano):
    assert linha_a["frete_rateado_brl"] == 500.0
    assert linha_a["afrmm_brl"] == 40.0
    assert linha_a["tributos_brl"] == 836.52
    assert linha_a["custo_total_landed_brl"] == 2376.52
    assert linha_a["aliquotas_estimadas"] is False

    assert linha_b["frete_rateado_brl"] == 1000.0
    assert linha_b["afrmm_brl"] == 80.0
    assert linha_b["tributos_brl"] == 1673.05
    assert linha_b["custo_total_landed_brl"] == 4753.05

    # Fornecedor 2: CIF mais barato no item A e mais caro no item B
    up2 = client.post(
        f"/projects/{pid}/quotes/upload",
        data={
            "fornecedor": "Forn CIF",
            "moeda_original": "USD",
            "incoterm": "CIF",
            "raw_text": "PN-A Cabo A 100m USD 1.90/m\nPN-B Conector B 200 un USD 4.00/un",
        },
    )
    assert up2.status_code == 201
    assert up2.json()["linhas_criadas"] == 2

    matrix = client.get(f"/projects/{pid}/matrix").json()
    resumo_map = {r["item_id"]: r for r in matrix["resumo"]}
    assert resumo_map[item_a["id"]]["melhor_fornecedor"] == "Forn CIF"
    assert resumo_map[item_a["id"]]["alerta_incoterm"] is True
    assert resumo_map[item_b["id"]]["melhor_fornecedor"] == "Forn FOB"

    # PATCH de câmbio muda os totais
    total_antes = linha_a["custo_total_landed_brl"]
    patch_proj = client.patch(f"/projects/{pid}", json={"taxa_cambio_usd_brl": 6.0})
    assert patch_proj.status_code == 200
    det1_after = client.get(f"/projects/{pid}/quotes/{p1_id}").json()
    linha_a_after = next(l for l in det1_after["linhas"] if l["id"] == linha_a["id"])
    assert linha_a_after["custo_total_landed_brl"] > total_antes

    # PATCH de linha troca pareamento para item_b manualmente
    patch_line = client.patch(
        f"/projects/{pid}/lines/{linha_a['id']}",
        json={"item_requisitado_id": item_b["id"]},
    )
    assert patch_line.status_code == 200
    assert patch_line.json()["item_requisitado_id"] == item_b["id"]
    assert patch_line.json()["pareamento_manual"] is True
    assert patch_line.json()["confianca_pareamento"] == 1.0


def test_ddp_ncm_fallback_xls_aliases_and_late_item_rematch(client: TestClient) -> None:
    proj = client.post("/projects", json={"nome": "Casos Borda"}).json()
    pid = proj["id"]

    # Upload ANTES de cadastrar itens -> linha fica sem par; depois adiciona item -> rematch pareia
    up_early = client.post(
        f"/projects/{pid}/quotes/upload",
        data={
            "fornecedor": "Forn DDP",
            "moeda_original": "rmb",
            "incoterm": "ddp",
            "raw_text": "Valvula Esfera DN50 10 pcs ¥100.00/pc",
        },
    )
    assert up_early.status_code == 201
    body_early = up_early.json()
    assert body_early["proposta"]["moeda_original"] == "CNY"
    assert body_early["proposta"]["incoterm"] == "DDP"
    assert body_early["linhas_criadas"] == 1

    # Sem NCM cadastrado e DDP -> tributos 0 e aliquotas_estimadas True
    m_before = client.get(f"/projects/{pid}/matrix").json()
    line_ddp = m_before["linhas"][0]
    assert line_ddp["item_requisitado_id"] is None
    assert line_ddp["tributos_brl"] == 0.0
    assert line_ddp["aliquotas_estimadas"] is True

    # Adiciona item depois -> rematch automático
    item = client.post(
        f"/projects/{pid}/items",
        json={
            "codigo_sku": "VALV-DN50",
            "descricao": "Valvula Esfera DN50",
            "quantidade": 10,
            "unidade": "un",
        },
    ).json()
    m_after = client.get(f"/projects/{pid}/matrix").json()
    assert m_after["linhas"][0]["item_requisitado_id"] == item["id"]

    # .xls legado retorna 201 com erro de extração
    xls_resp = client.post(
        f"/projects/{pid}/quotes/upload",
        data={"fornecedor": "Legado", "moeda_original": "USD", "incoterm": "FOB"},
        files={"file": ("antigo.xls", b"legacy-xls", "application/vnd.ms-excel")},
    )
    assert xls_resp.status_code == 201
    assert xls_resp.json()["proposta"]["status_extracao"] == "erro"

    # Incoterm inválido -> 400
    bad_incoterm = client.post(
        f"/projects/{pid}/quotes/upload",
        data={
            "fornecedor": "Ruim",
            "moeda_original": "USD",
            "incoterm": "XYZ",
            "raw_text": "item 10 pcs USD 1.00",
        },
    )
    assert bad_incoterm.status_code == 400


def test_quantity_divergence_alert_no_scientific_notation(client: TestClient) -> None:
    proj = client.post("/projects", json={"nome": "Alerta Sem Notacao"}).json()
    pid = proj["id"]
    client.post(
        f"/projects/{pid}/items",
        json={
            "codigo_sku": "ADSS-80",
            "descricao": "Cabo Optico ADSS 80m",
            "quantidade": 2000,
            "unidade": "m",
        },
    )
    up = client.post(
        f"/projects/{pid}/quotes/upload",
        data={
            "fornecedor": "Forn",
            "moeda_original": "USD",
            "incoterm": "CIF",
            "raw_text": "Cabo Optico ADSS 80m 1000m USD 0.50/m CIF",
        },
    )
    assert up.status_code == 201
    mat = client.get(f"/projects/{pid}/matrix").json()
    alertas = mat["linhas"][0]["alertas"]
    assert any("1000 m" in a and "2000 m" in a for a in alertas), alertas
    assert not any("E+" in a for a in alertas), alertas
