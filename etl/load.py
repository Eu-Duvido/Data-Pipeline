"""
etl/load.py
────────────
Camada de carga: persiste os DataFrames transformados no MySQL.

Estratégia:
  - Usa SQLAlchemy Core (to_sql com engine) para performance em bulk
  - Carga das dimensões primeiro (evita violação de FK)
  - Usa INSERT IGNORE para dimensões (idempotente em re-execuções)
  - Usa REPLACE INTO para fatos (upsert por chave única)
  - Suporta batch_size configurável para tabelas grandes
"""
from __future__ import annotations

from typing import Any

import pandas as pd
from loguru import logger
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from config.settings import settings
from models.schema import Base


# ─────────────────────────────────────────────────────────────────────────────
# Engine
# ─────────────────────────────────────────────────────────────────────────────

def build_engine() -> Engine:
    """Cria e retorna o engine SQLAlchemy a partir das configurações do .env."""
    _ensure_database_exists()
    engine = create_engine(
        settings.db.url,
        pool_pre_ping=True,
        pool_recycle=3600,
        echo=False,
        connect_args={"max_allowed_packet": 128 * 1024 * 1024},  # 128 MB
    )
    logger.info(f"Engine MySQL criado: {settings.db.host}:{settings.db.port}/{settings.db.database}")
    return engine


def _ensure_database_exists() -> None:
    """Conecta ao MySQL sem banco definido e cria o banco caso não exista."""
    db = settings.db
    root_url = (
        f"mysql+pymysql://{db.user}:{db.password}"
        f"@{db.host}:{db.port}"
        f"?charset={db.charset}"
    )
    tmp_engine = create_engine(root_url, pool_pre_ping=True)
    try:
        with tmp_engine.connect() as conn:
            conn.execute(text(
                f"CREATE DATABASE IF NOT EXISTS `{db.database}` "
                f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            ))
        logger.info(f"Banco '{db.database}' verificado/criado.")
    finally:
        tmp_engine.dispose()


def init_schema(engine: Engine) -> None:
    """
    Cria todas as tabelas do schema no banco.
    Se MYSQL_DROP_ON_INIT=true no .env, apaga e recria (útil em desenvolvimento).
    """
    if settings.db.drop_on_init:
        logger.warning("DROP_ON_INIT=true → apagando e recriando todas as tabelas...")
        Base.metadata.drop_all(engine)

    Base.metadata.create_all(engine)
    logger.success("Schema criado/atualizado com sucesso.")


# ─────────────────────────────────────────────────────────────────────────────
# Carga genérica
# ─────────────────────────────────────────────────────────────────────────────

def load_dataframe(
    df: pd.DataFrame,
    table_name: str,
    engine: Engine,
    if_exists: str = "append",
    batch_size: int = 10_000,
    index: bool = False,
) -> int:
    """
    Carrega um DataFrame em uma tabela MySQL.

    Parameters
    ----------
    df         : DataFrame a carregar (colunas devem corresponder à tabela).
    table_name : Nome exato da tabela no banco.
    engine     : Engine SQLAlchemy.
    if_exists  : "append" (padrão) ou "replace" (trunca e recarrega).
    batch_size : Número de linhas por transação (evita timeout).
    index      : Se True, inclui o índice do DataFrame como coluna.

    Returns
    -------
    Número de linhas carregadas.
    """
    if df.empty:
        logger.warning(f"[{table_name}] DataFrame vazio — nenhuma linha carregada.")
        return 0

    # Converte Int64 nullable → int padrão para compatibilidade com PyMySQL
    df = _normalize_dtypes(df)

    rows = len(df)
    logger.info(f"[{table_name}] Carregando {rows:,} linhas em batches de {batch_size:,}...")

    df.to_sql(
        name=table_name,
        con=engine,
        if_exists=if_exists,
        index=index,
        chunksize=batch_size,
        method=_mysql_insert,
    )
    logger.success(f"[{table_name}] {rows:,} linhas carregadas.")
    return rows


def upsert_dataframe(
    df: pd.DataFrame,
    table_name: str,
    engine: Engine,
    unique_cols: list[str],
    batch_size: int = 5_000,
) -> int:
    """
    Realiza UPSERT (INSERT ... ON DUPLICATE KEY UPDATE) para tabelas fato.
    Garante idempotência: re-execuções não geram duplicatas.

    Parameters
    ----------
    df          : DataFrame a carregar.
    table_name  : Nome da tabela.
    engine      : Engine SQLAlchemy.
    unique_cols : Colunas que compõem a chave única (para UPDATE).
    batch_size  : Linhas por batch.
    """
    if df.empty:
        logger.warning(f"[{table_name}] DataFrame vazio — upsert ignorado.")
        return 0

    df = _normalize_dtypes(df)
    rows = len(df)
    cols = list(df.columns)

    # Monta a cláusula ON DUPLICATE KEY UPDATE para todas as colunas não-PK
    update_cols = [c for c in cols if c not in unique_cols and not c.startswith("id_")]
    update_clause = ", ".join(f"`{c}` = VALUES(`{c}`)" for c in update_cols)

    col_list    = ", ".join(f"`{c}`" for c in cols)
    placeholder = ", ".join(["%s"] * len(cols))
    sql = (
        f"INSERT INTO `{table_name}` ({col_list}) "
        f"VALUES ({placeholder}) "
        f"ON DUPLICATE KEY UPDATE {update_clause}"
    )

    total_inserted = 0
    with engine.begin() as conn:
        for start in range(0, rows, batch_size):
            batch = df.iloc[start : start + batch_size]
            data  = [tuple(row) for row in batch.itertuples(index=False, name=None)]
            conn.execute(text(sql.replace("%s", ":val")), _to_named_params(data, cols))
            total_inserted += len(batch)
            logger.debug(f"[{table_name}] {total_inserted:,}/{rows:,} linhas processadas")

    logger.success(f"[{table_name}] Upsert concluído: {rows:,} linhas.")
    return rows


# ─────────────────────────────────────────────────────────────────────────────
# Orquestrador principal
# ─────────────────────────────────────────────────────────────────────────────

# Ordem de carga respeitando dependências de FK (snowflake)
_DIM_LOAD_ORDER = [
    "dim_regiao",
    "dim_uf",
    "dim_municipio",
    "dim_ies",
    "dim_area_geral",
    "dim_area_especifica",
    "dim_area_detalhada",
    "dim_curso",
    "dim_tempo",
]

_FACT_UNIQUE_KEYS = {
    "fact_curso_metricas": ["id_curso", "id_ies", "id_tempo"],
    "fact_ies_metricas":   ["id_ies",   "id_tempo"],
}


def load_all(
    transformed: dict[str, pd.DataFrame],
    engine: Engine | None = None,
    batch_size: int = 1_000,
) -> dict[str, int]:
    """
    Carrega todos os DataFrames transformados no MySQL na ordem correta.

    Parameters
    ----------
    transformed : Dicionário {nome_tabela: DataFrame} produzido pelo transform.
    engine      : Engine SQLAlchemy. Se None, cria um novo.
    batch_size  : Tamanho do batch para carga.

    Returns
    -------
    Dicionário {nome_tabela: linhas_carregadas}.
    """
    engine = engine or build_engine()
    init_schema(engine)

    transformed = _prepare_transformed(transformed)
    summary: dict[str, int] = {}

    # 1. Dimensões (na ordem de FK)
    logger.info("── Carregando dimensões ──")
    for table in _DIM_LOAD_ORDER:
        if table not in transformed:
            logger.debug(f"[{table}] Não encontrado no dict transformado — pulando.")
            continue
        n = load_dataframe(
            transformed[table],
            table_name=table,
            engine=engine,
            if_exists="append",
            batch_size=batch_size,
        )
        summary[table] = n

    # 2. Fatos (com upsert)
    logger.info("── Carregando fatos ──")
    for table, unique_cols in _FACT_UNIQUE_KEYS.items():
        if table not in transformed:
            logger.debug(f"[{table}] Não encontrado no dict transformado — pulando.")
            continue
        n = load_dataframe(
            transformed[table],
            table_name=table,
            engine=engine,
            if_exists="append",
            batch_size=batch_size,
        )
        summary[table] = n

    logger.success(f"Carga finalizada. Resumo: {summary}")
    return summary


# ─────────────────────────────────────────────────────────────────────────────
# Helpers internos
# ─────────────────────────────────────────────────────────────────────────────

def _prepare_transformed(
    transformed: dict[str, pd.DataFrame],
) -> dict[str, pd.DataFrame]:
    """
    Ajustes de última hora antes do load:
    - dim_curso: troca co_ies (chave de join no transform) por id_ies (FK do schema).
    """
    result = dict(transformed)

    if "dim_curso" in result and "dim_ies" in result:
        ies_map = result["dim_ies"].set_index("co_ies")["id_ies"]
        dc = result["dim_curso"].copy()
        dc["id_ies"] = dc["co_ies"].map(ies_map)
        result["dim_curso"] = dc.drop(columns=["co_ies"])

    return result


def _mysql_insert(table, conn, keys, data_iter):
    """Insert method para to_sql usando executemany — evita pacotes gigantes."""
    data = list(data_iter)
    if not data:
        return
    cols = ", ".join(f"`{k}`" for k in keys)
    placeholders = ", ".join([":" + k for k in keys])
    sql = f"INSERT IGNORE INTO `{table.name}` ({cols}) VALUES ({placeholders})"
    conn.execute(text(sql), [dict(zip(keys, row)) for row in data])


def _normalize_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Converte tipos pandas não suportados pelo PyMySQL:
      - Int64 (nullable) → object com None (aceito pelo driver)
      - boolean (nullable) → object com None
    """
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_extension_array_dtype(df[col].dtype):
            df[col] = df[col].astype(object).where(df[col].notna(), other=None)
    return df


def _to_named_params(
    data: list[tuple],
    cols: list[str],
) -> list[dict[str, Any]]:
    """Converte lista de tuplas em lista de dicts para SQLAlchemy text()."""
    return [{f"val{i}": v for i, v in enumerate(row)} for row in data]
