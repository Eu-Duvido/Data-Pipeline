"""Pipeline ETL: Extract → Transform → Load."""
from .extract import extract_cursos, extract_ies
from .transform import transform_cursos, transform_ies
from .load import load_all

__all__ = ["extract_cursos", "extract_ies", "transform_cursos", "transform_ies", "load_all"]
