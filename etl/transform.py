"""
etl/transform.py
─────────────────
Camada de transformação: converte os DataFrames brutos em um dicionário
de DataFrames prontos para carga no banco (um por tabela do schema).

Saída de transform_cursos():
  {
    "dim_regiao":          pd.DataFrame,
    "dim_uf":              pd.DataFrame,
    "dim_municipio":       pd.DataFrame,
    "dim_area_geral":      pd.DataFrame,
    "dim_area_especifica": pd.DataFrame,
    "dim_area_detalhada":  pd.DataFrame,
    "dim_curso":           pd.DataFrame,
    "dim_tempo":           pd.DataFrame,
    "fact_curso_metricas": pd.DataFrame,
  }

Saída de transform_ies():
  {
    "dim_ies":         pd.DataFrame,
    "fact_ies_metricas": pd.DataFrame,
  }
"""
from __future__ import annotations

import pandas as pd
from loguru import logger

from utils.date_utils import build_tempo_dim, extract_years_from_df
from utils.validators import (
    clean_text,
    clean_cep,
    coerce_boolean_flag,
    coerce_nullable_int,
    fill_numeric_na,
    report_nulls,
)


# ─────────────────────────────────────────────────────────────────────────────
# Colunas de métricas (quantidade) do CSV de Cursos
# ─────────────────────────────────────────────────────────────────────────────
_FACT_CURSO_QT_COLS = [
    "QT_CURSO",
    "QT_VG_TOTAL", "QT_VG_TOTAL_DIURNO", "QT_VG_TOTAL_NOTURNO", "QT_VG_TOTAL_EAD",
    "QT_VG_NOVA", "QT_VG_REMANESC",
    "QT_INSCRITO_TOTAL", "QT_INSC_VG_NOVA", "QT_INSC_PROC_SELETIVO",
    "QT_ING", "QT_ING_FEM", "QT_ING_MASC",
    "QT_ING_DIURNO", "QT_ING_NOTURNO",
    "QT_ING_VESTIBULAR", "QT_ING_ENEM", "QT_ING_AVALIACAO_SERIADA",
    "QT_ING_SELECAO_SIMPLIFICA",
    "QT_ING_0_17", "QT_ING_18_24", "QT_ING_25_29", "QT_ING_30_34",
    "QT_ING_35_39", "QT_ING_40_49", "QT_ING_50_59", "QT_ING_60_MAIS",
    "QT_ING_BRANCA", "QT_ING_PRETA", "QT_ING_PARDA",
    "QT_ING_AMARELA", "QT_ING_INDIGENA", "QT_ING_CORND",
    "QT_MAT", "QT_MAT_FEM", "QT_MAT_MASC",
    "QT_MAT_DIURNO", "QT_MAT_NOTURNO",
    "QT_MAT_18_24", "QT_MAT_25_29", "QT_MAT_30_34",
    "QT_MAT_35_39", "QT_MAT_40_49",
    "QT_MAT_BRANCA", "QT_MAT_PRETA", "QT_MAT_PARDA",
    "QT_MAT_AMARELA", "QT_MAT_INDIGENA", "QT_MAT_CORND",
    "QT_CONC", "QT_CONC_FEM", "QT_CONC_MASC",
    "QT_CONC_BRANCA", "QT_CONC_PRETA", "QT_CONC_PARDA",
    "QT_CONC_AMARELA", "QT_CONC_INDIGENA", "QT_CONC_CORND",
    "QT_SIT_TRANCADA", "QT_SIT_DESVINCULADO", "QT_SIT_TRANSFERIDO", "QT_SIT_FALECIDO",
    "QT_ING_RESERVA_VAGA", "QT_ING_RVREDEPUBLICA", "QT_ING_RVPPI",
    "QT_ING_RVQUILO", "QT_ING_RVPDEF",
    "QT_ING_FINANC", "QT_ING_FIES", "QT_ING_PROUNII", "QT_ING_PROUNIP",
    "QT_MAT_FINANC", "QT_MAT_FIES", "QT_MAT_PROUNII", "QT_MAT_PROUNIP",
    "QT_APOIO_SOCIAL", "QT_ING_APOIO_SOCIAL", "QT_MAT_APOIO_SOCIAL",
    "QT_ATIV_EXTRACURRICULAR", "QT_MAT_ATIV_EXTRACURRICULAR",
]

_FACT_IES_QT_COLS = [
    "QT_TEC_TOTAL",
    "QT_TEC_FUNDAMENTAL_INCOMP_FEM", "QT_TEC_FUNDAMENTAL_INCOMP_MASC",
    "QT_TEC_FUNDAMENTAL_COMP_FEM",   "QT_TEC_FUNDAMENTAL_COMP_MASC",
    "QT_TEC_MEDIO_FEM", "QT_TEC_MEDIO_MASC",
    "QT_TEC_SUPERIOR_FEM", "QT_TEC_SUPERIOR_MASC",
    "QT_TEC_ESPECIALIZACAO_FEM", "QT_TEC_ESPECIALIZACAO_MASC",
    "QT_TEC_MESTRADO_FEM", "QT_TEC_MESTRADO_MASC",
    "QT_TEC_DOUTORADO_FEM", "QT_TEC_DOUTORADO_MASC",
    "QT_DOC_TOTAL", "QT_DOC_EXE",
    "QT_DOC_EX_FEMI", "QT_DOC_EX_MASC",
    "QT_DOC_EX_SEM_GRAD", "QT_DOC_EX_GRAD", "QT_DOC_EX_ESP",
    "QT_DOC_EX_MEST", "QT_DOC_EX_DOUT",
    "QT_DOC_EX_INT", "QT_DOC_EX_INT_DE", "QT_DOC_EX_INT_SEM_DE",
    "QT_DOC_EX_PARC", "QT_DOC_EX_HOR",
    "QT_DOC_EX_0_29", "QT_DOC_EX_30_34", "QT_DOC_EX_35_39",
    "QT_DOC_EX_40_44", "QT_DOC_EX_45_49", "QT_DOC_EX_50_54",
    "QT_DOC_EX_55_59", "QT_DOC_EX_60_MAIS",
    "QT_DOC_EX_BRANCA", "QT_DOC_EX_PRETA", "QT_DOC_EX_PARDA",
    "QT_DOC_EX_AMARELA", "QT_DOC_EX_INDIGENA", "QT_DOC_EX_COR_ND",
    "QT_DOC_EX_BRA", "QT_DOC_EX_EST", "QT_DOC_EX_COM_DEFICIENCIA",
]


# ─────────────────────────────────────────────────────────────────────────────
# Transform – Cursos
# ─────────────────────────────────────────────────────────────────────────────

def transform_cursos(df_raw: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """
    Transforma o DataFrame bruto de cursos em múltiplos DataFrames normalizados.

    Etapas:
      1. Limpeza geral de strings e tipos
      2. Extração de dimensões (deduplicação + surrogate key)
      3. Construção da fato com FKs resolvidas
    """
    logger.info("Iniciando transformação de CURSOS...")
    df = _clean_cursos(df_raw.copy())

    # ── Dimensões geográficas ────────────────────────────────────────────────
    dim_regiao  = _build_dim_regiao(df)
    dim_uf      = _build_dim_uf(df, dim_regiao)
    dim_municipio = _build_dim_municipio(df, dim_uf)

    # ── Dimensões CINE ───────────────────────────────────────────────────────
    dim_area_geral      = _build_dim_area_geral(df)
    dim_area_especifica = _build_dim_area_especifica(df, dim_area_geral)
    dim_area_detalhada  = _build_dim_area_detalhada(df, dim_area_especifica)

    # ── Dimensão Curso ───────────────────────────────────────────────────────
    dim_curso = _build_dim_curso(df, dim_area_detalhada)

    # ── Dimensão Tempo ───────────────────────────────────────────────────────
    years = extract_years_from_df(df, "NU_ANO_CENSO")
    dim_tempo = build_tempo_dim(years)

    # ── Fato ─────────────────────────────────────────────────────────────────
    fact = _build_fact_curso(df, dim_curso, dim_tempo)

    result = {
        "dim_regiao":          dim_regiao,
        "dim_uf":              dim_uf,
        "dim_municipio":       dim_municipio,
        "dim_area_geral":      dim_area_geral,
        "dim_area_especifica": dim_area_especifica,
        "dim_area_detalhada":  dim_area_detalhada,
        "dim_curso":           dim_curso,
        "dim_tempo":           dim_tempo,
        "fact_curso_metricas": fact,
    }
    for name, frame in result.items():
        logger.info(f"  {name}: {len(frame):,} linhas")
    logger.success("Transformação de CURSOS concluída.")
    return result


def _clean_cursos(df: pd.DataFrame) -> pd.DataFrame:
    """Limpeza e coerção de tipos no DataFrame bruto de cursos."""
    str_cols = [
        "NO_REGIAO", "NO_UF", "SG_UF", "NO_MUNICIPIO",
        "NO_CURSO", "NO_CINE_ROTULO", "CO_CINE_ROTULO",
        "NO_CINE_AREA_GERAL", "NO_CINE_AREA_ESPECIFICA", "NO_CINE_AREA_DETALHADA",
    ]
    for col in str_cols:
        if col in df.columns:
            df[col] = clean_text(df[col])

    # Remover aspas extras do CO_CINE_ROTULO (ex.: """0011A09""")
    if "CO_CINE_ROTULO" in df.columns:
        df["CO_CINE_ROTULO"] = df["CO_CINE_ROTULO"].astype(str).str.replace('"', "").str.strip()

    # Flags booleanas
    for flag_col in ["IN_GRATUITO", "IN_CAPITAL", "IN_COMUNITARIA", "IN_CONFESSIONAL"]:
        if flag_col in df.columns:
            df[flag_col] = coerce_boolean_flag(df[flag_col])

    # Tipos numéricos principais
    int_cols = [
        "NU_ANO_CENSO", "CO_REGIAO", "CO_UF", "CO_MUNICIPIO", "CO_IES", "CO_CURSO",
        "CO_CINE_AREA_GERAL", "CO_CINE_AREA_ESPECIFICA", "CO_CINE_AREA_DETALHADA",
        "TP_GRAU_ACADEMICO", "TP_MODALIDADE_ENSINO", "TP_NIVEL_ACADEMICO", "TP_DIMENSAO",
        "TP_ORGANIZACAO_ACADEMICA", "TP_REDE", "TP_CATEGORIA_ADMINISTRATIVA",
    ] + _FACT_CURSO_QT_COLS
    for col in int_cols:
        if col in df.columns:
            df[col] = coerce_nullable_int(df[col])

    return df


def _build_dim_regiao(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["CO_REGIAO", "NO_REGIAO"]]
        .dropna(subset=["CO_REGIAO"])
        .drop_duplicates("CO_REGIAO")
        .reset_index(drop=True)
        .rename(columns={"CO_REGIAO": "co_regiao", "NO_REGIAO": "no_regiao"})
    )
    dim.insert(0, "id_regiao", range(1, len(dim) + 1))
    return dim


def _build_dim_uf(df: pd.DataFrame, dim_regiao: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["CO_UF", "NO_UF", "SG_UF", "CO_REGIAO"]]
        .dropna(subset=["CO_UF"])
        .drop_duplicates("CO_UF")
        .reset_index(drop=True)
        .rename(columns={"CO_UF": "co_uf", "NO_UF": "no_uf", "SG_UF": "sg_uf", "CO_REGIAO": "co_regiao"})
    )
    dim = dim.merge(dim_regiao[["co_regiao", "id_regiao"]], on="co_regiao", how="left").drop(columns="co_regiao")
    dim.insert(0, "id_uf", range(1, len(dim) + 1))
    return dim


def _build_dim_municipio(df: pd.DataFrame, dim_uf: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["CO_MUNICIPIO", "NO_MUNICIPIO", "IN_CAPITAL", "CO_UF"]]
        .dropna(subset=["CO_MUNICIPIO"])
        .drop_duplicates("CO_MUNICIPIO")
        .reset_index(drop=True)
        .rename(columns={
            "CO_MUNICIPIO": "co_municipio",
            "NO_MUNICIPIO": "no_municipio",
            "IN_CAPITAL":   "in_capital",
            "CO_UF":        "co_uf",
        })
    )
    dim = dim.merge(dim_uf[["co_uf", "id_uf"]], on="co_uf", how="left").drop(columns="co_uf")
    dim.insert(0, "id_municipio", range(1, len(dim) + 1))
    return dim


def _build_dim_area_geral(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["CO_CINE_AREA_GERAL", "NO_CINE_AREA_GERAL"]]
        .dropna(subset=["CO_CINE_AREA_GERAL"])
        .drop_duplicates("CO_CINE_AREA_GERAL")
        .reset_index(drop=True)
        .rename(columns={
            "CO_CINE_AREA_GERAL": "co_area_geral",
            "NO_CINE_AREA_GERAL": "no_area_geral",
        })
    )
    dim.insert(0, "id_area_geral", range(1, len(dim) + 1))
    return dim


def _build_dim_area_especifica(df: pd.DataFrame, dim_area_geral: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["CO_CINE_AREA_ESPECIFICA", "NO_CINE_AREA_ESPECIFICA", "CO_CINE_AREA_GERAL"]]
        .dropna(subset=["CO_CINE_AREA_ESPECIFICA"])
        .drop_duplicates("CO_CINE_AREA_ESPECIFICA")
        .reset_index(drop=True)
        .rename(columns={
            "CO_CINE_AREA_ESPECIFICA": "co_area_especifica",
            "NO_CINE_AREA_ESPECIFICA": "no_area_especifica",
            "CO_CINE_AREA_GERAL":      "co_area_geral",
        })
    )
    dim = dim.merge(dim_area_geral[["co_area_geral", "id_area_geral"]], on="co_area_geral", how="left")
    dim = dim.drop(columns="co_area_geral")
    dim.insert(0, "id_area_especifica", range(1, len(dim) + 1))
    return dim


def _build_dim_area_detalhada(df: pd.DataFrame, dim_area_especifica: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["CO_CINE_AREA_DETALHADA", "NO_CINE_AREA_DETALHADA", "CO_CINE_AREA_ESPECIFICA"]]
        .dropna(subset=["CO_CINE_AREA_DETALHADA"])
        .drop_duplicates("CO_CINE_AREA_DETALHADA")
        .reset_index(drop=True)
        .rename(columns={
            "CO_CINE_AREA_DETALHADA":  "co_area_detalhada",
            "NO_CINE_AREA_DETALHADA":  "no_area_detalhada",
            "CO_CINE_AREA_ESPECIFICA": "co_area_especifica",
        })
    )
    dim = dim.merge(
        dim_area_especifica[["co_area_especifica", "id_area_especifica"]],
        on="co_area_especifica", how="left",
    ).drop(columns="co_area_especifica")
    dim.insert(0, "id_area_detalhada", range(1, len(dim) + 1))
    return dim


def _build_dim_curso(df: pd.DataFrame, dim_area_detalhada: pd.DataFrame) -> pd.DataFrame:
    curso_cols = [
        "CO_CURSO", "NO_CURSO", "NO_CINE_ROTULO", "CO_CINE_ROTULO",
        "TP_GRAU_ACADEMICO", "IN_GRATUITO", "TP_MODALIDADE_ENSINO",
        "TP_NIVEL_ACADEMICO", "TP_DIMENSAO",
        "CO_CINE_AREA_DETALHADA", "CO_IES",
    ]
    available = [c for c in curso_cols if c in df.columns]
    dim = (
        df[available]
        .dropna(subset=["CO_CURSO"])
        .drop_duplicates(["CO_CURSO", "CO_IES"])
        .reset_index(drop=True)
        .rename(columns={
            "CO_CURSO":              "co_curso",
            "NO_CURSO":              "no_curso",
            "NO_CINE_ROTULO":        "no_cine_rotulo",
            "CO_CINE_ROTULO":        "co_cine_rotulo",
            "TP_GRAU_ACADEMICO":     "tp_grau_academico",
            "IN_GRATUITO":           "in_gratuito",
            "TP_MODALIDADE_ENSINO":  "tp_modalidade_ensino",
            "TP_NIVEL_ACADEMICO":    "tp_nivel_academico",
            "TP_DIMENSAO":           "tp_dimensao",
            "CO_CINE_AREA_DETALHADA":"co_area_detalhada",
            "CO_IES":                "co_ies",
        })
    )
    dim = dim.merge(
        dim_area_detalhada[["co_area_detalhada", "id_area_detalhada"]],
        on="co_area_detalhada", how="left",
    ).drop(columns="co_area_detalhada")
    dim.insert(0, "id_curso", range(1, len(dim) + 1))
    return dim


def _build_fact_curso(
    df: pd.DataFrame,
    dim_curso: pd.DataFrame,
    dim_tempo: pd.DataFrame,
) -> pd.DataFrame:
    # Mapa CO_CURSO + CO_IES → id_curso
    curso_map = dim_curso.set_index(["co_curso", "co_ies"])["id_curso"]
    # Mapa ano → id_tempo
    tempo_map = dim_tempo.set_index("nu_ano_censo")["id_tempo"]

    fact = df.copy()
    fact = fact.rename(columns={c: c.lower() for c in fact.columns})

    fact["id_curso"] = list(
        zip(fact["co_curso"].astype("Int64"), fact["co_ies"].astype("Int64"))
    )
    fact["id_curso"] = fact["id_curso"].map(curso_map)
    fact["id_ies"]   = fact["co_ies"].astype("Int64")
    fact["id_tempo"] = fact["nu_ano_censo"].astype("Int64").map(tempo_map)

    qt_cols_lower = [c.lower() for c in _FACT_CURSO_QT_COLS if c.lower() in fact.columns]
    fact = fill_numeric_na(fact, qt_cols_lower + ["id_curso", "id_ies", "id_tempo"], 0)

    keep = ["id_curso", "id_ies", "id_tempo"] + qt_cols_lower
    keep = [c for c in keep if c in fact.columns]

    return fact[keep].dropna(subset=["id_curso", "id_ies", "id_tempo"]).reset_index(drop=True)


# ─────────────────────────────────────────────────────────────────────────────
# Transform – IES
# ─────────────────────────────────────────────────────────────────────────────

def transform_ies(
    df_raw: pd.DataFrame,
    dim_municipio: pd.DataFrame,
    dim_tempo: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """
    Transforma o DataFrame bruto de IES em:
      - dim_ies           (enriquecida com id_municipio)
      - fact_ies_metricas (docentes + técnicos)

    Parameters
    ----------
    df_raw       : DataFrame bruto do CSV de IES.
    dim_municipio: Dimensão já construída pelo transform_cursos (para FK).
    dim_tempo    : Dimensão de tempo já construída.
    """
    logger.info("Iniciando transformação de IES...")
    df = _clean_ies(df_raw.copy())

    dim_ies        = _build_dim_ies(df, dim_municipio)
    fact_ies       = _build_fact_ies(df, dim_ies, dim_tempo)

    result = {
        "dim_ies":           dim_ies,
        "fact_ies_metricas": fact_ies,
    }
    for name, frame in result.items():
        logger.info(f"  {name}: {len(frame):,} linhas")
    logger.success("Transformação de IES concluída.")
    return result


def _clean_ies(df: pd.DataFrame) -> pd.DataFrame:
    str_cols = [
        "NO_IES", "SG_IES", "NO_MANTENEDORA",
        "DS_ENDERECO_IES", "DS_NUMERO_ENDERECO_IES",
        "DS_COMPLEMENTO_ENDERECO_IES", "NO_BAIRRO_IES",
    ]
    for col in str_cols:
        if col in df.columns:
            df[col] = clean_text(df[col])

    if "NU_CEP_IES" in df.columns:
        df["NU_CEP_IES"] = clean_cep(df["NU_CEP_IES"])

    for flag_col in ["IN_COMUNITARIA", "IN_CONFESSIONAL", "IN_CAPITAL_IES",
                     "IN_ACESSO_PORTAL_CAPES", "IN_REPOSITORIO_INSTITUCIONAL"]:
        if flag_col in df.columns:
            df[flag_col] = coerce_boolean_flag(df[flag_col])

    int_cols = [
        "NU_ANO_CENSO", "CO_REGIAO_IES", "CO_UF_IES", "CO_MUNICIPIO_IES",
        "CO_IES", "CO_MANTENEDORA",
        "TP_ORGANIZACAO_ACADEMICA", "TP_REDE", "TP_CATEGORIA_ADMINISTRATIVA",
        "QT_PERIODICO_ELETRONICO", "QT_LIVRO_ELETRONICO",
    ] + _FACT_IES_QT_COLS
    for col in int_cols:
        if col in df.columns:
            df[col] = coerce_nullable_int(df[col])

    return df


def _build_dim_ies(df: pd.DataFrame, dim_municipio: pd.DataFrame) -> pd.DataFrame:
    ies_cols = [
        "CO_IES", "NO_IES", "SG_IES",
        "TP_ORGANIZACAO_ACADEMICA", "TP_REDE", "TP_CATEGORIA_ADMINISTRATIVA",
        "IN_COMUNITARIA", "IN_CONFESSIONAL", "NO_MANTENEDORA", "CO_MANTENEDORA",
        "DS_ENDERECO_IES", "DS_NUMERO_ENDERECO_IES",
        "DS_COMPLEMENTO_ENDERECO_IES", "NO_BAIRRO_IES", "NU_CEP_IES",
        "CO_MUNICIPIO_IES",
        "IN_ACESSO_PORTAL_CAPES", "IN_REPOSITORIO_INSTITUCIONAL",
        "QT_PERIODICO_ELETRONICO", "QT_LIVRO_ELETRONICO",
    ]
    available = [c for c in ies_cols if c in df.columns]
    dim = (
        df[available]
        .dropna(subset=["CO_IES"])
        .drop_duplicates("CO_IES")
        .reset_index(drop=True)
        .rename(columns={
            "CO_IES":                       "co_ies",
            "NO_IES":                       "no_ies",
            "SG_IES":                       "sg_ies",
            "TP_ORGANIZACAO_ACADEMICA":     "tp_organizacao_academica",
            "TP_REDE":                      "tp_rede",
            "TP_CATEGORIA_ADMINISTRATIVA":  "tp_categoria_administrativa",
            "IN_COMUNITARIA":               "in_comunitaria",
            "IN_CONFESSIONAL":              "in_confessional",
            "NO_MANTENEDORA":               "no_mantenedora",
            "CO_MANTENEDORA":               "co_mantenedora",
            "DS_ENDERECO_IES":              "ds_endereco",
            "DS_NUMERO_ENDERECO_IES":       "ds_numero_endereco",
            "DS_COMPLEMENTO_ENDERECO_IES":  "ds_complemento",
            "NO_BAIRRO_IES":                "no_bairro",
            "NU_CEP_IES":                   "nu_cep",
            "CO_MUNICIPIO_IES":             "co_municipio",
            "IN_ACESSO_PORTAL_CAPES":       "in_acesso_portal_capes",
            "IN_REPOSITORIO_INSTITUCIONAL": "in_repositorio_institucional",
            "QT_PERIODICO_ELETRONICO":      "qt_periodico_eletronico",
            "QT_LIVRO_ELETRONICO":          "qt_livro_eletronico",
        })
    )
    mun_map = dim_municipio.set_index("co_municipio")["id_municipio"]
    dim["id_municipio"] = dim["co_municipio"].map(mun_map)
    dim = dim.drop(columns="co_municipio", errors="ignore")
    dim.insert(0, "id_ies", range(1, len(dim) + 1))
    return dim


def _build_fact_ies(
    df: pd.DataFrame,
    dim_ies: pd.DataFrame,
    dim_tempo: pd.DataFrame,
) -> pd.DataFrame:
    ies_map   = dim_ies.set_index("co_ies")["id_ies"]
    tempo_map = dim_tempo.set_index("nu_ano_censo")["id_tempo"]

    fact = df.copy()
    fact = fact.rename(columns={c: c.lower() for c in fact.columns})
    fact["id_ies"]   = fact["co_ies"].astype("Int64").map(ies_map)
    fact["id_tempo"] = fact["nu_ano_censo"].astype("Int64").map(tempo_map)

    qt_cols_lower = [c.lower() for c in _FACT_IES_QT_COLS if c.lower() in fact.columns]
    fact = fill_numeric_na(fact, qt_cols_lower + ["id_ies", "id_tempo"], 0)

    keep = ["id_ies", "id_tempo"] + qt_cols_lower
    keep = [c for c in keep if c in fact.columns]

    return fact[keep].dropna(subset=["id_ies", "id_tempo"]).reset_index(drop=True)
