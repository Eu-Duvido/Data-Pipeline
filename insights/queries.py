"""
insights/queries.py
────────────────────
Motor de insights do Study Challenge DW.

Cria views SQL no banco E oferece métodos Python que retornam DataFrames
prontos para consumo pelo app (REST API, gráficos, rankings, etc.).

Insights disponíveis:
  1. ranking_cursos_por_regiao    — Top N cursos por ingressantes por região
  2. ranking_cursos_por_area      — Top N cursos por área CINE geral
  3. distribuicao_genero_ingressantes  — % Feminino vs Masculino por área/modalidade
  4. distribuicao_raca_ingressantes    — Distribuição racial de ingressantes
  5. distribuicao_etaria_ingressantes  — Pirâmide etária de ingressantes
  6. ead_vs_presencial            — Comparativo EAD × Presencial por região
  7. taxa_conclusao_por_ies       — Taxa de conclusão por IES
  8. resumo_geral                 — KPIs gerais do censo (painel home do app)
"""
from __future__ import annotations

from typing import Optional

import pandas as pd
from loguru import logger
from sqlalchemy import text
from sqlalchemy.engine import Engine


# ─────────────────────────────────────────────────────────────────────────────
# DDL das views
# ─────────────────────────────────────────────────────────────────────────────

# ─────────────────────────────────────────────────────────────────────────────
# Views de gamificação da aplicação (tabelas: users, challenges,
# challenge_participations, proofs).  Criadas via Flyway no boot do backend;
# replicadas aqui para que o pipeline possa recriá-las com --step app-views.
# ─────────────────────────────────────────────────────────────────────────────

_APP_VIEWS: dict[str, str] = {

    "vw_user_ranking": """
        CREATE OR REPLACE VIEW vw_user_ranking AS
        SELECT
            u.id                                                                     AS user_id,
            u.name                                                                   AS username,
            u.profile_image_url                                                      AS avatar_url,
            COALESCE(SUM(CASE WHEN pr.approved = TRUE THEN 1 ELSE 0 END), 0)        AS total_points,
            ROW_NUMBER() OVER (
                ORDER BY COALESCE(SUM(CASE WHEN pr.approved = TRUE THEN 1 ELSE 0 END), 0) DESC
            )                                                                        AS ranking_position
        FROM users u
        LEFT JOIN challenge_participations cp ON cp.user_id = u.id
        LEFT JOIN proofs pr                   ON pr.participation_id = cp.id
        GROUP BY u.id, u.name, u.profile_image_url
    """,

    "vw_daily_points": """
        CREATE OR REPLACE VIEW vw_daily_points AS
        SELECT
            DATE(pr.submitted_at)                                                    AS date,
            cp.user_id,
            cp.challenge_id,
            SUM(CASE WHEN pr.approved = TRUE THEN 1 ELSE 0 END)                     AS points
        FROM proofs pr
        JOIN challenge_participations cp ON cp.id = pr.participation_id
        GROUP BY DATE(pr.submitted_at), cp.user_id, cp.challenge_id
    """,

    "vw_challenge_metrics": """
        CREATE OR REPLACE VIEW vw_challenge_metrics AS
        SELECT
            c.id                                                                     AS challenge_id,
            c.title,
            c.difficulty,
            c.subject,
            c.status,
            COUNT(DISTINCT cp.user_id)                                               AS participant_count,
            COUNT(DISTINCT CASE WHEN cp.status = 'COMPLETED'   THEN cp.user_id END) AS completed_count,
            COUNT(DISTINCT CASE WHEN cp.status = 'IN_PROGRESS' THEN cp.user_id END) AS in_progress_count,
            COUNT(pr.id)                                                             AS total_proofs,
            COUNT(CASE WHEN pr.approved = TRUE THEN pr.id END)                      AS approved_proofs,
            ROUND(COALESCE(AVG(cp.progress), 0), 2)                                 AS avg_progress
        FROM challenges c
        LEFT JOIN challenge_participations cp ON cp.challenge_id = c.id
        LEFT JOIN proofs pr                   ON pr.participation_id = cp.id
        GROUP BY c.id, c.title, c.difficulty, c.subject, c.status
    """,

    "vw_evidence_metrics": """
        CREATE OR REPLACE VIEW vw_evidence_metrics AS
        SELECT
            COUNT(CASE WHEN pr.approved = TRUE                                         THEN 1 END) AS approved_count,
            COUNT(CASE WHEN pr.approved = FALSE AND pr.rejection_reason IS NOT NULL    THEN 1 END) AS rejected_count,
            COUNT(CASE WHEN pr.approved = FALSE AND pr.rejection_reason IS NULL        THEN 1 END) AS pending_count,
            COUNT(*)                                                                               AS total_count,
            ROUND(
                COALESCE(
                    100.0 * COUNT(CASE WHEN pr.approved = TRUE THEN 1 END) / NULLIF(COUNT(*), 0),
                    0
                ), 2
            )                                                                                      AS approval_rate
        FROM proofs pr
    """,
}


# ─────────────────────────────────────────────────────────────────────────────
# Views de análise educacional INEP (tabelas: dim_*, fact_*)
# ─────────────────────────────────────────────────────────────────────────────

_VIEWS: dict[str, str] = {

    # ── 1. Ranking de cursos por região ──────────────────────────────────────
    "vw_ranking_cursos_regiao": """
        CREATE OR REPLACE VIEW vw_ranking_cursos_regiao AS
        SELECT
            dr.no_regiao,
            dc.no_curso,
            dag.no_area_geral,
            dc.tp_modalidade_ensino,
            SUM(f.qt_ing)  AS total_ingressantes,
            SUM(f.qt_mat)  AS total_matriculados,
            SUM(f.qt_conc) AS total_concluintes,
            SUM(f.qt_vg_total) AS total_vagas,
            ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2)
                AS pct_conclusao,
            ROUND(100.0 * SUM(f.qt_ing)  / NULLIF(SUM(f.qt_vg_total), 0), 2)
                AS pct_ocupacao_vagas,
            ROW_NUMBER() OVER (
                PARTITION BY dr.no_regiao
                ORDER BY SUM(f.qt_ing) DESC
            ) AS rank_na_regiao
        FROM fact_curso_metricas f
        JOIN dim_curso     dc  ON dc.id_curso        = f.id_curso
        JOIN dim_ies       di  ON di.id_ies           = f.id_ies
        JOIN dim_municipio dm  ON dm.id_municipio     = di.id_municipio
        JOIN dim_uf        du  ON du.id_uf            = dm.id_uf
        JOIN dim_regiao    dr  ON dr.id_regiao        = du.id_regiao
        JOIN dim_area_detalhada dad ON dad.id_area_detalhada = dc.id_area_detalhada
        JOIN dim_area_especifica dae ON dae.id_area_especifica = dad.id_area_especifica
        JOIN dim_area_geral dag ON dag.id_area_geral  = dae.id_area_geral
        GROUP BY dr.no_regiao, dc.no_curso, dag.no_area_geral, dc.tp_modalidade_ensino
    """,

    # ── 2. Ranking de cursos por área CINE ───────────────────────────────────
    "vw_ranking_cursos_area": """
        CREATE OR REPLACE VIEW vw_ranking_cursos_area AS
        SELECT
            dag.no_area_geral,
            dae.no_area_especifica,
            dc.no_curso,
            dc.tp_modalidade_ensino,
            SUM(f.qt_ing)      AS total_ingressantes,
            SUM(f.qt_mat)      AS total_matriculados,
            SUM(f.qt_conc)     AS total_concluintes,
            SUM(f.qt_vg_total) AS total_vagas,
            COUNT(DISTINCT f.id_ies) AS num_ies_ofertantes,
            ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2)
                AS pct_conclusao
        FROM fact_curso_metricas f
        JOIN dim_curso           dc  ON dc.id_curso           = f.id_curso
        JOIN dim_area_detalhada  dad ON dad.id_area_detalhada = dc.id_area_detalhada
        JOIN dim_area_especifica dae ON dae.id_area_especifica= dad.id_area_especifica
        JOIN dim_area_geral      dag ON dag.id_area_geral     = dae.id_area_geral
        GROUP BY dag.no_area_geral, dae.no_area_especifica, dc.no_curso, dc.tp_modalidade_ensino
    """,

    # ── 3. Distribuição de gênero – ingressantes ─────────────────────────────
    "vw_demografico_genero_ingressantes": """
        CREATE OR REPLACE VIEW vw_demografico_genero_ingressantes AS
        SELECT
            dag.no_area_geral,
            dc.tp_modalidade_ensino,
            dt.nu_ano_censo,
            SUM(f.qt_ing)      AS total_ingressantes,
            SUM(f.qt_ing_fem)  AS feminino,
            SUM(f.qt_ing_masc) AS masculino,
            ROUND(100.0 * SUM(f.qt_ing_fem)  / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_feminino,
            ROUND(100.0 * SUM(f.qt_ing_masc) / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_masculino
        FROM fact_curso_metricas f
        JOIN dim_curso           dc  ON dc.id_curso           = f.id_curso
        JOIN dim_tempo           dt  ON dt.id_tempo           = f.id_tempo
        JOIN dim_area_detalhada  dad ON dad.id_area_detalhada = dc.id_area_detalhada
        JOIN dim_area_especifica dae ON dae.id_area_especifica= dad.id_area_especifica
        JOIN dim_area_geral      dag ON dag.id_area_geral     = dae.id_area_geral
        GROUP BY dag.no_area_geral, dc.tp_modalidade_ensino, dt.nu_ano_censo
    """,

    # ── 4. Distribuição racial – ingressantes ─────────────────────────────────
    "vw_demografico_raca_ingressantes": """
        CREATE OR REPLACE VIEW vw_demografico_raca_ingressantes AS
        SELECT
            dr.no_regiao,
            dag.no_area_geral,
            dt.nu_ano_censo,
            SUM(f.qt_ing)          AS total_ingressantes,
            SUM(f.qt_ing_branca)   AS branca,
            SUM(f.qt_ing_preta)    AS preta,
            SUM(f.qt_ing_parda)    AS parda,
            SUM(f.qt_ing_amarela)  AS amarela,
            SUM(f.qt_ing_indigena) AS indigena,
            SUM(f.qt_ing_cornd)    AS cor_nao_declarada,
            ROUND(100.0 * SUM(f.qt_ing_branca)   / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_branca,
            ROUND(100.0 * SUM(f.qt_ing_preta)    / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_preta,
            ROUND(100.0 * SUM(f.qt_ing_parda)    / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_parda,
            ROUND(100.0 * (SUM(f.qt_ing_preta) + SUM(f.qt_ing_parda))
                / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_preto_pardo
        FROM fact_curso_metricas f
        JOIN dim_curso           dc  ON dc.id_curso           = f.id_curso
        JOIN dim_tempo           dt  ON dt.id_tempo           = f.id_tempo
        JOIN dim_ies             di  ON di.id_ies             = f.id_ies
        JOIN dim_municipio       dm  ON dm.id_municipio       = di.id_municipio
        JOIN dim_uf              du  ON du.id_uf              = dm.id_uf
        JOIN dim_regiao          dr  ON dr.id_regiao          = du.id_regiao
        JOIN dim_area_detalhada  dad ON dad.id_area_detalhada = dc.id_area_detalhada
        JOIN dim_area_especifica dae ON dae.id_area_especifica= dad.id_area_especifica
        JOIN dim_area_geral      dag ON dag.id_area_geral     = dae.id_area_geral
        GROUP BY dr.no_regiao, dag.no_area_geral, dt.nu_ano_censo
    """,

    # ── 5. Distribuição etária – ingressantes ─────────────────────────────────
    "vw_demografico_etaria_ingressantes": """
        CREATE OR REPLACE VIEW vw_demografico_etaria_ingressantes AS
        SELECT
            dag.no_area_geral,
            dc.tp_modalidade_ensino,
            dt.nu_ano_censo,
            SUM(f.qt_ing)        AS total_ingressantes,
            SUM(f.qt_ing_0_17)   AS faixa_0_17,
            SUM(f.qt_ing_18_24)  AS faixa_18_24,
            SUM(f.qt_ing_25_29)  AS faixa_25_29,
            SUM(f.qt_ing_30_34)  AS faixa_30_34,
            SUM(f.qt_ing_35_39)  AS faixa_35_39,
            SUM(f.qt_ing_40_49)  AS faixa_40_49,
            SUM(f.qt_ing_50_59)  AS faixa_50_59,
            SUM(f.qt_ing_60_mais)AS faixa_60_mais,
            ROUND(100.0 * SUM(f.qt_ing_18_24) / NULLIF(SUM(f.qt_ing), 0), 2)
                AS pct_18_24
        FROM fact_curso_metricas f
        JOIN dim_curso           dc  ON dc.id_curso           = f.id_curso
        JOIN dim_tempo           dt  ON dt.id_tempo           = f.id_tempo
        JOIN dim_area_detalhada  dad ON dad.id_area_detalhada = dc.id_area_detalhada
        JOIN dim_area_especifica dae ON dae.id_area_especifica= dad.id_area_especifica
        JOIN dim_area_geral      dag ON dag.id_area_geral     = dae.id_area_geral
        GROUP BY dag.no_area_geral, dc.tp_modalidade_ensino, dt.nu_ano_censo
    """,

    # ── 6. EAD vs Presencial por região ──────────────────────────────────────
    "vw_ead_vs_presencial": """
        CREATE OR REPLACE VIEW vw_ead_vs_presencial AS
        SELECT
            dr.no_regiao,
            dt.nu_ano_censo,
            CASE dc.tp_modalidade_ensino
                WHEN 1 THEN 'Presencial'
                WHEN 2 THEN 'EAD'
                ELSE 'Não informado'
            END AS modalidade,
            SUM(f.qt_ing)      AS total_ingressantes,
            SUM(f.qt_mat)      AS total_matriculados,
            SUM(f.qt_conc)     AS total_concluintes,
            SUM(f.qt_vg_total) AS total_vagas,
            COUNT(DISTINCT dc.id_curso) AS num_cursos
        FROM fact_curso_metricas f
        JOIN dim_curso     dc ON dc.id_curso    = f.id_curso
        JOIN dim_tempo     dt ON dt.id_tempo    = f.id_tempo
        JOIN dim_ies       di ON di.id_ies      = f.id_ies
        JOIN dim_municipio dm ON dm.id_municipio= di.id_municipio
        JOIN dim_uf        du ON du.id_uf       = dm.id_uf
        JOIN dim_regiao    dr ON dr.id_regiao   = du.id_regiao
        GROUP BY dr.no_regiao, dt.nu_ano_censo, dc.tp_modalidade_ensino
    """,

    # ── 7. Taxa de conclusão por IES ──────────────────────────────────────────
    "vw_taxa_conclusao_ies": """
        CREATE OR REPLACE VIEW vw_taxa_conclusao_ies AS
        SELECT
            di.co_ies,
            di.no_ies,
            di.sg_ies,
            dr.no_regiao,
            du.sg_uf,
            dt.nu_ano_censo,
            SUM(f.qt_mat)      AS total_matriculados,
            SUM(f.qt_conc)     AS total_concluintes,
            SUM(f.qt_sit_trancada)    AS trancamentos,
            SUM(f.qt_sit_desvinculado)AS desvinculados,
            ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2)
                AS taxa_conclusao_pct,
            ROUND(100.0 * (SUM(f.qt_sit_trancada) + SUM(f.qt_sit_desvinculado))
                / NULLIF(SUM(f.qt_mat), 0), 2)
                AS taxa_evasao_pct
        FROM fact_curso_metricas f
        JOIN dim_ies       di ON di.id_ies      = f.id_ies
        JOIN dim_tempo     dt ON dt.id_tempo    = f.id_tempo
        JOIN dim_municipio dm ON dm.id_municipio= di.id_municipio
        JOIN dim_uf        du ON du.id_uf       = dm.id_uf
        JOIN dim_regiao    dr ON dr.id_regiao   = du.id_regiao
        GROUP BY di.co_ies, di.no_ies, di.sg_ies, dr.no_regiao, du.sg_uf, dt.nu_ano_censo
    """,

    # ── 8. Resumo geral (KPIs para home do app) ───────────────────────────────
    "vw_resumo_geral": """
        CREATE OR REPLACE VIEW vw_resumo_geral AS
        SELECT
            dt.nu_ano_censo,
            COUNT(DISTINCT f.id_ies)    AS total_ies,
            COUNT(DISTINCT f.id_curso)  AS total_cursos,
            SUM(f.qt_vg_total)          AS total_vagas,
            SUM(f.qt_ing)               AS total_ingressantes,
            SUM(f.qt_mat)               AS total_matriculados,
            SUM(f.qt_conc)              AS total_concluintes,
            ROUND(100.0 * SUM(f.qt_ing_fem)  / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_ing_feminino,
            ROUND(100.0 * SUM(f.qt_ing_masc) / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_ing_masculino,
            ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2)     AS taxa_conclusao_pct,
            SUM(f.qt_ing_enem)          AS total_ing_via_enem,
            ROUND(100.0 * SUM(f.qt_ing_enem) / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_enem
        FROM fact_curso_metricas f
        JOIN dim_tempo dt ON dt.id_tempo = f.id_tempo
        GROUP BY dt.nu_ano_censo
    """,
}


# ─────────────────────────────────────────────────────────────────────────────
# Classe principal
# ─────────────────────────────────────────────────────────────────────────────

class InsightEngine:
    """
    Facade para criação de views e consulta de insights.

    Uso:
        engine = InsightEngine(sqlalchemy_engine)
        engine.create_views()
        df = engine.ranking_cursos_por_regiao(regiao="Sudeste", top_n=10)
    """

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    # ── Setup ─────────────────────────────────────────────────────────────────

    def create_views(self) -> None:
        """Cria ou atualiza as views de análise INEP no banco MySQL."""
        with self._engine.begin() as conn:
            for view_name, ddl in _VIEWS.items():
                logger.info(f"Criando view: {view_name}")
                conn.execute(text(ddl))
        logger.success(f"{len(_VIEWS)} views criadas/atualizadas.")

    def create_app_views(self) -> None:
        """
        Cria ou atualiza as views de gamificação da aplicação (vw_user_ranking,
        vw_daily_points, vw_challenge_metrics, vw_evidence_metrics).

        Requer que o backend Spring Boot já tenha executado as migrations Flyway
        para que as tabelas users, challenges, challenge_participations e proofs
        existam no banco.
        """
        with self._engine.begin() as conn:
            for view_name, ddl in _APP_VIEWS.items():
                logger.info(f"Criando view de app: {view_name}")
                conn.execute(text(ddl))
        logger.success(f"{len(_APP_VIEWS)} views de app criadas/atualizadas.")

    # ── Consultas públicas ────────────────────────────────────────────────────

    def ranking_cursos_por_regiao(
        self,
        regiao: Optional[str] = None,
        top_n: int = 20,
        ano: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Retorna os top N cursos com mais ingressantes por região.

        Parameters
        ----------
        regiao : Nome da região (ex.: 'Sudeste'). None = todas.
        top_n  : Número de cursos por região.
        ano    : Filtrar por ano do censo. None = todos.
        """
        sql = """
            SELECT *
            FROM vw_ranking_cursos_regiao
            WHERE rank_na_regiao <= :top_n
        """
        params: dict = {"top_n": top_n}
        if regiao:
            sql += " AND no_regiao = :regiao"
            params["regiao"] = regiao
        sql += " ORDER BY no_regiao, rank_na_regiao"
        return self._query(sql, params)

    def ranking_cursos_por_area(
        self,
        area_geral: Optional[str] = None,
        top_n: int = 20,
    ) -> pd.DataFrame:
        """Retorna os top N cursos mais procurados por área CINE."""
        sql = """
            SELECT *
            FROM vw_ranking_cursos_area
        """
        params: dict = {}
        if area_geral:
            sql += " WHERE no_area_geral = :area_geral"
            params["area_geral"] = area_geral
        sql += " ORDER BY total_ingressantes DESC LIMIT :top_n"
        params["top_n"] = top_n
        return self._query(sql, params)

    def distribuicao_genero(
        self,
        ano: Optional[int] = None,
        modalidade: Optional[int] = None,
    ) -> pd.DataFrame:
        """
        Distribuição de gênero dos ingressantes por área CINE.

        Parameters
        ----------
        ano       : Ano do censo (ex.: 2024). None = todos.
        modalidade: 1=Presencial, 2=EAD. None = ambos.
        """
        sql = "SELECT * FROM vw_demografico_genero_ingressantes WHERE 1=1"
        params: dict = {}
        if ano:
            sql += " AND nu_ano_censo = :ano"
            params["ano"] = ano
        if modalidade:
            sql += " AND tp_modalidade_ensino = :modalidade"
            params["modalidade"] = modalidade
        sql += " ORDER BY total_ingressantes DESC"
        return self._query(sql, params)

    def distribuicao_racial(
        self,
        regiao: Optional[str] = None,
        ano: Optional[int] = None,
    ) -> pd.DataFrame:
        """Distribuição racial dos ingressantes por região e área CINE."""
        sql = "SELECT * FROM vw_demografico_raca_ingressantes WHERE 1=1"
        params: dict = {}
        if regiao:
            sql += " AND no_regiao = :regiao"
            params["regiao"] = regiao
        if ano:
            sql += " AND nu_ano_censo = :ano"
            params["ano"] = ano
        return self._query(sql, params)

    def distribuicao_etaria(
        self,
        area_geral: Optional[str] = None,
        ano: Optional[int] = None,
    ) -> pd.DataFrame:
        """Pirâmide etária dos ingressantes por área CINE e modalidade."""
        sql = "SELECT * FROM vw_demografico_etaria_ingressantes WHERE 1=1"
        params: dict = {}
        if area_geral:
            sql += " AND no_area_geral = :area_geral"
            params["area_geral"] = area_geral
        if ano:
            sql += " AND nu_ano_censo = :ano"
            params["ano"] = ano
        return self._query(sql, params)

    def ead_vs_presencial(
        self,
        ano: Optional[int] = None,
    ) -> pd.DataFrame:
        """Comparativo EAD × Presencial por região."""
        sql = "SELECT * FROM vw_ead_vs_presencial"
        params: dict = {}
        if ano:
            sql += " WHERE nu_ano_censo = :ano"
            params["ano"] = ano
        sql += " ORDER BY no_regiao, modalidade"
        return self._query(sql, params)

    def taxa_conclusao_ies(
        self,
        uf: Optional[str] = None,
        ano: Optional[int] = None,
        top_n: int = 50,
    ) -> pd.DataFrame:
        """Top N IES por taxa de conclusão."""
        sql = "SELECT * FROM vw_taxa_conclusao_ies WHERE total_matriculados > 100"
        params: dict = {}
        if uf:
            sql += " AND sg_uf = :uf"
            params["uf"] = uf
        if ano:
            sql += " AND nu_ano_censo = :ano"
            params["ano"] = ano
        sql += " ORDER BY taxa_conclusao_pct DESC LIMIT :top_n"
        params["top_n"] = top_n
        return self._query(sql, params)

    def resumo_geral(self, ano: Optional[int] = None) -> pd.DataFrame:
        """KPIs gerais do censo para o painel home do aplicativo."""
        sql = "SELECT * FROM vw_resumo_geral"
        params: dict = {}
        if ano:
            sql += " WHERE nu_ano_censo = :ano"
            params["ano"] = ano
        sql += " ORDER BY nu_ano_censo DESC"
        return self._query(sql, params)

    # ── Helper ────────────────────────────────────────────────────────────────

    def _query(self, sql: str, params: dict) -> pd.DataFrame:
        with self._engine.connect() as conn:
            return pd.read_sql(text(sql), conn, params=params)
