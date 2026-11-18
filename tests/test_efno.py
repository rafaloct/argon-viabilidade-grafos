"""Testes do Exportador e Protocolador Digital compatível com e-FNO do Banco da Amazônia (Milestone M14)."""

from fastapi.testclient import TestClient
from src.api import app
from src.documents import generate_efno_payload
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

# CNPJ fictício com dígitos verificadores válidos (gate cadastral UXF-9).
CNPJ_VALIDO = "11222333000181"


def test_generate_efno_payload_structure():
    inputs = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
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


def test_generate_efno_payload_v20_blocos_portal():
    """Blocos aditivos v2.0 exigidos/aceitos pelo portal e-FNO (BASA):
    itens financiáveis, quadro de emprego, garantias, condições de
    financiamento e indicadores bancários (DSCR)."""
    inputs = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
    res = FinancialViabilityDAG(inputs).evaluate()
    efno = generate_efno_payload(res, inputs)

    # Versionamento e carimbo de geração
    assert efno["versao_payload"] == "2.0"
    assert efno["gerado_em"]  # timestamp ISO 8601

    # Itens financiáveis: case default sem orçamento discriminado →
    # linhas sintetizadas dos agregados não-zero (máquinas, obras, móveis).
    itens = efno["itens_financiaveis"]
    assert len(itens) >= 3
    assert all(i["valor_total"] > 0 for i in itens)
    assert {i["fonte"] for i in itens} == {"agregado"}
    descricoes = [i["descricao"] for i in itens]
    assert "Máquinas e equipamentos (agregado)" in descricoes

    # Quadro de emprego: totais MOD/MOI sempre presentes
    totais = efno["quadro_emprego"]["totais"]
    assert totais["mod_anual"] == inputs.folha_direta_anual_rs
    assert totais["moi_anual"] == inputs.folha_indireta_anual_rs

    # Garantias oferecidas (capa do documento)
    assert len(efno["garantias"]) >= 2
    assert "Aval dos sócios" in efno["garantias"]

    # Condições FNO: carência 12m, giro em 12 parcelas, fixo em 48
    cond = efno["condicoes_financiamento"]
    assert cond["carencia_meses"] == 12
    assert cond["parcelas_giro_meses"] == 12
    assert cond["parcelas_fixo_meses"] == 48
    assert 0 < cond["taxa_mensal_equivalente"] < 0.01  # ~0,643%/mês p/ 8% a.a.
    assert cond["juros_implantacao_total_rs"] > 0

    # Indicadores bancários: DSCR dentro da política de crédito (piso 1,30)
    ind = efno["indicadores_bancarios"]
    assert ind["aprovado_politica"] is True
    assert ind["piso_dscr_politica"] == 1.30
    assert ind["dscr_minimo_observado"] >= ind["piso_dscr_politica"]
    assert ind["dscr_medio"] > 0


def test_generate_efno_payload_itens_itemizados():
    """Com orçamento discriminado (itens_investimento), a aba Itens
    Financiáveis reproduz o item a item com fonte='itemizado'."""
    inputs = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_VALIDO,
        itens_investimento=[
            {"categoria": "maquinas_equipamentos", "descricao": "Câmara fria 10t",
             "quantidade": 2, "valor_unitario": 50_000.0},
            {"categoria": "obras_civis", "descricao": "Galpão industrial 580m²",
             "quantidade": 1, "valor_unitario": 134_221.86},
        ],
        quadro_pessoal=[
            {"funcao": "Desossador", "quantidade": 4, "salario_mensal": 1_800.0, "tipo": "MOD"},
            {"funcao": "Auxiliar de limpeza", "quantidade": 1, "salario_mensal": 1_412.0, "tipo": "MOI"},
        ],
    )
    res = FinancialViabilityDAG(inputs).evaluate()
    efno = generate_efno_payload(res, inputs)

    itens = efno["itens_financiaveis"]
    assert len(itens) == 2
    assert all(i["fonte"] == "itemizado" for i in itens)
    assert itens[0]["descricao"] == "Câmara fria 10t"
    assert itens[0]["categoria"] == "maquinas_equipamentos"
    assert itens[0]["valor_total"] == 100_000.0

    cargos = efno["quadro_emprego"]["itens"]
    assert len(cargos) == 2
    assert cargos[0]["funcao"] == "Desossador"
    assert cargos[0]["tipo"] == "MOD"
    assert cargos[1]["tipo"] == "MOI"


def test_efno_direct_endpoint():
    client = TestClient(app)
    resp = client.post(
        "/projects/export/e-fno",
        json={"inputs": {"cnpj_ou_cpf": CNPJ_VALIDO}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "cabecalho_sistema" in data
    assert "enquadramento_fno_basa" in data
    assert "discriminacao_usos_e_inversoes" in data
    assert "discriminacao_fontes_recursos" in data
    # Blocos v2.0 expostos pelo endpoint
    assert data["versao_payload"] == "2.0"
    assert len(data["itens_financiaveis"]) >= 3
    assert data["indicadores_bancarios"]["aprovado_politica"] is True
