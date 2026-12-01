"""Tests for deterministic SKU matching."""

from types import SimpleNamespace

from app.services.matching import parear


def _itens() -> list[SimpleNamespace]:
    return [
        SimpleNamespace(
            id="item-1",
            codigo_sku="ADSS-80-6FO",
            part_number="PN-6FO-80",
            descricao="Cabo Óptico ADSS 80m 6FO",
        ),
        SimpleNamespace(
            id="item-2",
            codigo_sku="CTO-16F",
            part_number="CTO16-OUT",
            descricao="Caixa Terminal Óptica 16 Fibras",
        ),
    ]


def test_parear_pn_exato() -> None:
    item_id, conf, rev = parear(
        {"part_number": "pn6fo80", "descricao": "Qualquer cabo"},
        _itens(),
    )
    assert (item_id, conf, rev) == ("item-1", 1.0, False)


def test_parear_pn_ou_sku_na_descricao() -> None:
    item_id, conf, rev = parear(
        {"part_number": None, "descricao": "Fornecimento ADSS 80 6FO preto"},
        _itens(),
    )
    assert (item_id, conf, rev) == ("item-1", 0.95, False)


def test_parear_similaridade_alta_e_baixa() -> None:
    item_id_hi, conf_hi, rev_hi = parear(
        {"part_number": None, "descricao": "Cabo Optico ADSS 80m 6FO"},
        _itens(),
    )
    assert item_id_hi == "item-1"
    assert conf_hi >= 0.75
    assert rev_hi is False

    item_id_lo, conf_lo, rev_lo = parear(
        {"part_number": None, "descricao": "Parafuso sextavado M10 aço inox"},
        _itens(),
    )
    assert item_id_lo is None
    assert conf_lo < 0.45
    assert rev_lo is True


def test_parear_sem_itens() -> None:
    item_id, conf, rev = parear({"part_number": "X", "descricao": "Item X"}, [])
    assert (item_id, conf, rev) == (None, 0.0, True)
