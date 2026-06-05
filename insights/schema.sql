-- ═══════════════════════════════════════════════════════════════════════════
-- Study Challenge DW — DDL completo
-- Snowflake Schema + Views de negócio + Tabela de AI Insights
-- MySQL 8.0+ | Charset: utf8mb4
--
-- Para recriar o banco do zero:
--   mysql -u root -p < insights/schema.sql
--
-- Ordem de criação:
--   1. Banco de dados
--   2. Dimensões (geográficas → CINE → tempo → curso)
--   3. Tabelas Fato
--   4. Views de negócio (consumidas pelo front-end e pelo Gemini)
--   5. Tabela ai_insights (preenchida pelo back-end Java via Gemini)
-- ═══════════════════════════════════════════════════════════════════════════

CREATE DATABASE IF NOT EXISTS euduvido
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE euduvido;

-- ═══════════════════════════════════════════════════════════════════════════
-- 1. DIMENSÕES GEOGRÁFICAS
-- Hierarquia: dim_regiao → dim_uf → dim_municipio → dim_ies
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_regiao (
    id_regiao  SMALLINT     NOT NULL AUTO_INCREMENT,
    co_regiao  SMALLINT     NOT NULL COMMENT 'Código IBGE da região',
    no_regiao  VARCHAR(30)  NOT NULL COMMENT 'Norte | Nordeste | Centro-Oeste | Sudeste | Sul',
    PRIMARY KEY (id_regiao),
    UNIQUE KEY uq_regiao (co_regiao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_uf (
    id_uf      SMALLINT     NOT NULL AUTO_INCREMENT,
    co_uf      SMALLINT     NOT NULL COMMENT 'Código IBGE da UF',
    no_uf      VARCHAR(50)  NOT NULL,
    sg_uf      VARCHAR(2)   NOT NULL COMMENT 'Sigla ex.: SP, RJ, MG',
    id_regiao  SMALLINT     NOT NULL,
    PRIMARY KEY (id_uf),
    UNIQUE KEY uq_uf (co_uf),
    KEY ix_uf_regiao (id_regiao),
    CONSTRAINT fk_uf_regiao FOREIGN KEY (id_regiao) REFERENCES dim_regiao (id_regiao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_municipio (
    id_municipio INT          NOT NULL AUTO_INCREMENT,
    co_municipio INT          NOT NULL COMMENT 'Código IBGE do município',
    no_municipio VARCHAR(100) NOT NULL,
    in_capital   TINYINT(1)   DEFAULT NULL COMMENT '1 se capital estadual',
    id_uf        SMALLINT     NOT NULL,
    PRIMARY KEY (id_municipio),
    UNIQUE KEY uq_municipio (co_municipio),
    KEY ix_municipio_uf (id_uf),
    CONSTRAINT fk_municipio_uf FOREIGN KEY (id_uf) REFERENCES dim_uf (id_uf)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_ies (
    id_ies                      INT          NOT NULL AUTO_INCREMENT,
    co_ies                      INT          NOT NULL COMMENT 'Código INEP da IES',
    no_ies                      VARCHAR(255) DEFAULT NULL,
    sg_ies                      VARCHAR(20)  DEFAULT NULL,
    tp_organizacao_academica    TINYINT      DEFAULT NULL COMMENT '1=Univ 2=CentroUniv 3=Faculdade 4=IF/CEFET',
    tp_rede                     TINYINT      DEFAULT NULL COMMENT '1=Pública 2=Privada',
    tp_categoria_administrativa TINYINT      DEFAULT NULL COMMENT '1=Fed 2=Est 3=Mun 4=PrivComFins 5=PrivSemFins',
    in_comunitaria              TINYINT(1)   DEFAULT NULL,
    in_confessional             TINYINT(1)   DEFAULT NULL,
    no_mantenedora              VARCHAR(255) DEFAULT NULL,
    co_mantenedora              INT          DEFAULT NULL,
    ds_endereco                 VARCHAR(255) DEFAULT NULL,
    ds_numero_endereco          VARCHAR(20)  DEFAULT NULL,
    ds_complemento              VARCHAR(100) DEFAULT NULL,
    no_bairro                   VARCHAR(100) DEFAULT NULL,
    nu_cep                      VARCHAR(8)   DEFAULT NULL,
    id_municipio                INT          DEFAULT NULL,
    in_acesso_portal_capes      TINYINT(1)   DEFAULT NULL,
    in_repositorio_institucional TINYINT(1)  DEFAULT NULL,
    qt_periodico_eletronico     INT          DEFAULT NULL,
    qt_livro_eletronico         INT          DEFAULT NULL,
    PRIMARY KEY (id_ies),
    UNIQUE KEY uq_ies (co_ies),
    KEY ix_ies_municipio (id_municipio),
    KEY ix_ies_tp_rede (tp_rede),
    KEY ix_ies_tp_org (tp_organizacao_academica),
    CONSTRAINT fk_ies_municipio FOREIGN KEY (id_municipio) REFERENCES dim_municipio (id_municipio)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ═══════════════════════════════════════════════════════════════════════════
-- 2. DIMENSÕES CINE-BRASIL
-- Hierarquia: dim_area_geral → dim_area_especifica → dim_area_detalhada → dim_curso
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_area_geral (
    id_area_geral  SMALLINT     NOT NULL AUTO_INCREMENT,
    co_area_geral  SMALLINT     NOT NULL,
    no_area_geral  VARCHAR(100) NOT NULL COMMENT 'Ex.: Negócios, administração e direito',
    PRIMARY KEY (id_area_geral),
    UNIQUE KEY uq_area_geral (co_area_geral)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_area_especifica (
    id_area_especifica SMALLINT     NOT NULL AUTO_INCREMENT,
    co_area_especifica SMALLINT     NOT NULL,
    no_area_especifica VARCHAR(150) NOT NULL,
    id_area_geral      SMALLINT     NOT NULL,
    PRIMARY KEY (id_area_especifica),
    UNIQUE KEY uq_area_especifica (co_area_especifica),
    KEY ix_area_esp_geral (id_area_geral),
    CONSTRAINT fk_especifica_geral FOREIGN KEY (id_area_geral) REFERENCES dim_area_geral (id_area_geral)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_area_detalhada (
    id_area_detalhada  SMALLINT     NOT NULL AUTO_INCREMENT,
    co_area_detalhada  INT          NOT NULL,
    no_area_detalhada  VARCHAR(200) NOT NULL,
    id_area_especifica SMALLINT     NOT NULL,
    PRIMARY KEY (id_area_detalhada),
    UNIQUE KEY uq_area_detalhada (co_area_detalhada),
    KEY ix_area_det_esp (id_area_especifica),
    CONSTRAINT fk_detalhada_especifica FOREIGN KEY (id_area_especifica) REFERENCES dim_area_especifica (id_area_especifica)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_curso (
    id_curso             BIGINT       NOT NULL AUTO_INCREMENT,
    co_curso             BIGINT       NOT NULL COMMENT 'Código INEP do curso',
    no_curso             VARCHAR(255) DEFAULT NULL,
    no_cine_rotulo       VARCHAR(255) DEFAULT NULL,
    co_cine_rotulo       VARCHAR(30)  DEFAULT NULL,
    tp_grau_academico    TINYINT      DEFAULT NULL COMMENT '1=Bacharelado 2=Licenciatura 3=Tecnológico',
    in_gratuito          TINYINT(1)   DEFAULT NULL,
    tp_modalidade_ensino TINYINT      DEFAULT NULL COMMENT '1=Presencial 2=EAD',
    tp_nivel_academico   TINYINT      DEFAULT NULL COMMENT '1=Graduação 2=Sequencial',
    tp_dimensao          TINYINT      DEFAULT NULL,
    id_area_detalhada    SMALLINT     DEFAULT NULL,
    id_ies               INT          DEFAULT NULL,
    PRIMARY KEY (id_curso),
    UNIQUE KEY uq_curso_ies (co_curso, id_ies),
    KEY ix_curso_area (id_area_detalhada),
    KEY ix_curso_ies (id_ies),
    KEY ix_curso_modalidade (tp_modalidade_ensino),
    KEY ix_curso_grau (tp_grau_academico),
    CONSTRAINT fk_curso_area FOREIGN KEY (id_area_detalhada) REFERENCES dim_area_detalhada (id_area_detalhada),
    CONSTRAINT fk_curso_ies  FOREIGN KEY (id_ies)            REFERENCES dim_ies (id_ies)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ═══════════════════════════════════════════════════════════════════════════
-- 3. DIMENSÃO TEMPO
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_tempo (
    id_tempo      SMALLINT    NOT NULL AUTO_INCREMENT,
    nu_ano_censo  SMALLINT    NOT NULL COMMENT 'Ex.: 2024',
    dt_referencia DATE        DEFAULT NULL COMMENT '31/12/{ano}',
    ds_decada     VARCHAR(10) DEFAULT NULL COMMENT 'Ex.: 2020s',
    in_par        TINYINT(1)  DEFAULT NULL COMMENT '1 se ano par',
    PRIMARY KEY (id_tempo),
    UNIQUE KEY uq_tempo_ano (nu_ano_censo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ═══════════════════════════════════════════════════════════════════════════
-- 4. TABELAS FATO
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fact_curso_metricas (
    id_fact                     BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    id_curso                    BIGINT          NOT NULL,
    id_ies                      INT             NOT NULL,
    id_tempo                    SMALLINT        NOT NULL,
    -- Vagas
    qt_vg_total                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total_diurno          MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total_noturno         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total_ead             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_nova                  MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_remanesc              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Inscritos
    qt_inscrito_total           MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_insc_vg_nova             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_insc_proc_seletivo       MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Ingressantes por sexo e turno
    qt_ing                      MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_fem                  MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_masc                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_diurno               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_noturno              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Ingressantes por forma de seleção
    qt_ing_vestibular           MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_enem                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_avaliacao_seriada    MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_selecao_simplifica   MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Ingressantes por faixa etária
    qt_ing_0_17                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_18_24                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_25_29                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_30_34                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_35_39                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_40_49                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_50_59                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_60_mais              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Ingressantes por raça/cor
    qt_ing_branca               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_preta                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_parda                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_amarela              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_indigena             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_cornd                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Matrículas
    qt_mat                      MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_fem                  MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_masc                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_diurno               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_noturno              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_18_24                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_25_29                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_30_34                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_35_39                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_40_49                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_branca               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_preta                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_parda                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_amarela              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_indigena             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_cornd                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Concluintes
    qt_conc                     MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_fem                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_masc                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_branca              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_preta               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_parda               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_amarela             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_indigena            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_cornd               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Situações
    qt_sit_trancada             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_sit_desvinculado         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_sit_transferido          MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_sit_falecido             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Reserva de vagas / cotas
    qt_ing_reserva_vaga         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvredepublica        MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvppi                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvquilo              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvpdef               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Financiamento
    qt_ing_financ               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_fies                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_prounii              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_prounip              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_financ               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_fies                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_prounii              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_prounip              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Apoio social e atividades
    qt_apoio_social             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_apoio_social         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_apoio_social         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ativ_extracurricular     MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_ativ_extracurricular MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (id_fact),
    UNIQUE KEY uq_fact_curso_tempo (id_curso, id_ies, id_tempo),
    KEY ix_fact_ies   (id_ies),
    KEY ix_fact_tempo (id_tempo),
    KEY ix_fact_curso (id_curso),
    CONSTRAINT fk_fact_curso  FOREIGN KEY (id_curso)  REFERENCES dim_curso (id_curso),
    CONSTRAINT fk_fact_ies    FOREIGN KEY (id_ies)    REFERENCES dim_ies   (id_ies),
    CONSTRAINT fk_fact_tempo  FOREIGN KEY (id_tempo)  REFERENCES dim_tempo (id_tempo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS fact_ies_metricas (
    id_fact                     BIGINT  NOT NULL AUTO_INCREMENT,
    id_ies                      INT     NOT NULL,
    id_tempo                    SMALLINT NOT NULL,
    -- Técnicos-administrativos
    qt_tec_total                INT NOT NULL DEFAULT 0,
    qt_tec_fundamental_incomp_fem  INT NOT NULL DEFAULT 0,
    qt_tec_fundamental_incomp_masc INT NOT NULL DEFAULT 0,
    qt_tec_fundamental_comp_fem    INT NOT NULL DEFAULT 0,
    qt_tec_fundamental_comp_masc   INT NOT NULL DEFAULT 0,
    qt_tec_medio_fem            INT NOT NULL DEFAULT 0,
    qt_tec_medio_masc           INT NOT NULL DEFAULT 0,
    qt_tec_superior_fem         INT NOT NULL DEFAULT 0,
    qt_tec_superior_masc        INT NOT NULL DEFAULT 0,
    qt_tec_especializacao_fem   INT NOT NULL DEFAULT 0,
    qt_tec_especializacao_masc  INT NOT NULL DEFAULT 0,
    qt_tec_mestrado_fem         INT NOT NULL DEFAULT 0,
    qt_tec_mestrado_masc        INT NOT NULL DEFAULT 0,
    qt_tec_doutorado_fem        INT NOT NULL DEFAULT 0,
    qt_tec_doutorado_masc       INT NOT NULL DEFAULT 0,
    -- Docentes em exercício
    qt_doc_total                INT NOT NULL DEFAULT 0,
    qt_doc_exe                  INT NOT NULL DEFAULT 0 COMMENT 'Docentes em exercício',
    qt_doc_ex_femi              INT NOT NULL DEFAULT 0,
    qt_doc_ex_masc              INT NOT NULL DEFAULT 0,
    -- Docentes por titulação
    qt_doc_ex_sem_grad          INT NOT NULL DEFAULT 0,
    qt_doc_ex_grad              INT NOT NULL DEFAULT 0,
    qt_doc_ex_esp               INT NOT NULL DEFAULT 0,
    qt_doc_ex_mest              INT NOT NULL DEFAULT 0,
    qt_doc_ex_dout              INT NOT NULL DEFAULT 0,
    -- Docentes por regime de trabalho
    qt_doc_ex_int               INT NOT NULL DEFAULT 0 COMMENT 'Integral',
    qt_doc_ex_int_de            INT NOT NULL DEFAULT 0 COMMENT 'Integral com DE',
    qt_doc_ex_int_sem_de        INT NOT NULL DEFAULT 0,
    qt_doc_ex_parc              INT NOT NULL DEFAULT 0 COMMENT 'Parcial',
    qt_doc_ex_hor               INT NOT NULL DEFAULT 0 COMMENT 'Horista',
    -- Docentes por faixa etária
    qt_doc_ex_0_29              INT NOT NULL DEFAULT 0,
    qt_doc_ex_30_34             INT NOT NULL DEFAULT 0,
    qt_doc_ex_35_39             INT NOT NULL DEFAULT 0,
    qt_doc_ex_40_44             INT NOT NULL DEFAULT 0,
    qt_doc_ex_45_49             INT NOT NULL DEFAULT 0,
    qt_doc_ex_50_54             INT NOT NULL DEFAULT 0,
    qt_doc_ex_55_59             INT NOT NULL DEFAULT 0,
    qt_doc_ex_60_mais           INT NOT NULL DEFAULT 0,
    -- Docentes por raça/cor
    qt_doc_ex_branca            INT NOT NULL DEFAULT 0,
    qt_doc_ex_preta             INT NOT NULL DEFAULT 0,
    qt_doc_ex_parda             INT NOT NULL DEFAULT 0,
    qt_doc_ex_amarela           INT NOT NULL DEFAULT 0,
    qt_doc_ex_indigena          INT NOT NULL DEFAULT 0,
    qt_doc_ex_cor_nd            INT NOT NULL DEFAULT 0,
    -- Docentes por nacionalidade e deficiência
    qt_doc_ex_bra               INT NOT NULL DEFAULT 0,
    qt_doc_ex_est               INT NOT NULL DEFAULT 0,
    qt_doc_ex_com_deficiencia   INT NOT NULL DEFAULT 0,
    PRIMARY KEY (id_fact),
    UNIQUE KEY uq_fact_ies_tempo (id_ies, id_tempo),
    KEY ix_ies_fact_tempo (id_tempo),
    CONSTRAINT fk_ies_fact_ies   FOREIGN KEY (id_ies)   REFERENCES dim_ies   (id_ies),
    CONSTRAINT fk_ies_fact_tempo FOREIGN KEY (id_tempo) REFERENCES dim_tempo (id_tempo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ═══════════════════════════════════════════════════════════════════════════
-- 5. TABELA AI INSIGHTS
-- Preenchida pelo back-end Java após chamar o Gemini.
-- O Python cria a tabela automaticamente via SQLAlchemy (models/schema.py).
-- ═══════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS ai_insights (
    id_insight     BIGINT       NOT NULL AUTO_INCREMENT,
    no_curso       VARCHAR(255) NOT NULL COMMENT 'Curso do usuário',
    no_area_geral  VARCHAR(255) NOT NULL COMMENT 'Área CINE geral',
    no_regiao      VARCHAR(50)  NOT NULL COMMENT 'Região do usuário',
    tp_modalidade  TINYINT      NOT NULL COMMENT '1=Presencial 2=EAD',
    nu_ano_censo   SMALLINT     DEFAULT NULL,
    tipo           VARCHAR(50)  NOT NULL COMMENT 'competitividade | conclusao | modalidade',
    titulo         VARCHAR(255) NOT NULL,
    descricao      TEXT         NOT NULL,
    valor_destaque DECIMAL(8,2) NOT NULL,
    unidade        VARCHAR(100) NOT NULL,
    interpretacao  TEXT         NOT NULL,
    dados_grafico  JSON         NOT NULL,
    nivel          VARCHAR(10)  NOT NULL COMMENT 'alto | medio | baixo',
    dt_geracao     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_insight),
    KEY ix_ai_perfil    (no_curso, no_regiao, tp_modalidade),
    KEY ix_ai_tipo      (tipo),
    KEY ix_ai_nivel     (nivel),
    KEY ix_ai_dt_geracao(dt_geracao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  COMMENT='Insights gerados pelo Gemini via back-end Java';


-- ═══════════════════════════════════════════════════════════════════════════
-- 6. VIEWS DE NEGÓCIO
--
-- São o coração do Data Mart. Cada view encapsula JOINs complexos entre as
-- tabelas fato e dimensões, entregando dados prontos para:
--   • Dashboards do front-end
--   • Endpoint /insights/dados-perfil (contexto para o Gemini)
--   • Consultas ad-hoc pelo time de dados
--
-- Criadas/atualizadas automaticamente pelo Python:
--   python main.py --insights-only
-- ═══════════════════════════════════════════════════════════════════════════


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 1: vw_resumo_geral
--
-- Propósito : KPIs nacionais do Censo por ano — tela home do app.
-- Granularidade: 1 linha por ano de censo.
-- Colunas    :
--   nu_ano_censo          → ano do censo (ex.: 2024)
--   total_ies             → IES distintas que ofertaram cursos
--   total_cursos          → cursos distintos no ano
--   total_vagas           → total de vagas ofertadas no Brasil
--   total_ingressantes    → alunos que ingressaram
--   total_matriculados    → alunos matriculados (ativos)
--   total_concluintes     → alunos que concluíram o curso
--   pct_ing_feminino      → % de ingressantes do sexo feminino
--   pct_ing_masculino     → % de ingressantes do sexo masculino
--   taxa_conclusao_pct    → concluintes / matriculados * 100
--   total_ing_via_enem    → ingressantes que usaram o ENEM
--   pct_enem              → % de ingressantes via ENEM
-- ───────────────────────────────────────────────────────────────────────────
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
GROUP BY dt.nu_ano_censo;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 2: vw_ranking_cursos_regiao
--
-- Propósito : Top cursos por número de ingressantes em cada região.
--             Permite o usuário ver como seu curso se posiciona na região.
-- Granularidade: 1 linha por (curso × região × modalidade).
-- Colunas    :
--   no_regiao             → região do Brasil
--   no_curso              → nome do curso
--   no_area_geral         → área CINE geral do curso
--   tp_modalidade_ensino  → 1=Presencial 2=EAD
--   total_ingressantes    → soma de ingressantes
--   total_matriculados    → soma de matriculados
--   total_concluintes     → soma de concluintes
--   total_vagas           → soma de vagas ofertadas
--   pct_conclusao         → concluintes / matriculados * 100
--   pct_ocupacao_vagas    → ingressantes / vagas * 100
--   rank_na_regiao        → posição do curso dentro da região (1 = mais procurado)
-- ───────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_ranking_cursos_regiao AS
SELECT
    dr.no_regiao,
    dc.no_curso,
    dag.no_area_geral,
    dc.tp_modalidade_ensino,
    SUM(f.qt_ing)      AS total_ingressantes,
    SUM(f.qt_mat)      AS total_matriculados,
    SUM(f.qt_conc)     AS total_concluintes,
    SUM(f.qt_vg_total) AS total_vagas,
    ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2)     AS pct_conclusao,
    ROUND(100.0 * SUM(f.qt_ing)  / NULLIF(SUM(f.qt_vg_total), 0), 2) AS pct_ocupacao_vagas,
    ROW_NUMBER() OVER (
        PARTITION BY dr.no_regiao
        ORDER BY SUM(f.qt_ing) DESC
    ) AS rank_na_regiao
FROM fact_curso_metricas f
JOIN dim_curso            dc  ON dc.id_curso          = f.id_curso
JOIN dim_ies              di  ON di.id_ies             = f.id_ies
JOIN dim_municipio        dm  ON dm.id_municipio       = di.id_municipio
JOIN dim_uf               du  ON du.id_uf              = dm.id_uf
JOIN dim_regiao           dr  ON dr.id_regiao          = du.id_regiao
JOIN dim_area_detalhada   dad ON dad.id_area_detalhada = dc.id_area_detalhada
JOIN dim_area_especifica  dae ON dae.id_area_especifica= dad.id_area_especifica
JOIN dim_area_geral       dag ON dag.id_area_geral     = dae.id_area_geral
GROUP BY dr.no_regiao, dc.no_curso, dag.no_area_geral, dc.tp_modalidade_ensino;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 3: vw_ranking_cursos_area
--
-- Propósito : Cursos mais populares por área de conhecimento CINE, com
--             contagem de IES ofertantes. Usado para mostrar a competitividade
--             do curso do usuário em âmbito nacional.
-- Granularidade: 1 linha por (curso × área específica × modalidade).
-- Colunas    :
--   no_area_geral         → área CINE geral
--   no_area_especifica    → subdivisão da área geral
--   no_curso              → nome do curso
--   tp_modalidade_ensino  → 1=Presencial 2=EAD
--   total_ingressantes    → total nacional de ingressantes
--   total_matriculados    → total de matriculados
--   total_concluintes     → total de concluintes
--   total_vagas           → total de vagas
--   num_ies_ofertantes    → quantas IES ofertam o curso
--   pct_conclusao         → concluintes / matriculados * 100
-- ───────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_ranking_cursos_area AS
SELECT
    dag.no_area_geral,
    dae.no_area_especifica,
    dc.no_curso,
    dc.tp_modalidade_ensino,
    SUM(f.qt_ing)            AS total_ingressantes,
    SUM(f.qt_mat)            AS total_matriculados,
    SUM(f.qt_conc)           AS total_concluintes,
    SUM(f.qt_vg_total)       AS total_vagas,
    COUNT(DISTINCT f.id_ies) AS num_ies_ofertantes,
    ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2) AS pct_conclusao
FROM fact_curso_metricas f
JOIN dim_curso           dc  ON dc.id_curso            = f.id_curso
JOIN dim_area_detalhada  dad ON dad.id_area_detalhada  = dc.id_area_detalhada
JOIN dim_area_especifica dae ON dae.id_area_especifica = dad.id_area_especifica
JOIN dim_area_geral      dag ON dag.id_area_geral      = dae.id_area_geral
GROUP BY dag.no_area_geral, dae.no_area_especifica, dc.no_curso, dc.tp_modalidade_ensino;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 4: vw_demografico_genero_ingressantes
--
-- Propósito : Distribuição de gênero dos ingressantes por área CINE,
--             modalidade e ano. Permite ao usuário ver o perfil de gênero
--             da sua área de estudo.
-- Granularidade: 1 linha por (área geral × modalidade × ano).
-- Colunas    :
--   no_area_geral         → área CINE geral
--   tp_modalidade_ensino  → 1=Presencial 2=EAD
--   nu_ano_censo          → ano do censo
--   total_ingressantes    → total geral
--   feminino              → ingressantes femininas
--   masculino             → ingressantes masculinos
--   pct_feminino          → % feminino
--   pct_masculino         → % masculino
-- ───────────────────────────────────────────────────────────────────────────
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
JOIN dim_curso           dc  ON dc.id_curso            = f.id_curso
JOIN dim_tempo           dt  ON dt.id_tempo            = f.id_tempo
JOIN dim_area_detalhada  dad ON dad.id_area_detalhada  = dc.id_area_detalhada
JOIN dim_area_especifica dae ON dae.id_area_especifica = dad.id_area_especifica
JOIN dim_area_geral      dag ON dag.id_area_geral      = dae.id_area_geral
GROUP BY dag.no_area_geral, dc.tp_modalidade_ensino, dt.nu_ano_censo;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 5: vw_demografico_raca_ingressantes
--
-- Propósito : Diversidade racial dos ingressantes por região e área CINE.
--             Inclui a métrica pct_preto_pardo (pretos + pardos combinados).
-- Granularidade: 1 linha por (região × área geral × ano).
-- Colunas    :
--   no_regiao             → região do Brasil
--   no_area_geral         → área CINE geral
--   nu_ano_censo          → ano do censo
--   total_ingressantes    → total geral
--   branca/preta/parda/amarela/indigena/cor_nao_declarada → totais por grupo
--   pct_branca/pct_preta/pct_parda → percentuais individuais
--   pct_preto_pardo       → (preta + parda) / total * 100
-- ───────────────────────────────────────────────────────────────────────────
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
    ROUND(100.0 * SUM(f.qt_ing_branca)  / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_branca,
    ROUND(100.0 * SUM(f.qt_ing_preta)   / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_preta,
    ROUND(100.0 * SUM(f.qt_ing_parda)   / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_parda,
    ROUND(100.0 * (SUM(f.qt_ing_preta) + SUM(f.qt_ing_parda))
        / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_preto_pardo
FROM fact_curso_metricas f
JOIN dim_curso           dc  ON dc.id_curso            = f.id_curso
JOIN dim_tempo           dt  ON dt.id_tempo            = f.id_tempo
JOIN dim_ies             di  ON di.id_ies              = f.id_ies
JOIN dim_municipio       dm  ON dm.id_municipio        = di.id_municipio
JOIN dim_uf              du  ON du.id_uf               = dm.id_uf
JOIN dim_regiao          dr  ON dr.id_regiao           = du.id_regiao
JOIN dim_area_detalhada  dad ON dad.id_area_detalhada  = dc.id_area_detalhada
JOIN dim_area_especifica dae ON dae.id_area_especifica = dad.id_area_especifica
JOIN dim_area_geral      dag ON dag.id_area_geral      = dae.id_area_geral
GROUP BY dr.no_regiao, dag.no_area_geral, dt.nu_ano_censo;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 6: vw_demografico_etaria_ingressantes
--
-- Propósito : Pirâmide etária dos ingressantes em 8 faixas de idade.
--             Mostra ao usuário o perfil etário de quem está na mesma área.
-- Granularidade: 1 linha por (área geral × modalidade × ano).
-- Colunas    :
--   no_area_geral         → área CINE geral
--   tp_modalidade_ensino  → 1=Presencial 2=EAD
--   nu_ano_censo          → ano do censo
--   total_ingressantes    → total geral
--   faixa_0_17 ... faixa_60_mais → ingressantes por faixa etária
--   pct_18_24             → % na faixa universitária tradicional
-- ───────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_demografico_etaria_ingressantes AS
SELECT
    dag.no_area_geral,
    dc.tp_modalidade_ensino,
    dt.nu_ano_censo,
    SUM(f.qt_ing)         AS total_ingressantes,
    SUM(f.qt_ing_0_17)    AS faixa_0_17,
    SUM(f.qt_ing_18_24)   AS faixa_18_24,
    SUM(f.qt_ing_25_29)   AS faixa_25_29,
    SUM(f.qt_ing_30_34)   AS faixa_30_34,
    SUM(f.qt_ing_35_39)   AS faixa_35_39,
    SUM(f.qt_ing_40_49)   AS faixa_40_49,
    SUM(f.qt_ing_50_59)   AS faixa_50_59,
    SUM(f.qt_ing_60_mais) AS faixa_60_mais,
    ROUND(100.0 * SUM(f.qt_ing_18_24) / NULLIF(SUM(f.qt_ing), 0), 2) AS pct_18_24
FROM fact_curso_metricas f
JOIN dim_curso           dc  ON dc.id_curso            = f.id_curso
JOIN dim_tempo           dt  ON dt.id_tempo            = f.id_tempo
JOIN dim_area_detalhada  dad ON dad.id_area_detalhada  = dc.id_area_detalhada
JOIN dim_area_especifica dae ON dae.id_area_especifica = dad.id_area_especifica
JOIN dim_area_geral      dag ON dag.id_area_geral      = dae.id_area_geral
GROUP BY dag.no_area_geral, dc.tp_modalidade_ensino, dt.nu_ano_censo;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 7: vw_ead_vs_presencial
--
-- Propósito : Comparativo EAD × Presencial por região e ano.
--             Mostra a tendência de cada modalidade e onde o usuário está
--             posicionado em relação ao mercado.
-- Granularidade: 1 linha por (região × ano × modalidade).
-- Colunas    :
--   no_regiao             → região do Brasil
--   nu_ano_censo          → ano do censo
--   modalidade            → 'Presencial' | 'EAD' | 'Não informado' (já traduzido)
--   total_ingressantes    → ingressantes nessa modalidade/região/ano
--   total_matriculados    → matriculados
--   total_concluintes     → concluintes
--   total_vagas           → vagas ofertadas
--   num_cursos            → número de cursos distintos
-- ───────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_ead_vs_presencial AS
SELECT
    dr.no_regiao,
    dt.nu_ano_censo,
    CASE dc.tp_modalidade_ensino
        WHEN 1 THEN 'Presencial'
        WHEN 2 THEN 'EAD'
        ELSE 'Não informado'
    END AS modalidade,
    SUM(f.qt_ing)           AS total_ingressantes,
    SUM(f.qt_mat)           AS total_matriculados,
    SUM(f.qt_conc)          AS total_concluintes,
    SUM(f.qt_vg_total)      AS total_vagas,
    COUNT(DISTINCT dc.id_curso) AS num_cursos
FROM fact_curso_metricas f
JOIN dim_curso     dc ON dc.id_curso     = f.id_curso
JOIN dim_tempo     dt ON dt.id_tempo     = f.id_tempo
JOIN dim_ies       di ON di.id_ies       = f.id_ies
JOIN dim_municipio dm ON dm.id_municipio = di.id_municipio
JOIN dim_uf        du ON du.id_uf        = dm.id_uf
JOIN dim_regiao    dr ON dr.id_regiao    = du.id_regiao
GROUP BY dr.no_regiao, dt.nu_ano_censo, dc.tp_modalidade_ensino;


-- ───────────────────────────────────────────────────────────────────────────
-- VIEW 8: vw_taxa_conclusao_ies
--
-- Propósito : Taxa de conclusão e evasão por instituição e ano.
--             Útil para o usuário comparar o desempenho da sua IES com
--             outras da mesma região ou UF.
--             FILTRO AUTOMÁTICO: só retorna IES com > 100 matrículas
--             para evitar distorções estatísticas.
-- Granularidade: 1 linha por (IES × ano).
-- Colunas    :
--   co_ies                → código INEP da IES
--   no_ies                → nome completo da IES
--   sg_ies                → sigla da IES (ex.: USP, UFMG)
--   no_regiao             → região da IES
--   sg_uf                 → estado (ex.: SP, MG)
--   nu_ano_censo          → ano do censo
--   total_matriculados    → total de matriculados (mínimo: 100)
--   total_concluintes     → total de concluintes
--   trancamentos          → matrículas trancadas
--   desvinculados         → alunos desvinculados (evadidos)
--   taxa_conclusao_pct    → concluintes / matriculados * 100
--   taxa_evasao_pct       → (trancamentos + desvinculados) / matriculados * 100
-- ───────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_taxa_conclusao_ies AS
SELECT
    di.co_ies,
    di.no_ies,
    di.sg_ies,
    dr.no_regiao,
    du.sg_uf,
    dt.nu_ano_censo,
    SUM(f.qt_mat)               AS total_matriculados,
    SUM(f.qt_conc)              AS total_concluintes,
    SUM(f.qt_sit_trancada)      AS trancamentos,
    SUM(f.qt_sit_desvinculado)  AS desvinculados,
    ROUND(100.0 * SUM(f.qt_conc) / NULLIF(SUM(f.qt_mat), 0), 2) AS taxa_conclusao_pct,
    ROUND(100.0 * (SUM(f.qt_sit_trancada) + SUM(f.qt_sit_desvinculado))
        / NULLIF(SUM(f.qt_mat), 0), 2) AS taxa_evasao_pct
FROM fact_curso_metricas f
JOIN dim_ies       di ON di.id_ies       = f.id_ies
JOIN dim_tempo     dt ON dt.id_tempo     = f.id_tempo
JOIN dim_municipio dm ON dm.id_municipio = di.id_municipio
JOIN dim_uf        du ON du.id_uf        = dm.id_uf
JOIN dim_regiao    dr ON dr.id_regiao    = du.id_regiao
GROUP BY di.co_ies, di.no_ies, di.sg_ies, dr.no_regiao, du.sg_uf, dt.nu_ano_censo
HAVING SUM(f.qt_mat) > 100;
