"""Modelos ORM do data warehouse (Snowflake Schema)."""
from .schema import (
    Base,
    DimRegiao,
    DimUF,
    DimMunicipio,
    DimIES,
    DimAreaGeral,
    DimAreaEspecifica,
    DimAreaDetalhada,
    DimCurso,
    DimTempo,
    FactCursoMetricas,
    FactIESMetricas,
)

__all__ = [
    "Base",
    "DimRegiao",
    "DimUF",
    "DimMunicipio",
    "DimIES",
    "DimAreaGeral",
    "DimAreaEspecifica",
    "DimAreaDetalhada",
    "DimCurso",
    "DimTempo",
    "FactCursoMetricas",
    "FactIESMetricas",
]
