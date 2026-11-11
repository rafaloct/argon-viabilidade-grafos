"""Testes do Exportador e Protocolador Digital compatível com e-FNO do Banco da Amazônia (Milestone M14)."""

from fastapi.testclient import TestClient
from src.api import app
from src.documents import generate_efno_payload
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def test_generate_efno_payload_structure():
    inputs = MinimumViableProjectInputs()
    dag = FinancialViabilityDAG(inputs)
    res = dag.evaluate()
    efno = generate_efno_payload(res, inputs)

    assert efno["cabecalho_sistema"]["uf_jurisdicao"] == "TO"
    assert efno["cabecalho_sistema"]["padrao_integracao"] == "e-FNO Digital BASA / CMN 4.889 / MCR-10"
    assert efno["identificacao_proponente"]["razao_social"] == inputs.razao_social
    assert efno["enquadramento_fno_basa"]["fundo_competente"] == "FNO"
    assert efno["enquadramento_fno_basa"]["instituicao_gestora"] == "Banco da Amazônia (BASA)"

    # Conferência de Usos e Fontes
    uf = efno["discriminacao_fontes_recursos"]
    assert uf["invariante_equilibrada"] is True
    assert uf["total_fontes_rs"] > 0
    assert efno["discriminacao_usos_e_inversoes"]["total_usos_investimento_rs"] == uf["total_fontes_rs"]

    # Indicadores
    ind = efno["indicadores_viabilidade_basa"]
    assert ind["vpl_liquido_12aa_rs"] > 0
    assert ind["tir_anual_equivalente_pct"] > 0


def test_efno_direct_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/export/e-fno", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    assert "cabecalho_sistema" in data
    assert "enquadramento_fno_basa" in data
    assert "discriminacao_usos_e_inversoes" in data
    assert "discriminacao_fontes_recursos" in data
