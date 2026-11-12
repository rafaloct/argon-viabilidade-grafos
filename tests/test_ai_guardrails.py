"""Testes da Fase 1 do blueprint IA: guardrails + memorial token-bound."""

import pytest
from fastapi.testclient import TestClient

from src import ai_flows, documents, guardrails
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GENAI_API_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def evaluated():
    inp = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    return result, inp, dag.nodes


# ---------------------------------------------------------------------------
# Token Binding
# ---------------------------------------------------------------------------

def test_token_render_formatos():
    catalog = {"vpl": 417339.34278203774, "tir": 0.4241954, "qtd": 1800000.0,
               "lista": [10.0, 20.0, 30.0], "texto": "FNO"}
    rendered, refs = guardrails.render_node_tokens(
        "VPL {{NODE:vpl:brl}} | TIR {{NODE:tir:pct}} | Q {{NODE:qtd:num}} | "
        "ano2 {{NODE:lista.ano_2:num}} | fundo {{NODE:texto:raw}}", catalog)
    assert "R$ 417.339,34" in rendered
    assert "42,42%" in rendered
    assert "1.800.000" in rendered
    assert " 20 " in rendered or "20 " in rendered
    assert "FNO" in rendered
    assert set(refs) == {"vpl", "tir", "qtd", "lista", "texto"}


def test_token_desconhecido_permanece():
    rendered, refs = guardrails.render_node_tokens("x {{NODE:nao_existe}} y", {})
    assert "{{NODE:nao_existe}}" in rendered
    assert guardrails.unresolved_tokens(rendered) == ["nao_existe"]


def test_ano_idx_fora_de_faixa():
    rendered, _ = guardrails.render_node_tokens("{{NODE:lista.ano_9}}", {"lista": [1.0]})
    assert "{{NODE:lista.ano_9}}" in rendered


# ---------------------------------------------------------------------------
# Numeric Leak Detector
# ---------------------------------------------------------------------------

def test_leak_detector_flagra_cifra_solita():
    leaks = guardrails.scan_numeric_leaks("O projeto custa R$ 999.999,99 e rende 55,5%.")
    assert "R$ 999.999,99" in leaks
    assert any("55" in l for l in leaks)


def test_leak_detector_ignora_refs_e_normas():
    texto = "VPL de R$ 417.339,34 [ref: vpl_liquido] conforme Lei 7.827/1989."
    leaks = guardrails.scan_numeric_leaks(texto)
    assert "R$ 417.339,34" not in leaks


# ---------------------------------------------------------------------------
# Pseudonimização
# ---------------------------------------------------------------------------

def test_pseudonimizacao_round_trip():
    texto = "Empresa Duty Charque Ltda, CNPJ 12.345.678/0001-90."
    mapping = {"{{PROPONENTE_NOME}}": "Duty Charque Ltda", "{{PROPONENTE_DOC}}": "12.345.678/0001-90"}
    pseudo, _ = guardrails.pseudonymize(texto, mapping)
    assert "Duty Charque" not in pseudo
    assert "{{PROPONENTE_NOME}}" in pseudo
    assert guardrails.rehydrate(pseudo, mapping) == texto


# ---------------------------------------------------------------------------
# Anti-contaminação de defaults
# ---------------------------------------------------------------------------

def test_contaminacao_flag_quando_produto_muda():
    alertas = guardrails.detect_inherited_defaults(
        {"produto_principal": "Queijo Coalho (kg)"}, MinimumViableProjectInputs)
    assert len(alertas) >= 8
    assert all(a["acao"] == "REQUIRES_CONFIRMATION" for a in alertas)
    campos = {a["campo"] for a in alertas}
    assert "subproduto_nome" in campos and "coef_materia_prima_por_kg" in campos


def test_contaminacao_silenciosa_produto_default():
    assert guardrails.detect_inherited_defaults(
        {"produto_principal": "Charque (kg)"}, MinimumViableProjectInputs) == []
    assert guardrails.detect_inherited_defaults({}, MinimumViableProjectInputs) == []


# ---------------------------------------------------------------------------
# Memorial token-bound
# ---------------------------------------------------------------------------

def test_memorial_deterministico_sem_leaks(evaluated):
    result, inp, nodes = evaluated
    mem = ai_flows.compose_memorial(result, inp, nodes)
    assert mem["fonte"] == "template"
    assert mem["leaks"] == []
    assert mem["unresolved"] == []
    assert "vpl_liquido" in mem["refs"]
    assert len(mem["sections"]) == 5


def test_memorial_cifras_batem_com_golden(evaluated):
    result, inp, nodes = evaluated
    mem = ai_flows.compose_memorial(result, inp, nodes)
    corpo = "\n".join(b for _, b in mem["sections"])
    assert "R$ 417.339,34" in corpo  # VPL golden
    assert "42,42%" in corpo         # TIR 6 anos golden
    assert "2,97" in corpo           # ICSD ano 2 golden


def test_memorial_deterministico_repeticao(evaluated):
    result, inp, nodes = evaluated
    m1 = ai_flows.compose_memorial(result, inp, nodes)
    m2 = ai_flows.compose_memorial(result, inp, nodes)
    assert m1["sections"] == m2["sections"]


def test_memorial_sem_llm_key_cai_em_template(evaluated, monkeypatch):
    result, inp, nodes = evaluated
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    mem = ai_flows.compose_memorial(result, inp, nodes, use_llm=True)
    assert mem["fonte"] == "template"


# ---------------------------------------------------------------------------
# Documentos com narrativa=ai
# ---------------------------------------------------------------------------

def test_definitivo_html_com_memorial(evaluated):
    result, inp, _ = evaluated
    html = documents.render_projeto_definitivo(result, inp, narrative_ai=True)
    assert "Memorial Técnico" in html
    assert "ref: vpl_liquido" in html
    html_padrao = documents.render_projeto_definitivo(result, inp)
    assert "Memorial Técnico" not in html_padrao


def test_pdf_com_memorial(evaluated):
    result, inp, _ = evaluated
    pdf_ai = documents.render_pdf(result, inp, definitivo=True, narrative_ai=True)
    pdf_padrao = documents.render_pdf(result, inp, definitivo=True)
    assert len(pdf_ai) > len(pdf_padrao)
    lines = documents._pdf_lines(result, inp, True, narrative_ai=True)
    assert any("MEMORIAL TECNICO" in l for l in lines)
    assert any("[ref: vpl_liquido]" in l for l in lines)
    assert not any("MEMORIAL TECNICO" in l for l in documents._pdf_lines(result, inp, True))


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

def test_endpoint_memorial_ia(client):
    res = client.post("/projects/memorial-ia", json={"inputs": {}})
    assert res.status_code == 200
    body = res.json()
    assert body["fonte"] == "template"
    assert len(body["sections"]) == 5
    assert body["leaks"] == []


def test_evaluate_retorna_alertas_integridade(client):
    res = client.post("/projects/evaluate",
                      json={"inputs": {"produto_principal": "Queijo Coalho (kg)"}})
    assert res.status_code == 200
    alertas = res.json()["alertas_integridade"]
    assert any(a["campo"] == "subproduto_nome" for a in alertas)


def test_evaluate_sem_alertas_produto_default(client):
    res = client.post("/projects/evaluate", json={"inputs": {}})
    assert res.status_code == 200
    assert "alertas_integridade" not in res.json()
