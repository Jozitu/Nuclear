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

CREATE TABLE IF NOT EXISTS ncm_aliquotas (
    codigo TEXT PRIMARY KEY,
    descricao TEXT,
    ii REAL NOT NULL,
    ipi REAL NOT NULL,
    pis REAL NOT NULL,
    cofins REAL NOT NULL,
    updated_at TEXT NOT NULL
);
"""

_MIGRATION_COLUMNS: dict[str, dict[str, str]] = {
    "cotacao_projetos": {
        "taxa_cambio_eur_brl": "REAL DEFAULT 6.0",
        "taxa_cambio_cny_brl": "REAL DEFAULT 0.77",
        "seguro_pct_padrao": "REAL DEFAULT 0.005",
        "despesas_aduaneiras_brl": "REAL DEFAULT 0.0",
    },
    "propostas_brutas": {
        "frete_internacional": "REAL",
        "seguro": "REAL",
        "custos_origem": "REAL",
        "desconto_global_pct": "REAL DEFAULT 0.0",
        "avisos": "TEXT DEFAULT '[]'",
        "erro_extracao": "TEXT",
        "arquivo_path": "TEXT",
    },
    "linhas_normalizadas": {
        "quantidade_original": "REAL",
        "unidade_original": "TEXT",
        "preco_unitario_brl": "REAL",
        "valor_aduaneiro_brl": "REAL DEFAULT 0",
        "ii_brl": "REAL DEFAULT 0",
        "ipi_brl": "REAL DEFAULT 0",
        "pis_cofins_brl": "REAL DEFAULT 0",
        "icms_brl": "REAL DEFAULT 0",
        "despesas_brl": "REAL DEFAULT 0",
        "afrmm_brl": "REAL DEFAULT 0",
        "custos_origem_brl": "REAL DEFAULT 0",
        "origem_trecho": "TEXT",
        "revisao_necessaria": "INTEGER DEFAULT 0",
        "pareamento_manual": "INTEGER DEFAULT 0",
        "aliquotas_estimadas": "INTEGER DEFAULT 0",
        "alertas": "TEXT DEFAULT '[]'",
    },
}


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {
        row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    }
    for col, ddl in columns.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def init_db(db_path: Path | None = None) -> Path:
    """Create SQLite tables and apply additive column migrations if needed."""
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(target) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_SQL)
        for table, cols in _MIGRATION_COLUMNS.items():
            _ensure_columns(conn, table, cols)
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
