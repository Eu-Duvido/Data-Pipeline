"""
config/settings.py
──────────────────
Centraliza toda a configuração da aplicação lida do arquivo .env.
Usa pydantic-style dataclasses para validação e tipagem estática.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Localiza e carrega o .env a partir da raiz do projeto
_PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(_PROJECT_ROOT / ".env")


def _get(key: str, default: str = "") -> str:
    value = os.getenv(key, default)
    if value is None:
        raise EnvironmentError(f"Variável de ambiente obrigatória não definida: {key}")
    return value


@dataclass(frozen=True)
class DatabaseSettings:
    host: str = field(default_factory=lambda: _get("MYSQL_HOST", "localhost"))
    port: int = field(default_factory=lambda: int(_get("MYSQL_PORT", "3306")))
    user: str = field(default_factory=lambda: _get("MYSQL_USER"))
    password: str = field(default_factory=lambda: _get("MYSQL_PASSWORD"))
    database: str = field(default_factory=lambda: _get("MYSQL_DATABASE", "study_challenge_dw"))
    charset: str = field(default_factory=lambda: _get("MYSQL_CHARSET", "utf8mb4"))
    drop_on_init: bool = field(
        default_factory=lambda: _get("MYSQL_DROP_ON_INIT", "false").lower() == "true"
    )

    @property
    def url(self) -> str:
        """SQLAlchemy connection URL."""
        return (
            f"mysql+pymysql://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
            f"?charset={self.charset}"
        )


def _resolve_path(raw: str, default_relative: str) -> Path:
    """
    Resolve um caminho do .env para Path absoluto.
    - Se o valor for absoluto (ex.: C:\\Users\\... ou /home/...), usa direto.
    - Se for relativo, resolve em relação à raiz do projeto.
    """
    p = Path(raw or default_relative)
    return p if p.is_absolute() else _PROJECT_ROOT / p


@dataclass(frozen=True)
class PathSettings:
    project_root: Path = field(default_factory=lambda: _PROJECT_ROOT)
    raw_cursos: Path = field(
        default_factory=lambda: _resolve_path(
            _get("RAW_CURSOS_PATH", ""),
            "data/raw/MICRODADOS_CADASTRO_CURSOS_2024.CSV",
        )
    )
    raw_ies: Path = field(
        default_factory=lambda: _resolve_path(
            _get("RAW_IES_PATH", ""),
            "data/raw/MICRODADOS_ED_SUP_IES_2024.CSV",
        )
    )
    processed_dir: Path = field(default_factory=lambda: _PROJECT_ROOT / "data" / "processed")
    log_dir: Path = field(default_factory=lambda: _PROJECT_ROOT / _get("LOG_DIR", "logs"))


@dataclass(frozen=True)
class ProcessingSettings:
    chunk_size: int = field(default_factory=lambda: int(_get("CHUNK_SIZE", "50000")))
    max_workers: int = field(default_factory=lambda: int(_get("MAX_WORKERS", "0")))
    csv_encoding: str = field(default_factory=lambda: _get("CSV_ENCODING", "latin-1"))
    csv_separator: str = ";"


@dataclass(frozen=True)
class LogSettings:
    level: str = field(default_factory=lambda: _get("LOG_LEVEL", "INFO"))
    log_dir: Path = field(default_factory=lambda: _PROJECT_ROOT / _get("LOG_DIR", "logs"))


@dataclass(frozen=True)
class Settings:
    db: DatabaseSettings = field(default_factory=DatabaseSettings)
    paths: PathSettings = field(default_factory=PathSettings)
    processing: ProcessingSettings = field(default_factory=ProcessingSettings)
    logging: LogSettings = field(default_factory=LogSettings)


# Singleton — importar e usar diretamente
settings = Settings()
