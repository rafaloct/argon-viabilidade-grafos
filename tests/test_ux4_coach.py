"""Testes do coach contextual determinístico — UX-4 (Camada A, vault doc 22).

Contrato auditável de ``src/coach.py`` + endpoints + painel da SPA:

1. os 7 nós-raiz de ``detect_missing_human_inputs`` têm template completo
   (titulo, etapa 1–6, por_que, o_que_fazer, documento, exemplo);
2. ``build_insights`` devolve ``insights`` por nó pendente,
   ``alertas_integridade`` por campo REQUIRES_CONFIRMATION e
   ``insights_kpi`` determinísticos do resultado de ``/projects/evaluate``;
3. ``POST /coach/insights`` e ``GET /coach/templates`` expõem o serviço;
4. ``/projects/evaluate`` inclui ``missing_human_nodes`` (o estado do DAG
   que o coach consome) na resposta;
5. cobertura obrigatória: painel ``#coachPanel`` + JS ``coachRefresh`` +
   classes ``.coach-*`` constam em ``src/static_index.html``.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import coach
from src.api import app
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    detect_missing_human_inputs,
)

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


# Inputs que resolvem os 7 nós-raiz sem cair no guard de contaminação
# (produto = caso-base Charque → nenhum REQUIRES_CONFIRMATION).
INPUTS_COMPLETOS = {
    "cnpj_ou_cpf": "00.000.000/0001-91",
    "produto_principal": "Charque (kg)",
    "capacidade_instalada_anual_kg": 2_000_000,
    "preco_venda_principal_kg": 2.20,
    "coeficientes_insumos": {"coef_materia_prima_por_kg": 1.54},
    "orcamento_capex": {"maquinas_equipamentos_total_rs": 78_623.50},
    "quadro_pessoal": {"folha_direta_anual_rs": 29_900.0},
}


# --- integridade do mapa de templates ---------------------------------------


def test_templates_cobrem_os_sete_nos_raiz():
    nos_detector = {m["node_id"] for m in detect_missing_human_inputs({})}
    assert set(coach.NODE_TEMPLATES) == nos_detector
    assert len(coach.NODE_TEMPLATES) == 7


def test_todo_template_completo_e_etapa_valida():
    for node_id, t in coach.NODE_TEMPLATES.items():
        assert t.node_id == node_id
        assert t.etapa in coach.WIZARD_STAGES, f"{node_id}: etapa {t.etapa} inválida"
        for nome, texto in (
            ("titulo", t.titulo),
            ("por_que", t.por_que),
            ("o_que_fazer", t.o_que_fazer),
            ("documento", t.documento),
            ("exemplo", t.exemplo),
        ):
            assert texto.strip(), f"{node_id}: {nome} vazio"


def test_etapas_dos_templates_respeitam_o_wizard():
    """Identificação→1, capacidade/insumos/CAPEX/pessoal→3 (Custos), preço→4."""
    assert coach.NODE_TEMPLATES["cnpj_ou_cpf"].etapa == 1
    assert coach.NODE_TEMPLATES["produto_principal"].etapa == 1
    assert coach.NODE_TEMPLATES["capacidade_instalada_anual_kg"].etapa == 3
    assert coach.NODE_TEMPLATES["coeficientes_insumos"].etapa == 3
    assert coach.NODE_TEMPLATES["orcamento_capex"].etapa == 3
    assert coach.NODE_TEMPLATES["quadro_pessoal"].etapa == 3
    assert coach.NODE_TEMPLATES["preco_venda_principal_kg"].etapa == 4


# --- build_insights: nós pendentes -------------------------------------------


def test_build_insights_payload_vazio():
    r = coach.build_insights({})
    assert r["engine"] == "regra-deterministica"
    assert r["progresso"] == {"preenchidos": 0, "total": 7, "pct": 0.0}
    assert len(r["insights"]) == 7
    assert r["insights"][0]["node_id"] == "cnpj_ou_cpf"
    assert r["proxima_acao"]["node_id"] == "cnpj_ou_cpf"
    assert "0 de 7" in r["resumo"]


def test_build_insights_projeto_completo():
    r = coach.build_insights(INPUTS_COMPLETOS)
    assert r["insights"] == []
    assert r["alertas_integridade"] == []
    assert r["progresso"]["preenchidos"] == 7
    assert r["proxima_acao"] is None
    assert "Todos os 7 dados essenciais informados" in r["resumo"]


def test_insight_carrega_template_do_no():
    r = coach.build_insights({"produto_principal": "Charque (kg)"})
    por_id = {i["node_id"]: i for i in r["insights"]}
    assert "capacidade_instalada_anual_kg" in por_id
    ins = por_id["orcamento_capex"]
    tpl = coach.NODE_TEMPLATES["orcamento_capex"]
    assert ins["por_que"] == tpl.por_que
    assert ins["documento"] == tpl.documento
    assert ins["exemplo"] == tpl.exemplo
    assert ins["etapa_slug"] == "Custos"
    assert ins["pergunta_ao_usuario"].strip()


# --- build_insights: alertas de integridade (REQUIRES_CONFIRMATION) ----------


def test_alertas_integridade_produto_divergente():
    r = coach.build_insights({"produto_principal": "Queijo Coalho (kg)"})
    alertas = r["alertas_integridade"]
    assert alertas, "esperava alertas REQUIRES_CONFIRMATION para produto divergente"
    assert all(a["tipo"] == "requires_confirmation" for a in alertas)
    assert all(a["status"] == "REQUIRES_CONFIRMATION" for a in alertas)
    assert all(a["etapa"] in coach.WIZARD_STAGES for a in alertas)
    assert all(a["rotulo"].strip() for a in alertas)
    coef = next(a for a in alertas if a["campo"] == "coef_materia_prima_por_kg")
    assert coef["rotulo"] == "coeficiente da matéria-prima"
    assert coef["etapa"] == 3 and coef["etapa_slug"] == "Custos"
    # produto completo de nós (todos ausentes) → proxima_acao ainda é nó pendente
    assert r["proxima_acao"]["tipo"] == "no_pendente"


def test_proxima_acao_cai_para_confirmacao_quando_sem_pendentes():
    inputs = dict(INPUTS_COMPLETOS)
    inputs["produto_principal"] = "Farinha de mandioca (saca)"
    r = coach.build_insights(inputs)
    assert r["insights"] == []
    assert r["alertas_integridade"]
    assert r["proxima_acao"]["tipo"] == "requires_confirmation"
    assert r["proxima_acao"]["campo"] == r["alertas_integridade"][0]["campo"]


def test_field_coach_cobre_campos_sensiveis_do_motor():
    from src.engine import _TEMPLATE_SENSITIVE_FIELDS

    for campo in _TEMPLATE_SENSITIVE_FIELDS:
        assert campo in coach.FIELD_COACH, f"{campo} sem etapa/rótulo no FIELD_COACH"
        assert coach.FIELD_COACH[campo]["etapa"] in coach.WIZARD_STAGES


# --- build_insights: insights de KPI (result do evaluate) ---------------------


def _resultado(solvencia=None, indicadores=None, estresse=None):
    return {
        "solvencia_bancaria": solvencia or {},
        "indicadores_viabilidade": indicadores or {},
        "analise_estresse": estresse or {},
    }


def test_kpi_dscr_abaixo_do_piso():
    result = _resultado(solvencia={
        "politica": {
            "piso_dscr": 1.3,
            "dscr_minimo_observado": 0.9,
            "anos_abaixo_do_piso": [2, 3],
            "aprovado": False,
        }
    })
    r = coach.build_insights(INPUTS_COMPLETOS, result)
    kpi = next(k for k in r["insights_kpi"] if k["kpi"] == "dscr")
    assert kpi["severidade"] == "alta" and kpi["etapa"] == 4
    assert "0.9" in kpi["detalhe"] and "1.3" in kpi["detalhe"]


def test_kpi_vpl_negativo():
    result = _resultado(indicadores={"vpl_liquido_12aa_rs": -50_000.0})
    r = coach.build_insights(INPUTS_COMPLETOS, result)
    kpi = next(k for k in r["insights_kpi"] if k["kpi"] == "vpl")
    assert kpi["severidade"] == "alta" and kpi["etapa"] == 4


def test_kpi_residuo_usos_fontes():
    result = _resultado(solvencia={"invariante_usos_fontes_residuo_rs": 12.5})
    r = coach.build_insights(INPUTS_COMPLETOS, result)
    kpi = next(k for k in r["insights_kpi"] if k["kpi"] == "usos_fontes")
    assert kpi["severidade"] == "alta" and kpi["etapa"] == 6


def test_kpi_estresse_receita_inviavel():
    result = _resultado(estresse={"receita_-10pct": {"viavel": False}})
    r = coach.build_insights(INPUTS_COMPLETOS, result)
    kpi = next(k for k in r["insights_kpi"] if k["kpi"] == "estresse_receita")
    assert kpi["severidade"] == "media" and kpi["etapa"] == 4


def test_kpi_result_verde_so_estresse_receita():
    """Golden master corrigido: DSCR ok, VPL>0, resíduo 0 — sobra só o alerta
    determinístico do cenário receita -10% (VPL do choque realmente negativo)."""
    result = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    r = coach.build_insights(INPUTS_COMPLETOS, result)
    kpis = {k["kpi"] for k in r["insights_kpi"]}
    assert kpis == {"estresse_receita"}
    assert all(k["severidade"] != "alta" for k in r["insights_kpi"])


def test_sem_result_sem_insights_kpi():
    r = coach.build_insights(INPUTS_COMPLETOS, None)
    assert r["insights_kpi"] == []


# --- endpoints ----------------------------------------------------------------


def test_endpoint_coach_insights(client):
    r = client.post("/coach/insights", json={"inputs": {}})
    assert r.status_code == 200
    data = r.json()
    assert data["version"] == coach.COACH_VERSION
    assert data["progresso"]["total"] == 7
    assert len(data["insights"]) == 7
    assert data["alertas_integridade"] == []
    assert data["insights_kpi"] == []


def test_endpoint_coach_insights_com_result(client):
    r = client.post("/coach/insights", json={
        "inputs": dict(INPUTS_COMPLETOS),
        "result": {
            "solvencia_bancaria": {"politica": {"aprovado": False,
                                                "piso_dscr": 1.3,
                                                "dscr_minimo_observado": 1.0,
                                                "anos_abaixo_do_piso": [3]}},
            "indicadores_viabilidade": {"vpl_liquido_12aa_rs": -1.0},
        },
    })
    assert r.status_code == 200
    data = r.json()
    kpis = {k["kpi"] for k in data["insights_kpi"]}
    assert {"dscr", "vpl"} <= kpis


def test_endpoint_coach_insights_body_vazio(client):
    r = client.post("/coach/insights", json={})
    assert r.status_code == 200
    assert r.json()["progresso"]["preenchidos"] == 0


def test_endpoint_coach_templates(client):
    r = client.get("/coach/templates")
    assert r.status_code == 200
    data = r.json()
    assert data["version"] == coach.COACH_VERSION
    assert len(data["nodes"]) == 7
    assert {n["node_id"] for n in data["nodes"]} == set(coach.NODE_TEMPLATES)
    assert set(data["stages"].keys()) == {"1", "2", "3", "4", "5", "6"}
    assert "coef_materia_prima_por_kg" in data["field_coach"]


def test_evaluate_expoe_missing_human_nodes(client):
    """O coach consome o estado do DAG direto da resposta de evaluate."""
    r = client.post("/projects/evaluate", json={"inputs": {}})
    assert r.status_code == 200
    nodes = r.json()["missing_human_nodes"]
    assert {m["node_id"] for m in nodes} == set(coach.NODE_TEMPLATES)
    assert all(m["pergunta_ao_usuario"].strip() for m in nodes)


# --- cobertura obrigatória na SPA ---------------------------------------------


def test_painel_coach_presente_na_spa(html):
    assert 'id="coachPanel"' in html
    assert 'id="coachBody"' in html
    assert 'id="coachProgress"' in html
    assert "Coach do projeto" in html


def test_js_do_coach_presente_e_ligado(html):
    for marcador in (
        "function coachSchedule()",
        "async function coachRefresh()",
        "function _coachItemPendente(",
        "function _coachItemAlerta(",
        "function _coachItemKpi(",
        "'/coach/insights'",
        "alertas_integridade",
        "insights_kpi",
    ):
        assert marcador in html, f"marcador ausente na SPA: {marcador}"


def test_hooks_do_coach_no_wizard(html):
    """O painel reage a troca de etapa, digitação e ao resultado do evaluate."""
    assert "if (wizStage === 6) wizRenderReview();\n      if (wizStage === 2) wizUpdatePorte();\n      coachSchedule();" in html
    assert "coachRefresh(); // UX-4" in html  # pós-evaluate
    assert len(re.findall(r"coachSchedule\(\)", html)) >= 4  # init+stage+mode+listeners


def test_css_do_coach_presente(html):
    for classe in (".coach-panel", ".coach-head", ".coach-progress",
                   ".coach-item", ".coach-item.warn", ".coach-item.ok",
                   ".coach-item .ci-doc"):
        assert classe in html, f"classe CSS ausente: {classe}"
