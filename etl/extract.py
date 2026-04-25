"""
etl/extract.py
───────────────
Camada de extração: lê os CSVs do INEP e retorna DataFrames brutos.

Características dos arquivos INEP:
  - Separador: ponto-e-vírgula (;)
  - Encoding: latin-1 (ISO-8859-1)
  - Aspas em alguns campos numéricos com código CINE
  - Arquivos podem ter centenas de milhares de linhas → leitura em chunks
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pandas as pd
from loguru import logger

from config.settings import settings


# ─────────────────────────────────────────────────────────────────────────────
# Constantes de colunas dtype para reduzir uso de memória
# ─────────────────────────────────────────────────────────────────────────────

# Colunas que devem ser lidas como string para evitar perda de zeros à esquerda
_STR_COLS_CURSOS = [
    "NO_REGIAO", "NO_UF", "SG_UF", "NO_MUNICIPIO",
    "NO_CURSO", "NO_CINE_ROTULO", "CO_CINE_ROTULO",
    "NO_CINE_AREA_GERAL", "NO_CINE_AREA_ESPECIFICA", "NO_CINE_AREA_DETALHADA",
]

_STR_COLS_IES = [
    "NO_REGIAO_IES", "NO_UF_IES", "SG_UF_IES", "NO_MUNICIPIO_IES",
    "NO_MESORREGIAO_IES", "NO_MICRORREGIAO_IES",
    "NO_MANTENEDORA", "NO_IES", "SG_IES",
    "DS_ENDERECO_IES", "DS_NUMERO_ENDERECO_IES",
    "DS_COMPLEMENTO_ENDERECO_IES", "NO_BAIRRO_IES",
]


# ─────────────────────────────────────────────────────────────────────────────
# Funções públicas
# ─────────────────────────────────────────────────────────────────────────────

def extract_cursos(path: Path | None = None) -> pd.DataFrame:
    """
    Lê o CSV de microdados de cursos do INEP em chunks e concatena.

    Parameters
    ----------
    path : Path opcional. Se None, usa settings.paths.raw_cursos.

    Returns
    -------
    pd.DataFrame com todas as linhas do arquivo.

    Raises
    ------
    FileNotFoundError se o arquivo não existir.
    """
    csv_path = path or settings.paths.raw_cursos
    _validate_file(csv_path, "CURSOS")

    logger.info(f"Extraindo cursos de: {csv_path}")
    chunks = []
    total = 0

    for chunk in _read_csv_chunks(csv_path, str_cols=_STR_COLS_CURSOS):
        chunks.append(chunk)
        total += len(chunk)
        logger.debug(f"  chunk lido — {total:,} linhas acumuladas")

    df = pd.concat(chunks, ignore_index=True)
    logger.success(f"Cursos extraídos: {len(df):,} registros, {len(df.columns)} colunas")
    return df


def extract_ies(path: Path | None = None) -> pd.DataFrame:
    """
    Lê o CSV de microdados de IES do INEP em chunks e concatena.

    Parameters
    ----------
    path : Path opcional. Se None, usa settings.paths.raw_ies.

    Returns
    -------
    pd.DataFrame com todas as linhas do arquivo.
    """
    csv_path = path or settings.paths.raw_ies
    _validate_file(csv_path, "IES")

    logger.info(f"Extraindo IES de: {csv_path}")
    chunks = []
    total = 0

    for chunk in _read_csv_chunks(csv_path, str_cols=_STR_COLS_IES):
        chunks.append(chunk)
        total += len(chunk)
        logger.debug(f"  chunk lido — {total:,} linhas acumuladas")

    df = pd.concat(chunks, ignore_index=True)
    logger.success(f"IES extraídas: {len(df):,} registros, {len(df.columns)} colunas")
    return df


def extract_all() -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Extrai ambos os arquivos e retorna a tupla (df_cursos, df_ies).
    Atalho conveniente para uso no main.py.
    """
    return extract_cursos(), extract_ies()


# ─────────────────────────────────────────────────────────────────────────────
# Funções internas
# ─────────────────────────────────────────────────────────────────────────────

def _validate_file(path: Path, label: str) -> None:
    if not path.exists():
        raise FileNotFoundError(
            f"[{label}] Arquivo não encontrado: {path}\n"
            f"Coloque o CSV em '{path}' ou ajuste o .env."
        )
    size_mb = path.stat().st_size / 1_048_576
    logger.info(f"[{label}] Arquivo encontrado: {path.name} ({size_mb:.1f} MB)")


def _read_csv_chunks(
    path: Path,
    str_cols: list[str] | None = None,
) -> Iterator[pd.DataFrame]:
    """
    Gerador que lê o CSV em chunks usando as configurações do settings.

    - Usa low_memory=False para inferência correta de tipos
    - Substitui colunas declaradas em str_cols como dtype=str
    - Trata quoting corretamente (QUOTE_ALL em alguns campos INEP)
    """
    dtype_map: dict[str, str] = {col: "str" for col in (str_cols or [])}

    reader = pd.read_csv(
        path,
        sep=settings.processing.csv_separator,
        encoding=settings.processing.csv_encoding,
        dtype=dtype_map,
        chunksize=settings.processing.chunk_size,
        low_memory=False,
        # O INEP usa aspas triplas em alguns campos — quotechar padrão " funciona
        quotechar='"',
        on_bad_lines="warn",
    )
    yield from reader
