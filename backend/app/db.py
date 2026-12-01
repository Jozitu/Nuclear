"""SQLite database initialization and connection helpers."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.config import get_db_path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS cotacao_projetos (
    id TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    moeda_alvo TEXT NOT NULL DEFAULT 'BRL',
    uf_destino TEXT NOT NULL DEFAULT 'SP',
    taxa_cambio_usd_brl REAL NOT NULL DEFAULT 5.5,
    modal TEXT NOT NULL DEFAULT 'maritimo',
    status TEXT NOT NULL DEFAULT 'rascunho',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS itens_requisitados (
    id TEXT PRIMARY KEY,
    projeto_id TEXT NOT NULL REFERENCES cotacao_projetos(id) ON DELETE CASCADE,
    codigo_sku TEXT NOT NULL,
    descricao TEXT NOT NULL,
    part_number TEXT,
    ncm TEXT,
    quantidade REAL NOT NULL,
    unidade TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS propostas_brutas (
    id TEXT PRIMARY KEY,
    projeto_id TEXT NOT NULL REFERENCES cotacao_projetos(id) ON DELETE CASCADE,
    fornecedor TEXT NOT NULL,
    origem_tipo TEXT NOT NULL,
    nome_arquivo TEXT,
    conteudo_bruto TEXT,
    moeda_original TEXT NOT NULL DEFAULT 'USD',
    incoterm TEXT NOT NULL DEFAULT 'FOB',
    status_extracao TEXT NOT NULL DEFAULT 'recebida',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS linhas_normalizadas (
    id TEXT PRIMARY KEY,
    projeto_id TEXT NOT NULL REFERENCES cotacao_projetos(id) ON DELETE CASCADE,
    proposta_id TEXT NOT NULL REFERENCES propostas_brutas(id) ON DELETE CASCADE,
    item_requisitado_id TEXT REFERENCES itens_requisitados(id) ON DELETE SET NULL,
    fornecedor TEXT NOT NULL,
    descricao_original TEXT NOT NULL,
    part_number TEXT,
    ncm TEXT,
    quantidade REAL NOT NULL,
    unidade_normalizada TEXT NOT NULL,
    preco_unitario_original REAL NOT NULL,
    moeda_original TEXT NOT NULL,
    incoterm_original TEXT NOT NULL,
    frete_rateado_brl REAL NOT NULL DEFAULT 0.0,
    seguro_rateado_brl REAL NOT NULL DEFAULT 0.0,
    tributos_brl REAL NOT NULL DEFAULT 0.0,
    custo_unitario_landed_brl REAL NOT NULL,
    custo_total_landed_brl REAL NOT NULL,
    confianca_pareamento REAL NOT NULL DEFAULT 1.0,
    alerta_divergencia TEXT,
    origem_referencia TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_db(db_path: Path | None = None) -> Path:
    """Create SQLite tables if they do not exist yet."""
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return target


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection configured with row dict access and FK enforcement."""
    target = db_path or get_db_path()
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
