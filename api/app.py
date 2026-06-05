"""
api/app.py
───────────
API REST do Study Challenge DW.

Expõe os dados das views para que o back-end consuma e envie ao Gemini
(ou qualquer IA) para geração de insights personalizados.

Rodar:
    cd study_challenge_etl
    uvicorn api.app:app --reload --port 8000

Documentação automática (Swagger):
    http://localhost:8000/docs
"""
from __future__ import annotations

from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from etl.load import build_engine
from insights.queries import InsightEngine

# ─────────────────────────────────────────────────────────────────────────────
# App
# ─────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Study Challenge DW API",
    description="Dados do Censo INEP 2024 prontos para geração de insights via IA.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Engine compartilhado (criado uma vez na inicialização)
_engine = None

def get_engine():
    global _engine
    if _engine is None:
        _engine = build_engine()
    return _engine

def get_insight_engine() -> InsightEngine:
    return InsightEngine(get_engine())


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints de dados para o Gemini gerar insights
# ─────────────────────────────────────────────────────────────────────────────

@app.get(
    "/insights/dados-perfil",
    summary="Dados do DW para geração de insight pelo Gemini",
    description="""
Retorna todos os dados necessários para o back-end gerar insights com IA.

**Como usar no back-end:**
1. Chamar este endpoint com o perfil do usuário
2. Pegar o JSON retornado
3. Montar o prompt: *"Dado esses dados do censo brasileiro: {json}, gere 3 insights..."*
4. Enviar para o Gemini
5. Salvar a resposta em `ai_insights`
    """,
    tags=["Insights"],
)
def dados_para_insight(
    no_curso:     str = Query(...,  description="Nome do curso. Ex: Administração"),
    no_regiao:    str = Query(...,  description="Região. Ex: Sudeste"),
    tp_modalidade: int = Query(1,   description="1 = Presencial | 2 = EAD"),
    no_area_geral: str = Query("",  description="Área CINE geral (opcional)"),
):
    """
    Retorna um JSON com os dados das 4 views relevantes para o perfil informado.
    O back-end pega esse JSON, monta o prompt e envia pro Gemini.
    """
    ie = get_insight_engine()

    try:
        # ── 1. Dados do curso na área ─────────────────────────────────────────
        df_curso = ie._query(
            """
            SELECT no_curso, no_area_geral, no_area_especifica,
                   total_ingressantes, total_vagas, total_matriculados,
                   total_concluintes, num_ies_ofertantes, pct_conclusao
            FROM   vw_ranking_cursos_area
            WHERE  no_curso = :curso
            LIMIT  1
            """,
            {"curso": no_curso},
        )

        # ── 2. Curso na região do usuário ─────────────────────────────────────
        df_regiao = ie._query(
            """
            SELECT no_regiao, no_curso, no_area_geral,
                   total_ingressantes, total_matriculados, total_concluintes,
                   total_vagas, pct_conclusao, pct_ocupacao_vagas, rank_na_regiao
            FROM   vw_ranking_cursos_regiao
            WHERE  no_curso  = :curso
              AND  no_regiao = :regiao
            LIMIT  1
            """,
            {"curso": no_curso, "regiao": no_regiao},
        )

        # ── 3. EAD vs Presencial na região ────────────────────────────────────
        df_modalidade = ie._query(
            """
            SELECT modalidade, total_matriculados,
                   total_ingressantes, total_concluintes, num_cursos
            FROM   vw_ead_vs_presencial
            WHERE  no_regiao = :regiao
            ORDER  BY total_matriculados DESC
            """,
            {"regiao": no_regiao},
        )

        # ── 4. KPIs nacionais ─────────────────────────────────────────────────
        df_resumo = ie._query(
            "SELECT * FROM vw_resumo_geral ORDER BY nu_ano_censo DESC LIMIT 1",
            {},
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao consultar o DW: {str(e)}")

    modalidade_label = "Presencial" if tp_modalidade == 1 else "EAD"

    return {
        "perfil_usuario": {
            "no_curso":       no_curso,
            "no_area_geral":  no_area_geral or "não informada",
            "no_regiao":      no_regiao,
            "tp_modalidade":  tp_modalidade,
            "modalidade":     modalidade_label,
        },
        "dados_curso_nacional":   df_curso.to_dict(orient="records"),
        "dados_curso_na_regiao":  df_regiao.to_dict(orient="records"),
        "ead_vs_presencial":      df_modalidade.to_dict(orient="records"),
        "kpis_censo_nacional":    df_resumo.to_dict(orient="records"),
        "prompt_sugerido": (
            f"Você é um coach de estudos. Com base nos dados reais do Censo da "
            f"Educação Superior Brasileira (INEP 2024) abaixo, gere exatamente 3 insights "
            f"personalizados e motivadores para um estudante do curso de {no_curso} "
            f"na região {no_regiao} na modalidade {modalidade_label}. "
            f"Cite os números dos dados. Responda em JSON com a estrutura: "
            f'[{{"tipo": "competitividade|conclusao|modalidade", '
            f'"titulo": "...", "descricao": "...", '
            f'"valor_destaque": 0.0, "unidade": "...", '
            f'"interpretacao": "...", "nivel": "alto|medio|baixo"}}]'
        ),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Endpoints auxiliares (o front pode usar direto nas dashboards)
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/resumo-geral", summary="KPIs nacionais do Censo", tags=["Dashboards"])
def resumo_geral(ano: int = Query(None, description="Ano do censo. Ex: 2024")):
    return get_insight_engine().resumo_geral(ano=ano).to_dict(orient="records")


@app.get("/ranking/cursos/regiao", summary="Top cursos por região", tags=["Dashboards"])
def ranking_cursos_regiao(
    regiao: str = Query(None, description="Ex: Sudeste"),
    top_n:  int = Query(10,   description="Quantos cursos retornar"),
    ano:    int = Query(None, description="Ano do censo"),
):
    return get_insight_engine().ranking_cursos_por_regiao(
        regiao=regiao, top_n=top_n, ano=ano
    ).to_dict(orient="records")


@app.get("/ranking/cursos/area", summary="Top cursos por área CINE", tags=["Dashboards"])
def ranking_cursos_area(
    area_geral: str = Query(None, description="Ex: Engenharia, produção e construção"),
    top_n:      int = Query(10,   description="Quantos cursos retornar"),
):
    return get_insight_engine().ranking_cursos_por_area(
        area_geral=area_geral, top_n=top_n
    ).to_dict(orient="records")


@app.get("/demografico/genero", summary="Distribuição de gênero dos ingressantes", tags=["Dashboards"])
def demografico_genero(
    ano:       int = Query(None, description="Ano do censo"),
    modalidade: int = Query(None, description="1=Presencial | 2=EAD"),
):
    return get_insight_engine().distribuicao_genero(
        ano=ano, modalidade=modalidade
    ).to_dict(orient="records")


@app.get("/demografico/raca", summary="Distribuição racial dos ingressantes", tags=["Dashboards"])
def demografico_raca(
    regiao: str = Query(None, description="Ex: Norte"),
    ano:    int = Query(None, description="Ano do censo"),
):
    return get_insight_engine().distribuicao_racial(
        regiao=regiao, ano=ano
    ).to_dict(orient="records")


@app.get("/demografico/etaria", summary="Pirâmide etária dos ingressantes", tags=["Dashboards"])
def demografico_etaria(
    area_geral: str = Query(None, description="Área CINE geral"),
    ano:        int = Query(None, description="Ano do censo"),
):
    return get_insight_engine().distribuicao_etaria(
        area_geral=area_geral, ano=ano
    ).to_dict(orient="records")


@app.get("/ead-vs-presencial", summary="Comparativo EAD × Presencial por região", tags=["Dashboards"])
def ead_vs_presencial(ano: int = Query(None, description="Ano do censo")):
    return get_insight_engine().ead_vs_presencial(ano=ano).to_dict(orient="records")


@app.get("/taxa-conclusao/ies", summary="Ranking de IES por taxa de conclusão", tags=["Dashboards"])
def taxa_conclusao_ies(
    uf:    str = Query(None, description="Sigla do estado. Ex: SP"),
    ano:   int = Query(None, description="Ano do censo"),
    top_n: int = Query(20,   description="Quantas IES retornar"),
):
    return get_insight_engine().taxa_conclusao_ies(
        uf=uf, ano=ano, top_n=top_n
    ).to_dict(orient="records")


@app.get("/ai-insights", summary="Insights gerados por IA salvos no banco", tags=["Insights"])
def listar_ai_insights(
    no_curso:  str = Query(None, description="Filtrar por curso"),
    no_regiao: str = Query(None, description="Filtrar por região"),
    tipo:      str = Query(None, description="competitividade | conclusao | modalidade"),
    limit:     int = Query(20,   description="Máximo de registros"),
):
    """Retorna os insights já gerados pelo Gemini e salvos no banco."""
    ie = get_insight_engine()

    sql = "SELECT * FROM ai_insights WHERE 1=1"
    params: dict = {}
    if no_curso:
        sql += " AND no_curso = :curso"
        params["curso"] = no_curso
    if no_regiao:
        sql += " AND no_regiao = :regiao"
        params["regiao"] = no_regiao
    if tipo:
        sql += " AND tipo = :tipo"
        params["tipo"] = tipo
    sql += " ORDER BY dt_geracao DESC LIMIT :limit"
    params["limit"] = limit

    from sqlalchemy import text
    try:
        import pandas as pd
        with get_engine().connect() as conn:
            df = pd.read_sql(text(sql), conn, params=params)
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health", summary="Health check", tags=["Sistema"])
def health():
    return {"status": "ok", "banco": "conectado"}
