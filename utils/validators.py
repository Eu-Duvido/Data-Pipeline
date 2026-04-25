"""
utils/validators.py
────────────────────
Funções de validação e coerção de tipos para os microdados do INEP.
Todos os CSVs usam ponto-e-vírgula como separador e possuem muitos
campos numéricos que chegam como string ou float com NaN.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# Coerção de tipos
# ─────────────────────────────────────────────────────────────────────────────

def coerce_nullable_int(series: pd.Series) -> pd.Series:
    """
    Converte uma Series para Int64 (nullable integer do pandas).
    Valores não numéricos ou NaN tornam-se pd.NA.

    >>> import pandas as pd
    >>> s = pd.Series(["1", "2", None, "abc", 3.0])
    >>> coerce_nullable_int(s).tolist()
    [1, 2, <NA>, <NA>, 3]
    """
    return pd.to_numeric(series, errors="coerce").astype("Int64")


def coerce_float(series: pd.Series) -> pd.Series:
    """Converte Series para float64; inválidos → NaN."""
    return pd.to_numeric(series, errors="coerce").astype("float64")


def coerce_boolean_flag(series: pd.Series) -> pd.Series:
    """
    Converte colunas do tipo IN_* (0/1) para boolean nullable do pandas.
    Valores fora de {0, 1} → pd.NA.
    """
    numeric = pd.to_numeric(series, errors="coerce")
    result = numeric.map({0: False, 1: True})
    return result.astype("boolean")


def strip_and_upper(series: pd.Series) -> pd.Series:
    """Remove espaços e converte para maiúsculas; NaN preservado."""
    return series.astype(str).str.strip().str.upper().replace("NAN", pd.NA)


def clean_text(series: pd.Series) -> pd.Series:
    """
    Limpa colunas textuais:
      - Remove espaços extras (strip + colapsar múltiplos espaços)
      - Converte string vazia / 'nan' / 'none' para pd.NA
      - Preserva capitalização original (nomes de curso, IES etc.)
    """
    cleaned = (
        series.astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
    )
    cleaned = cleaned.where(
        ~cleaned.str.lower().isin({"nan", "none", "", "null", "nd"}),
        other=pd.NA,
    )
    return cleaned


def clean_cep(series: pd.Series) -> pd.Series:
    """
    Padroniza CEPs: remove traços/pontos, garante 8 dígitos com zero-fill.
    Valores inválidos → pd.NA.
    """
    raw = series.astype(str).str.replace(r"[.\-]", "", regex=True).str.strip()
    valid = raw.str.match(r"^\d{5,8}$")
    return raw.where(valid, other=pd.NA).str.zfill(8)


# ─────────────────────────────────────────────────────────────────────────────
# Validação de colunas
# ─────────────────────────────────────────────────────────────────────────────

def validate_int_col(
    df: pd.DataFrame,
    col: str,
    min_val: Optional[int] = None,
    max_val: Optional[int] = None,
) -> pd.Series:
    """
    Valida e converte uma coluna numérica inteira.
    Valores fora do intervalo [min_val, max_val] são substituídos por pd.NA.
    """
    series = coerce_nullable_int(df[col])
    if min_val is not None:
        series = series.where(series >= min_val, other=pd.NA)
    if max_val is not None:
        series = series.where(series <= max_val, other=pd.NA)
    return series


def validate_str_col(
    df: pd.DataFrame,
    col: str,
    max_length: Optional[int] = None,
    allowed_values: Optional[set] = None,
) -> pd.Series:
    """
    Valida uma coluna textual.
    - max_length: trunca strings maiores que o limite (evita erros no MySQL)
    - allowed_values: substitui por pd.NA valores não presentes no conjunto
    """
    series = clean_text(df[col])
    if max_length is not None:
        series = series.str[:max_length]
    if allowed_values is not None:
        series = series.where(series.isin(allowed_values), other=pd.NA)
    return series


# ─────────────────────────────────────────────────────────────────────────────
# Validação de DataFrame completo
# ─────────────────────────────────────────────────────────────────────────────

def report_nulls(df: pd.DataFrame, label: str = "DataFrame") -> None:
    """Imprime um relatório de valores nulos por coluna (usa loguru se disponível)."""
    null_counts = df.isnull().sum()
    null_pct = (null_counts / len(df) * 100).round(2)
    report = null_counts[null_counts > 0].to_frame("nulls")
    report["pct"] = null_pct[report.index]
    if report.empty:
        print(f"[{label}] Nenhum valor nulo encontrado.")
    else:
        print(f"[{label}] Valores nulos por coluna:\n{report.to_string()}")


def assert_no_duplicates(df: pd.DataFrame, subset: list[str], label: str = "") -> None:
    """Lança ValueError se houver chaves duplicadas no subconjunto de colunas."""
    dupes = df.duplicated(subset=subset)
    if dupes.any():
        n = dupes.sum()
        raise ValueError(
            f"[{label}] {n} linhas duplicadas encontradas nas colunas {subset}."
        )


def fill_numeric_na(df: pd.DataFrame, columns: list[str], fill_value: int = 0) -> pd.DataFrame:
    """
    Preenche pd.NA / NaN com fill_value em colunas numéricas específicas.
    Útil antes de carregar fatos no banco (MySQL não aceita NULL em NOT NULL).
    """
    for col in columns:
        if col in df.columns:
            df[col] = df[col].fillna(fill_value)
    return df
