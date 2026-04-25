"""
utils/date_utils.py
────────────────────
Funções utilitárias para padronização e enriquecimento de datas/tempo
no contexto dos microdados do INEP (censo anual).
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# Constantes
# ─────────────────────────────────────────────────────────────────────────────

# Ano mínimo e máximo válidos para o censo de educação superior
MIN_CENSO_YEAR = 1995
MAX_CENSO_YEAR = datetime.now().year + 1

# Mapeamento semestre → período letivo padrão INEP (referência: 30/06 e 31/12)
PERIODO_LETIVO = {
    1: date(1900, 6, 30),   # substituir o ano em runtime
    2: date(1900, 12, 31),
}


# ─────────────────────────────────────────────────────────────────────────────
# Funções de normalização
# ─────────────────────────────────────────────────────────────────────────────

def normalize_year(value: object) -> Optional[int]:
    """
    Converte um valor bruto em ano inteiro válido para o censo INEP.

    Aceita: int, float, str (com ou sem espaços).
    Retorna None para valores ausentes ou fora do intervalo esperado.

    >>> normalize_year("2024")
    2024
    >>> normalize_year(2024.0)
    2024
    >>> normalize_year("N/A") is None
    True
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    try:
        year = int(str(value).strip())
    except (ValueError, TypeError):
        return None
    return year if MIN_CENSO_YEAR <= year <= MAX_CENSO_YEAR else None


def censo_year_to_date(year: int, semestre: int = 2) -> date:
    """
    Converte o ano do censo + semestre em uma data de referência padronizada.

    O INEP coleta dados anualmente; convencionamos:
      - Semestre 1 → 30/06/{year}
      - Semestre 2 → 31/12/{year}  (padrão)

    >>> censo_year_to_date(2024)
    datetime.date(2024, 12, 31)
    >>> censo_year_to_date(2024, 1)
    datetime.date(2024, 6, 30)
    """
    if semestre not in PERIODO_LETIVO:
        raise ValueError(f"Semestre inválido: {semestre}. Use 1 ou 2.")
    ref = PERIODO_LETIVO[semestre]
    return ref.replace(year=year)


def parse_flexible_date(value: object, dayfirst: bool = True) -> Optional[date]:
    """
    Tenta converter uma string ou objeto em date usando múltiplos formatos.

    Formatos testados (nesta ordem):
      %d/%m/%Y | %Y-%m-%d | %d-%m-%Y | %Y/%m/%d | %d.%m.%Y

    Retorna None se nenhum formato casar.

    >>> parse_flexible_date("22/04/2024")
    datetime.date(2024, 4, 22)
    >>> parse_flexible_date("2024-04-22")
    datetime.date(2024, 4, 22)
    """
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None

    raw = str(value).strip()
    if not raw:
        return None

    formats = [
        "%d/%m/%Y",
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%d.%m.%Y",
        "%m/%d/%Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    return None


def standardize_date_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """
    Aplica parse_flexible_date em múltiplas colunas de um DataFrame,
    convertendo-as para datetime64[ns] do pandas.

    Columns não encontradas no DataFrame são ignoradas silenciosamente.

    Parameters
    ----------
    df:      DataFrame de entrada (modificado in-place e retornado).
    columns: Lista de nomes de colunas a normalizar.

    Returns
    -------
    DataFrame com as colunas convertidas para pd.Timestamp (NaT para falhas).
    """
    for col in columns:
        if col not in df.columns:
            continue
        df[col] = pd.to_datetime(
            df[col].apply(parse_flexible_date),
            errors="coerce",
        )
    return df


def build_tempo_dim(years: list[int]) -> pd.DataFrame:
    """
    Gera o DataFrame da dimensão de tempo (dim_tempo) a partir de uma lista de anos.

    Colunas geradas:
      - id_tempo        : surrogate key sequencial
      - nu_ano_censo    : ano do censo (int)
      - dt_referencia   : data de referência (31/12/{ano})
      - ds_decada       : string da década (ex.: '2020s')
      - in_par          : flag se o ano é par (útil para filtros)

    >>> df = build_tempo_dim([2022, 2023, 2024])
    >>> list(df.columns)
    ['id_tempo', 'nu_ano_censo', 'dt_referencia', 'ds_decada', 'in_par']
    """
    rows = []
    for i, year in enumerate(sorted(set(years)), start=1):
        validated = normalize_year(year)
        if validated is None:
            continue
        rows.append({
            "id_tempo": i,
            "nu_ano_censo": validated,
            "dt_referencia": censo_year_to_date(validated),
            "ds_decada": f"{(validated // 10) * 10}s",
            "in_par": validated % 2 == 0,
        })
    return pd.DataFrame(rows)


def extract_years_from_df(df: pd.DataFrame, year_col: str = "NU_ANO_CENSO") -> list[int]:
    """
    Extrai e valida todos os anos únicos presentes em uma coluna do DataFrame.

    >>> import pandas as pd
    >>> df = pd.DataFrame({"NU_ANO_CENSO": [2024, 2024, 2023, None]})
    >>> extract_years_from_df(df)
    [2023, 2024]
    """
    raw = df[year_col].dropna().unique()
    return sorted({y for y in (normalize_year(v) for v in raw) if y is not None})
