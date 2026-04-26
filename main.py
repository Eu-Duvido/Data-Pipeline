"""
main.py
────────
Ponto de entrada do pipeline ETL do Study Challenge DW.

Execução completa:
    python main.py

Execução apenas de insights (banco já populado):
    python main.py --insights-only

Execução por etapa:
    python main.py --step extract
    python main.py --step transform
    python main.py --step load
    python main.py --step views
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from loguru import logger

from config.settings import settings
from etl.extract import extract_all
from etl.load import build_engine, load_all
from etl.transform import transform_cursos, transform_ies
from insights.queries import InsightEngine


# ─────────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────────

def _setup_logging() -> None:
    log_dir: Path = settings.logging.log_dir
    log_dir.mkdir(parents=True, exist_ok=True)

    logger.remove()  # Remove handler padrão (stderr sem formato)
    logger.add(
        sys.stdout,
        level=settings.logging.level,
        format="<green>{time:HH:mm:ss}</green> | <level>{level:<8}</level> | {message}",
        colorize=True,
    )
    logger.add(
        log_dir / "etl_{time:YYYY-MM-DD}.log",
        level="DEBUG",
        rotation="1 day",
        retention="14 days",
        encoding="utf-8",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {name}:{line} | {message}",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Pipeline
# ─────────────────────────────────────────────────────────────────────────────

def run_pipeline(steps: list[str] | None = None) -> None:
    """
    Executa o pipeline ETL completo ou etapas selecionadas.

    Parameters
    ----------
    steps : Lista de etapas a executar. None = todas.
            Valores: ["extract", "transform", "load", "views"]
    """
    all_steps = steps is None
    t0 = time.perf_counter()

    # ── 1. Extract ────────────────────────────────────────────────────────────
    df_cursos = df_ies = None
    if all_steps or "extract" in steps:
        logger.info("═" * 50)
        logger.info("ETAPA 1/4 — EXTRACT")
        logger.info("═" * 50)
        df_cursos, df_ies = extract_all()

    # ── 2. Transform ──────────────────────────────────────────────────────────
    transformed: dict = {}
    if all_steps or "transform" in steps:
        if df_cursos is None or df_ies is None:
            logger.error("Transform requer dados extraídos. Execute com --step extract primeiro.")
            sys.exit(1)

        logger.info("═" * 50)
        logger.info("ETAPA 2/4 — TRANSFORM")
        logger.info("═" * 50)

        # Transforma cursos (produz dimensões geográficas e CINE)
        transformed_cursos = transform_cursos(df_cursos)
        transformed.update(transformed_cursos)

        # Transforma IES (usa dim_municipio e dim_tempo já construídas)
        transformed_ies = transform_ies(
            df_ies,
            dim_municipio=transformed_cursos["dim_municipio"],
            dim_tempo=transformed_cursos["dim_tempo"],
        )
        transformed.update(transformed_ies)

    # ── 3. Load ───────────────────────────────────────────────────────────────
    engine = None
    if all_steps or "load" in steps:
        logger.info("═" * 50)
        logger.info("ETAPA 3/4 — LOAD")
        logger.info("═" * 50)

        if not transformed:
            logger.error("Load requer dados transformados. Execute transform primeiro.")
            sys.exit(1)

        engine = build_engine()
        summary = load_all(transformed, engine=engine)
        logger.info(f"Resumo de carga: {summary}")

    # ── 4. Views de Insight (INEP) ────────────────────────────────────────────
    if all_steps or "views" in steps:
        logger.info("═" * 50)
        logger.info("ETAPA 4/4 — VIEWS DE INSIGHT INEP")
        logger.info("═" * 50)

        engine = engine or build_engine()
        insight = InsightEngine(engine)
        insight.create_views()

        # Exemplo: imprime o resumo geral do censo
        _print_sample_insights(insight)

    # ── 5. Views de App (gamificação) ─────────────────────────────────────────
    if "app-views" in (steps or []):
        logger.info("═" * 50)
        logger.info("ETAPA EXTRA — VIEWS DE APP (gamificação)")
        logger.info("═" * 50)
        logger.info("Requer que o backend Spring Boot já tenha rodado as migrations Flyway.")

        engine = engine or build_engine()
        insight = InsightEngine(engine)
        insight.create_app_views()

    elapsed = time.perf_counter() - t0
    logger.success(f"Pipeline concluído em {elapsed:.1f}s")


def _print_sample_insights(insight: InsightEngine) -> None:
    """Imprime uma amostra dos insights no terminal após a carga."""
    logger.info("─── Amostra de Insights ───")

    try:
        resumo = insight.resumo_geral()
        if not resumo.empty:
            logger.info(f"\n{resumo.to_string(index=False)}")
    except Exception as e:
        logger.warning(f"Não foi possível carregar resumo geral: {e}")

    try:
        top_cursos = insight.ranking_cursos_por_regiao(top_n=5)
        if not top_cursos.empty:
            cols = ["no_regiao", "no_curso", "total_ingressantes", "pct_conclusao"]
            available = [c for c in cols if c in top_cursos.columns]
            logger.info(f"\nTop 5 cursos por região:\n{top_cursos[available].head(25).to_string(index=False)}")
    except Exception as e:
        logger.warning(f"Não foi possível carregar ranking de cursos: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Study Challenge ETL — Pipeline de microdados INEP para MySQL",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  python main.py                    # executa tudo
  python main.py --step extract     # só extração
  python main.py --step load views  # só carga + views
  python main.py --insights-only    # só cria/atualiza as views
        """,
    )
    parser.add_argument(
        "--step",
        nargs="+",
        choices=["extract", "transform", "load", "views", "app-views"],
        help="Etapas a executar (padrão: todas). 'app-views' cria as views de gamificação.",
    )
    parser.add_argument(
        "--insights-only",
        action="store_true",
        help="Pula ETL e apenas cria/atualiza as views de insight INEP",
    )
    parser.add_argument(
        "--app-views-only",
        action="store_true",
        help="Cria/atualiza apenas as views de gamificação do app (vw_user_ranking etc.)",
    )
    return parser.parse_args()


def main() -> None:
    _setup_logging()
    args = _parse_args()

    logger.info("╔══════════════════════════════════════════╗")
    logger.info("║  Study Challenge ETL — INEP 2024         ║")
    logger.info("║  Snowflake Schema → MySQL                ║")
    logger.info("╚══════════════════════════════════════════╝")
    logger.info(f"Database: {settings.db.host}:{settings.db.port}/{settings.db.database}")
    logger.info(f"Cursos CSV: {settings.paths.raw_cursos}")
    logger.info(f"IES CSV:    {settings.paths.raw_ies}")

    if args.insights_only:
        engine = build_engine()
        insight = InsightEngine(engine)
        insight.create_views()
        _print_sample_insights(insight)
    elif args.app_views_only:
        engine = build_engine()
        insight = InsightEngine(engine)
        insight.create_app_views()
    else:
        run_pipeline(steps=args.step)


if __name__ == "__main__":
    main()
