-- ─────────────────────────────────────────────────────────────────────────────
-- study_challenge_dw — DDL manual (alternativa ao SQLAlchemy create_all)
-- Snowflake Schema | MySQL 8.0+
-- ─────────────────────────────────────────────────────────────────────────────

CREATE DATABASE IF NOT EXISTS study_challenge_dw
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE study_challenge_dw;

-- ═══════════════════════════════════════════════════════════════════════════════
-- DIMENSÕES GEOGRÁFICAS
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_regiao (
    id_regiao  SMALLINT      NOT NULL AUTO_INCREMENT,
    co_regiao  SMALLINT      NOT NULL COMMENT 'Código IBGE da região',
    no_regiao  VARCHAR(30)   NOT NULL,
    PRIMARY KEY (id_regiao),
    UNIQUE KEY uq_regiao (co_regiao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_uf (
    id_uf      SMALLINT      NOT NULL AUTO_INCREMENT,
    co_uf      SMALLINT      NOT NULL,
    no_uf      VARCHAR(50)   NOT NULL,
    sg_uf      VARCHAR(2)    NOT NULL,
    id_regiao  SMALLINT      NOT NULL,
    PRIMARY KEY (id_uf),
    UNIQUE KEY uq_uf (co_uf),
    KEY ix_uf_regiao (id_regiao),
    CONSTRAINT fk_uf_regiao FOREIGN KEY (id_regiao) REFERENCES dim_regiao (id_regiao)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_municipio (
    id_municipio INT          NOT NULL AUTO_INCREMENT,
    co_municipio INT          NOT NULL,
    no_municipio VARCHAR(100) NOT NULL,
    in_capital   TINYINT(1)   DEFAULT NULL,
    id_uf        SMALLINT     NOT NULL,
    PRIMARY KEY (id_municipio),
    UNIQUE KEY uq_municipio (co_municipio),
    KEY ix_municipio_uf (id_uf),
    CONSTRAINT fk_municipio_uf FOREIGN KEY (id_uf) REFERENCES dim_uf (id_uf)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS dim_ies (
    id_ies                      INT           NOT NULL AUTO_INCREMENT,
    co_ies                      INT           NOT NULL,
    no_ies                      VARCHAR(255)  DEFAULT NULL,
    sg_ies                      VARCHAR(20)   DEFAULT NULL,
    tp_organizacao_academica    TINYINT       DEFAULT NULL,
    tp_rede                     TINYINT       DEFAULT NULL,
    tp_categoria_administrativa TINYINT       DEFAULT NULL,
    in_comunitaria              TINYINT(1)    DEFAULT NULL,
    in_confessional             TINYINT(1)    DEFAULT NULL,
    no_mantenedora              VARCHAR(255)  DEFAULT NULL,
    co_mantenedora              INT           DEFAULT NULL,
    ds_endereco                 VARCHAR(255)  DEFAULT NULL,
    ds_numero_endereco          VARCHAR(20)   DEFAULT NULL,
    ds_complemento              VARCHAR(100)  DEFAULT NULL,
    no_bairro                   VARCHAR(100)  DEFAULT NULL,
    nu_cep                      VARCHAR(8)    DEFAULT NULL,
    id_municipio                INT           DEFAULT NULL,
    in_acesso_portal_capes      TINYINT(1)    DEFAULT NULL,
    in_repositorio_institucional TINYINT(1)   DEFAULT NULL,
    qt_periodico_eletronico     INT           DEFAULT NULL,
    qt_livro_eletronico         INT           DEFAULT NULL,
    PRIMARY KEY (id_ies),
    UNIQUE KEY uq_ies (co_ies),
    KEY ix_ies_municipio (id_municipio),
    KEY ix_ies_tp_rede (tp_rede),
    KEY ix_ies_tp_org (tp_organizacao_academica),
    CONSTRAINT fk_ies_municipio FOREIGN KEY (id_municipio) REFERENCES dim_municipio (id_municipio)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ═══════════════════════════════════════════════════════════════════════════════
-- DIMENSÕES CINE
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_area_geral (
    id_area_geral  SMALLINT     NOT NULL AUTO_INCREMENT,
    co_area_geral  SMALLINT     NOT NULL,
    no_area_geral  VARCHAR(100) NOT NULL,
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

-- ═══════════════════════════════════════════════════════════════════════════════
-- DIMENSÃO CURSO
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_curso (
    id_curso             BIGINT       NOT NULL AUTO_INCREMENT,
    co_curso             BIGINT       NOT NULL,
    no_curso             VARCHAR(255) DEFAULT NULL,
    no_cine_rotulo       VARCHAR(255) DEFAULT NULL,
    co_cine_rotulo       VARCHAR(30)  DEFAULT NULL,
    tp_grau_academico    TINYINT      DEFAULT NULL,
    in_gratuito          TINYINT(1)   DEFAULT NULL,
    tp_modalidade_ensino TINYINT      DEFAULT NULL,
    tp_nivel_academico   TINYINT      DEFAULT NULL,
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

-- ═══════════════════════════════════════════════════════════════════════════════
-- DIMENSÃO TEMPO
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS dim_tempo (
    id_tempo      SMALLINT   NOT NULL AUTO_INCREMENT,
    nu_ano_censo  SMALLINT   NOT NULL,
    dt_referencia DATE       DEFAULT NULL,
    ds_decada     VARCHAR(10)DEFAULT NULL,
    in_par        TINYINT(1) DEFAULT NULL,
    PRIMARY KEY (id_tempo),
    UNIQUE KEY uq_tempo_ano (nu_ano_censo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ═══════════════════════════════════════════════════════════════════════════════
-- FATO: MÉTRICAS DE CURSO
-- ═══════════════════════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS fact_curso_metricas (
    id_fact                    BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    id_curso                   BIGINT          NOT NULL,
    id_ies                     INT             NOT NULL,
    id_tempo                   SMALLINT        NOT NULL,
    -- Vagas
    qt_curso                   MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total_diurno         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total_noturno        MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_total_ead            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_nova                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_vg_remanesc             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Inscritos
    qt_inscrito_total          MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_insc_vg_nova            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_insc_proc_seletivo      MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Ingressantes
    qt_ing                     MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_fem                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_masc                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_diurno              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_noturno             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_vestibular          MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_enem                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_avaliacao_seriada   MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_selecao_simplifica  MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_0_17                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_18_24               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_25_29               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_30_34               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_35_39               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_40_49               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_50_59               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_60_mais             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_branca              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_preta               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_parda               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_amarela             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_indigena            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_cornd               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Matrículas
    qt_mat                     MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_fem                 MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_masc                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_diurno              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_noturno             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_18_24               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_25_29               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_30_34               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_35_39               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_40_49               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_branca              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_preta               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_parda               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_amarela             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_indigena            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_cornd               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Concluintes
    qt_conc                    MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_fem                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_masc               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_branca             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_preta              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_parda              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_amarela            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_indigena           MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_conc_cornd              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Situações
    qt_sit_trancada            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_sit_desvinculado        MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_sit_transferido         MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_sit_falecido            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Reserva de vagas
    qt_ing_reserva_vaga        MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvredepublica       MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvppi               MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvquilo             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_rvpdef              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Financiamento
    qt_ing_financ              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_fies                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_prounii             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_prounip             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_financ              MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_fies                MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_prounii             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_prounip             MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    -- Apoio
    qt_apoio_social            MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ing_apoio_social        MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_mat_apoio_social        MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
    qt_ativ_extracurricular    MEDIUMINT UNSIGNED NOT NULL DEFAULT 0,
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
