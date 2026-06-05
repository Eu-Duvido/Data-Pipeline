"""
models/schema.py
─────────────────
Definição completa do Snowflake Schema do Data Warehouse.

Hierarquia geográfica (snowflake):
  dim_regiao → dim_uf → dim_municipio → dim_ies

Hierarquia CINE (snowflake):
  dim_area_geral → dim_area_especifica → dim_area_detalhada → dim_curso

Fatos:
  fact_curso_metricas  — métricas de vagas, inscrições, ingressantes,
                          matrículas e concluintes por curso/IES/ano.
  fact_ies_metricas    — métricas de docentes e técnicos por IES/ano.

Convenções:
  - PKs surrogate: id_* (BIGINT AUTO_INCREMENT)
  - FKs nomeadas explicitamente para facilitar debugging
  - Colunas QT_* são MEDIUMINT UNSIGNED (máx ~16 M) — suficiente para INEP
  - Colunas IN_* (flags) são TINYINT(1) / booleanas
"""
from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.mysql import JSON, MEDIUMINT, TINYINT
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base declarativa compartilhada por todos os modelos."""
    pass


# ═══════════════════════════════════════════════════════════════════════════════
# DIMENSÕES GEOGRÁFICAS (snowflake)
# ═══════════════════════════════════════════════════════════════════════════════

class DimRegiao(Base):
    """
    Nível 1 da hierarquia geográfica.
    Regiões do Brasil: Norte, Nordeste, Centro-Oeste, Sudeste, Sul.
    """
    __tablename__ = "dim_regiao"

    id_regiao  = Column(SmallInteger, primary_key=True, autoincrement=True)
    co_regiao  = Column(SmallInteger, nullable=False, unique=True, comment="Código IBGE da região")
    no_regiao  = Column(String(30),   nullable=False, comment="Nome da região")

    # Relacionamentos
    ufs = relationship("DimUF", back_populates="regiao")

    def __repr__(self) -> str:
        return f"<DimRegiao {self.co_regiao} – {self.no_regiao}>"


class DimUF(Base):
    """
    Nível 2 da hierarquia geográfica.
    Unidades Federativas (estados + DF).
    """
    __tablename__ = "dim_uf"

    id_uf      = Column(SmallInteger, primary_key=True, autoincrement=True)
    co_uf      = Column(SmallInteger, nullable=False, unique=True, comment="Código IBGE da UF")
    no_uf      = Column(String(50),   nullable=False)
    sg_uf      = Column(String(2),    nullable=False, comment="Sigla da UF (ex.: SP)")
    id_regiao  = Column(SmallInteger, ForeignKey("dim_regiao.id_regiao", name="fk_uf_regiao"), nullable=False)

    regiao     = relationship("DimRegiao", back_populates="ufs")
    municipios = relationship("DimMunicipio", back_populates="uf")

    __table_args__ = (
        Index("ix_uf_regiao", "id_regiao"),
    )

    def __repr__(self) -> str:
        return f"<DimUF {self.sg_uf}>"


class DimMunicipio(Base):
    """
    Nível 3 da hierarquia geográfica.
    Municípios brasileiros onde as IES estão sediadas.
    """
    __tablename__ = "dim_municipio"

    id_municipio = Column(Integer,      primary_key=True, autoincrement=True)
    co_municipio = Column(Integer,      nullable=False, unique=True, comment="Código IBGE do município")
    no_municipio = Column(String(100),  nullable=False)
    in_capital   = Column(Boolean,      nullable=True,  comment="1 se capital estadual")
    id_uf        = Column(SmallInteger, ForeignKey("dim_uf.id_uf", name="fk_municipio_uf"), nullable=False)

    uf           = relationship("DimUF", back_populates="municipios")
    ies          = relationship("DimIES", back_populates="municipio")

    __table_args__ = (
        Index("ix_municipio_uf", "id_uf"),
    )


class DimIES(Base):
    """
    Nível 4 da hierarquia geográfica.
    Instituições de Ensino Superior cadastradas no INEP.
    """
    __tablename__ = "dim_ies"

    id_ies                   = Column(Integer,    primary_key=True, autoincrement=True)
    co_ies                   = Column(Integer,    nullable=False, unique=True, comment="Código INEP da IES")
    no_ies                   = Column(String(255), nullable=True)
    sg_ies                   = Column(String(20),  nullable=True)
    tp_organizacao_academica = Column(TINYINT,    nullable=True,
                                      comment="1=Univ 2=CentroUniv 3=Faculdade 4=IF/CEFET 5=Especial")
    tp_rede                  = Column(TINYINT,    nullable=True, comment="1=Pública 2=Privada")
    tp_categoria_administrativa = Column(TINYINT, nullable=True,
                                         comment="1=Fed 2=Est 3=Mun 4=PrivComFins 5=PrivSemFins 7=Espec")
    in_comunitaria           = Column(Boolean,    nullable=True)
    in_confessional          = Column(Boolean,    nullable=True)
    no_mantenedora           = Column(String(255), nullable=True)
    co_mantenedora           = Column(Integer,    nullable=True)
    ds_endereco              = Column(String(255), nullable=True)
    ds_numero_endereco       = Column(String(20),  nullable=True)
    ds_complemento           = Column(String(100), nullable=True)
    no_bairro                = Column(String(100), nullable=True)
    nu_cep                   = Column(String(8),   nullable=True)
    id_municipio             = Column(Integer,    ForeignKey("dim_municipio.id_municipio",
                                                              name="fk_ies_municipio"), nullable=True)
    # Recursos de biblioteca
    in_acesso_portal_capes   = Column(Boolean, nullable=True)
    in_repositorio_institucional = Column(Boolean, nullable=True)
    qt_periodico_eletronico  = Column(Integer, nullable=True)
    qt_livro_eletronico      = Column(Integer, nullable=True)

    municipio = relationship("DimMunicipio", back_populates="ies")
    cursos    = relationship("DimCurso", back_populates="ies")
    metricas_ies = relationship("FactIESMetricas", back_populates="ies")
    metricas_curso = relationship("FactCursoMetricas", back_populates="ies")

    __table_args__ = (
        Index("ix_ies_municipio", "id_municipio"),
        Index("ix_ies_tp_rede", "tp_rede"),
        Index("ix_ies_tp_org", "tp_organizacao_academica"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# DIMENSÕES CINE (snowflake – 3 níveis)
# ═══════════════════════════════════════════════════════════════════════════════

class DimAreaGeral(Base):
    """
    Nível 1 da hierarquia CINE-Brasil.
    Ex.: 00 – Programas básicos, 01 – Educação, 04 – Negócios...
    """
    __tablename__ = "dim_area_geral"

    id_area_geral  = Column(SmallInteger, primary_key=True, autoincrement=True)
    co_area_geral  = Column(SmallInteger, nullable=False, unique=True)
    no_area_geral  = Column(String(100),  nullable=False)

    areas_especificas = relationship("DimAreaEspecifica", back_populates="area_geral")

    def __repr__(self) -> str:
        return f"<DimAreaGeral {self.co_area_geral} – {self.no_area_geral}>"


class DimAreaEspecifica(Base):
    """
    Nível 2 da hierarquia CINE-Brasil.
    Subdivide a área geral em categorias mais granulares.
    """
    __tablename__ = "dim_area_especifica"

    id_area_especifica = Column(SmallInteger, primary_key=True, autoincrement=True)
    co_area_especifica = Column(SmallInteger, nullable=False, unique=True)
    no_area_especifica = Column(String(150),  nullable=False)
    id_area_geral      = Column(SmallInteger,
                                ForeignKey("dim_area_geral.id_area_geral",
                                           name="fk_especifica_geral"),
                                nullable=False)

    area_geral     = relationship("DimAreaGeral",    back_populates="areas_especificas")
    areas_detalhadas = relationship("DimAreaDetalhada", back_populates="area_especifica")

    __table_args__ = (Index("ix_area_esp_geral", "id_area_geral"),)


class DimAreaDetalhada(Base):
    """
    Nível 3 da hierarquia CINE-Brasil.
    Classificação mais granular — vinculada diretamente aos cursos.
    """
    __tablename__ = "dim_area_detalhada"

    id_area_detalhada = Column(SmallInteger, primary_key=True, autoincrement=True)
    co_area_detalhada = Column(Integer,      nullable=False, unique=True)
    no_area_detalhada = Column(String(200),  nullable=False)
    id_area_especifica = Column(SmallInteger,
                                ForeignKey("dim_area_especifica.id_area_especifica",
                                           name="fk_detalhada_especifica"),
                                nullable=False)

    area_especifica = relationship("DimAreaEspecifica", back_populates="areas_detalhadas")
    cursos          = relationship("DimCurso",          back_populates="area_detalhada")

    __table_args__ = (Index("ix_area_det_esp", "id_area_especifica"),)


# ═══════════════════════════════════════════════════════════════════════════════
# DIMENSÃO CURSO
# ═══════════════════════════════════════════════════════════════════════════════

class DimCurso(Base):
    """
    Cursos de graduação e sequenciais registrados no INEP.
    Vincula IES + área CINE detalhada.
    """
    __tablename__ = "dim_curso"

    id_curso          = Column(BigInteger,  primary_key=True, autoincrement=True)
    co_curso          = Column(BigInteger,  nullable=False, comment="Código INEP do curso")
    no_curso          = Column(String(255), nullable=True)
    no_cine_rotulo    = Column(String(255), nullable=True)
    co_cine_rotulo    = Column(String(30),  nullable=True)
    tp_grau_academico = Column(TINYINT,    nullable=True,
                                comment="1=Bacharelado 2=Licenciatura 3=Tecnológico 4=Não-aplica")
    in_gratuito       = Column(Boolean,    nullable=True)
    tp_modalidade_ensino = Column(TINYINT, nullable=True,
                                   comment="1=Presencial 2=EAD")
    tp_nivel_academico = Column(TINYINT,  nullable=True,
                                comment="1=Graduação 2=Sequencial")
    tp_dimensao       = Column(TINYINT,   nullable=True)
    id_area_detalhada = Column(SmallInteger,
                                ForeignKey("dim_area_detalhada.id_area_detalhada",
                                           name="fk_curso_area"),
                                nullable=True)
    id_ies            = Column(Integer,
                                ForeignKey("dim_ies.id_ies", name="fk_curso_ies"),
                                nullable=True)

    area_detalhada  = relationship("DimAreaDetalhada", back_populates="cursos")
    ies             = relationship("DimIES",            back_populates="cursos")
    metricas        = relationship("FactCursoMetricas", back_populates="curso")

    __table_args__ = (
        UniqueConstraint("co_curso", "id_ies", name="uq_curso_ies"),
        Index("ix_curso_area",     "id_area_detalhada"),
        Index("ix_curso_ies",      "id_ies"),
        Index("ix_curso_modalidade", "tp_modalidade_ensino"),
        Index("ix_curso_grau",     "tp_grau_academico"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# DIMENSÃO TEMPO
# ═══════════════════════════════════════════════════════════════════════════════

class DimTempo(Base):
    """
    Dimensão temporal do censo INEP (granularidade anual).
    """
    __tablename__ = "dim_tempo"

    id_tempo      = Column(SmallInteger, primary_key=True, autoincrement=True)
    nu_ano_censo  = Column(SmallInteger, nullable=False, unique=True)
    dt_referencia = Column(Date,         nullable=True,  comment="31/12/{ano}")
    ds_decada     = Column(String(10),   nullable=True,  comment="Ex.: '2020s'")
    in_par        = Column(Boolean,      nullable=True,  comment="True se ano par")

    metricas_curso = relationship("FactCursoMetricas", back_populates="tempo")
    metricas_ies   = relationship("FactIESMetricas",   back_populates="tempo")

    def __repr__(self) -> str:
        return f"<DimTempo {self.nu_ano_censo}>"


# ═══════════════════════════════════════════════════════════════════════════════
# FATO: MÉTRICAS DE CURSO
# ═══════════════════════════════════════════════════════════════════════════════

def _qt(name: str, comment: str = "") -> Column:
    """Atalho para colunas de quantidade (MEDIUMINT UNSIGNED, default 0)."""
    return Column(MEDIUMINT(unsigned=True), nullable=False, default=0, comment=comment, name=name)


class FactCursoMetricas(Base):
    """
    Tabela fato principal.
    Agrega todas as métricas de vagas, inscrições, ingressantes,
    matrículas, concluintes e situações por (curso × IES × ano).

    Granularidade: 1 linha = 1 curso em 1 IES em 1 ano.
    """
    __tablename__ = "fact_curso_metricas"

    id_fact   = Column(BigInteger,  primary_key=True, autoincrement=True)
    id_curso  = Column(BigInteger,  ForeignKey("dim_curso.id_curso",  name="fk_fact_curso"),  nullable=False)
    id_ies    = Column(Integer,     ForeignKey("dim_ies.id_ies",       name="fk_fact_ies"),    nullable=False)
    id_tempo  = Column(SmallInteger, ForeignKey("dim_tempo.id_tempo",  name="fk_fact_tempo"),  nullable=False)

    # ── Vagas ────────────────────────────────────────────────────────────────
    qt_curso          = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_vg_total       = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_vg_total_diurno= Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_vg_total_noturno=Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_vg_total_ead   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_vg_nova        = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_vg_remanesc    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Inscritos ────────────────────────────────────────────────────────────
    qt_inscrito_total       = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_insc_vg_nova         = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_insc_proc_seletivo   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Ingressantes – totais ────────────────────────────────────────────────
    qt_ing      = Column(MEDIUMINT(unsigned=True), nullable=False, default=0, comment="Total de ingressantes")
    qt_ing_fem  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_masc = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Ingressantes – período ───────────────────────────────────────────────
    qt_ing_diurno  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_noturno = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Ingressantes – tipo de seleção ───────────────────────────────────────
    qt_ing_vestibular          = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_enem                = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_avaliacao_seriada   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_selecao_simplifica  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Ingressantes – faixa etária ──────────────────────────────────────────
    qt_ing_0_17   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_18_24  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_25_29  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_30_34  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_35_39  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_40_49  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_50_59  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_60_mais= Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Ingressantes – raça/cor ──────────────────────────────────────────────
    qt_ing_branca   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_preta    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_parda    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_amarela  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_indigena = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_cornd    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0, comment="Cor não declarada")

    # ── Matrículas – totais ──────────────────────────────────────────────────
    qt_mat      = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_fem  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_masc = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_diurno  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_noturno = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Matrículas – faixa etária ────────────────────────────────────────────
    qt_mat_18_24  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_25_29  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_30_34  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_35_39  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_40_49  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Matrículas – raça/cor ────────────────────────────────────────────────
    qt_mat_branca   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_preta    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_parda    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_amarela  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_indigena = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_cornd    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Concluintes – totais ─────────────────────────────────────────────────
    qt_conc      = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_fem  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_masc = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Concluintes – raça/cor ───────────────────────────────────────────────
    qt_conc_branca   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_preta    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_parda    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_amarela  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_indigena = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_conc_cornd    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Situações ────────────────────────────────────────────────────────────
    qt_sit_trancada    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_sit_desvinculado= Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_sit_transferido = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_sit_falecido    = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Reserva de vagas ─────────────────────────────────────────────────────
    qt_ing_reserva_vaga  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_rvredepublica = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_rvppi         = Column(MEDIUMINT(unsigned=True), nullable=False, default=0, comment="Preto/Pardo/Indígena")
    qt_ing_rvquilo       = Column(MEDIUMINT(unsigned=True), nullable=False, default=0, comment="Quilombola")
    qt_ing_rvpdef        = Column(MEDIUMINT(unsigned=True), nullable=False, default=0, comment="PcD")

    # ── Financiamento ────────────────────────────────────────────────────────
    qt_ing_financ   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_fies     = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_prounii  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_prounip  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_financ   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_fies     = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_prounii  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_prounip  = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # ── Apoio e atividades ───────────────────────────────────────────────────
    qt_apoio_social           = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ing_apoio_social       = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_apoio_social       = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_ativ_extracurricular   = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)
    qt_mat_ativ_extracurricular = Column(MEDIUMINT(unsigned=True), nullable=False, default=0)

    # Relacionamentos
    curso = relationship("DimCurso", back_populates="metricas")
    ies   = relationship("DimIES",   back_populates="metricas_curso")
    tempo = relationship("DimTempo", back_populates="metricas_curso")

    __table_args__ = (
        UniqueConstraint("id_curso", "id_ies", "id_tempo", name="uq_fact_curso_tempo"),
        Index("ix_fact_ies",   "id_ies"),
        Index("ix_fact_tempo", "id_tempo"),
        Index("ix_fact_curso", "id_curso"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# FATO: MÉTRICAS DE IES
# ═══════════════════════════════════════════════════════════════════════════════

class FactIESMetricas(Base):
    """
    Métricas de pessoal (docentes e técnicos) e infraestrutura por IES/ano.
    Fonte: MICRODADOS_ED_SUP_IES_2024.CSV
    Granularidade: 1 linha = 1 IES em 1 ano.
    """
    __tablename__ = "fact_ies_metricas"

    id_fact  = Column(BigInteger,  primary_key=True, autoincrement=True)
    id_ies   = Column(Integer,     ForeignKey("dim_ies.id_ies",    name="fk_ies_fact_ies"),   nullable=False)
    id_tempo = Column(SmallInteger, ForeignKey("dim_tempo.id_tempo", name="fk_ies_fact_tempo"), nullable=False)

    # ── Técnicos ─────────────────────────────────────────────────────────────
    qt_tec_total          = Column(Integer, nullable=False, default=0)
    qt_tec_fundamental_incomp_fem  = Column(Integer, nullable=False, default=0)
    qt_tec_fundamental_incomp_masc = Column(Integer, nullable=False, default=0)
    qt_tec_fundamental_comp_fem    = Column(Integer, nullable=False, default=0)
    qt_tec_fundamental_comp_masc   = Column(Integer, nullable=False, default=0)
    qt_tec_medio_fem      = Column(Integer, nullable=False, default=0)
    qt_tec_medio_masc     = Column(Integer, nullable=False, default=0)
    qt_tec_superior_fem   = Column(Integer, nullable=False, default=0)
    qt_tec_superior_masc  = Column(Integer, nullable=False, default=0)
    qt_tec_especializacao_fem  = Column(Integer, nullable=False, default=0)
    qt_tec_especializacao_masc = Column(Integer, nullable=False, default=0)
    qt_tec_mestrado_fem   = Column(Integer, nullable=False, default=0)
    qt_tec_mestrado_masc  = Column(Integer, nullable=False, default=0)
    qt_tec_doutorado_fem  = Column(Integer, nullable=False, default=0)
    qt_tec_doutorado_masc = Column(Integer, nullable=False, default=0)

    # ── Docentes – totais ────────────────────────────────────────────────────
    qt_doc_total       = Column(Integer, nullable=False, default=0)
    qt_doc_exe         = Column(Integer, nullable=False, default=0, comment="Em exercício")
    qt_doc_ex_femi     = Column(Integer, nullable=False, default=0)
    qt_doc_ex_masc     = Column(Integer, nullable=False, default=0)

    # ── Docentes – titulação ─────────────────────────────────────────────────
    qt_doc_ex_sem_grad = Column(Integer, nullable=False, default=0)
    qt_doc_ex_grad     = Column(Integer, nullable=False, default=0)
    qt_doc_ex_esp      = Column(Integer, nullable=False, default=0)
    qt_doc_ex_mest     = Column(Integer, nullable=False, default=0)
    qt_doc_ex_dout     = Column(Integer, nullable=False, default=0)

    # ── Docentes – regime de trabalho ────────────────────────────────────────
    qt_doc_ex_int      = Column(Integer, nullable=False, default=0, comment="Integral")
    qt_doc_ex_int_de   = Column(Integer, nullable=False, default=0, comment="Integral + DE")
    qt_doc_ex_int_sem_de = Column(Integer, nullable=False, default=0)
    qt_doc_ex_parc     = Column(Integer, nullable=False, default=0, comment="Parcial")
    qt_doc_ex_hor      = Column(Integer, nullable=False, default=0, comment="Horista")

    # ── Docentes – faixa etária ──────────────────────────────────────────────
    qt_doc_ex_0_29    = Column(Integer, nullable=False, default=0)
    qt_doc_ex_30_34   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_35_39   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_40_44   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_45_49   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_50_54   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_55_59   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_60_mais = Column(Integer, nullable=False, default=0)

    # ── Docentes – raça/cor ──────────────────────────────────────────────────
    qt_doc_ex_branca   = Column(Integer, nullable=False, default=0)
    qt_doc_ex_preta    = Column(Integer, nullable=False, default=0)
    qt_doc_ex_parda    = Column(Integer, nullable=False, default=0)
    qt_doc_ex_amarela  = Column(Integer, nullable=False, default=0)
    qt_doc_ex_indigena = Column(Integer, nullable=False, default=0)
    qt_doc_ex_cor_nd   = Column(Integer, nullable=False, default=0)

    # ── Docentes – nacionalidade / deficiência ───────────────────────────────
    qt_doc_ex_bra            = Column(Integer, nullable=False, default=0)
    qt_doc_ex_est            = Column(Integer, nullable=False, default=0)
    qt_doc_ex_com_deficiencia= Column(Integer, nullable=False, default=0)

    # Relacionamentos
    ies   = relationship("DimIES",   back_populates="metricas_ies")
    tempo = relationship("DimTempo", back_populates="metricas_ies")

    __table_args__ = (
        UniqueConstraint("id_ies", "id_tempo", name="uq_fact_ies_tempo"),
        Index("ix_ies_fact_tempo", "id_tempo"),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# AI INSIGHTS — resultados gerados pelo StudentInsightEngine
# ═══════════════════════════════════════════════════════════════════════════════

class AiInsight(Base):
    """
    Armazena os insights personalizados gerados pelo motor de IA para cada
    combinação de perfil de usuário (curso × região × modalidade).

    Granularidade: 1 linha = 1 insight gerado para 1 perfil em 1 momento.

    O campo dados_grafico (JSON) contém as séries prontas para o front-end
    renderizar gráficos sem precisar recalcular nada.
    """
    __tablename__ = "ai_insights"

    id_insight     = Column(BigInteger,    primary_key=True, autoincrement=True)

    # ── Perfil do usuário que gerou o insight ─────────────────────────────────
    no_curso       = Column(String(255),   nullable=False, comment="Curso do usuário")
    no_area_geral  = Column(String(255),   nullable=False, comment="Área CINE geral")
    no_regiao      = Column(String(50),    nullable=False, comment="Região do usuário")
    tp_modalidade  = Column(TINYINT,       nullable=False, comment="1=Presencial 2=EAD")
    nu_ano_censo   = Column(SmallInteger,  nullable=True,  comment="Ano de referência do censo")

    # ── Conteúdo do insight ───────────────────────────────────────────────────
    tipo           = Column(String(50),    nullable=False,
                            comment="competitividade | conclusao | modalidade")
    titulo         = Column(String(255),   nullable=False)
    descricao      = Column(Text,          nullable=False)
    valor_destaque = Column(Numeric(8, 2), nullable=False, comment="Número principal do card")
    unidade        = Column(String(100),   nullable=False, comment="Ex.: '% de ocupação'")
    interpretacao  = Column(Text,          nullable=False, comment="Texto motivacional da IA")
    dados_grafico  = Column(JSON,          nullable=False, comment="Séries para o front renderizar")
    nivel          = Column(String(10),    nullable=False,
                            comment="alto | medio | baixo — define a cor do card no front")

    # ── Metadados ─────────────────────────────────────────────────────────────
    dt_geracao     = Column(DateTime, nullable=False, server_default=func.now(),
                            comment="Timestamp de quando o insight foi gerado")

    __table_args__ = (
        # Permite buscar todos os insights de um perfil específico rapidamente
        Index("ix_ai_perfil",    "no_curso", "no_regiao", "tp_modalidade"),
        Index("ix_ai_tipo",      "tipo"),
        Index("ix_ai_nivel",     "nivel"),
        Index("ix_ai_dt_geracao","dt_geracao"),
    )
