"""Testes do módulo de Políticas de Desenvolvimento Regional (PNDR / FNO / 7 Leis ICMS TO / FINAM-SUDAM / Tocantins 2045)."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import MinimumViableProjectInputs
from src.regional_policies import (
    LEIS_INCENTIVOS_ICMS_TO,
    evaluate_finam_sudam_incentive,
    evaluate_regional_policy_benefits,
    evaluate_to_icms_incentives,
)


def test_evaluate_regional_policy_baixa_renda():
    # Araguatins é "Baixa Renda e Médio Dinamismo" na PNDR III → prioritário FNO (fator 0,9)
    inputs = MinimumViableProjectInputs(municipio="Araguatins", setor="INDUSTRIA")
    res = evaluate_regional_policy_benefits(inputs)

    assert res["municipio"] == "Araguatins"
    assert "Baixa" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 100.0
    assert fno["teto_giro_associado_pct"] == 33.33
    assert fno["carencia_recomendada_meses"] == 48
    assert fno["prioritario_fno"] is True
    assert fno["fator_localizacao"] == 0.9
    assert "MÁXIMA" in fno["prioridade_legal_art159"]
    assert fno["taxa_com_bonus_adimplencia_pct"] < fno["taxa_nominal_anual_pct"]

    # Score Regional
    score = res["score_tocantins_2045"]
    assert score["score_total"] >= 75.0
    assert "parecer_socioeconomico_formal" in res
    assert "Araguatins" in res["parecer_socioeconomico_formal"]
    assert "0,9" in res["parecer_socioeconomico_formal"] or "0.9" in res["parecer_socioeconomico_formal"]


def test_evaluate_regional_policy_media_alto_dinamismo_nao_prioritario():
    # Gurupi é "Média Renda e Alto Dinamismo" na PNDR III: teto de participação
    # segue 100% (baixa+média renda), MAS não é prioritário — fator 1,1.
    inputs = MinimumViableProjectInputs(municipio="Gurupi", setor="INDUSTRIA")
    res = evaluate_regional_policy_benefits(inputs)

    assert "Média" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    assert fno["teto_financiamento_fixos_pct"] == 100.0
    assert fno["prioritario_fno"] is False
    assert fno["fator_localizacao"] == 1.1
    assert "PADRÃO" in fno["prioridade_legal_art159"]
    assert "não prioritário" in res["parecer_socioeconomico_formal"]


def test_evaluate_regional_policy_alta_renda_polo():
    # Palmas é o único município "Alta Renda" da PNDR III no TO
    inputs = MinimumViableProjectInputs(municipio="Palmas", setor="COMERCIO")
    res = evaluate_regional_policy_benefits(inputs)

    assert res["municipio"] == "Palmas"
    assert "Alta" in res["tipologia_pndr"]
    fno = res["diretrizes_fno_basa"]
    # Quadro 3 do Plano do FNO 2026: em Alta Renda, depende do porte. Antes, 80% fixo e sem fonte.
    assert fno["teto_financiamento_fixos_pct"] == 100.0
    assert "micro e pequena" in fno["teto_financiamento_texto"] and "Quadro 3" in fno["teto_financiamento_fonte"]
    assert fno["teto_giro_associado_pct"] == 33.33  # o mesmo teto em todo município
    assert fno["prioritario_fno"] is False
    assert fno["fator_localizacao"] == 1.1


def test_regional_policy_endpoint():
    client = TestClient(app)
    resp = client.post("/projects/regional-policy", json={"inputs": {"municipio": "Araguatins"}})
    assert resp.status_code == 200
    data = resp.json()
    assert data["municipio"] == "Araguatins"
    assert "Bico do Papagaio" in data["microrregiao"]
    assert data["diretrizes_fno_basa"]["teto_financiamento_fixos_pct"] == 100.0
    assert "score_tocantins_2045" in data
    assert "incentivo_federal_finam_sudam" in data
    assert "alerta_transicao_ibs_2029_2032" in data


# ---------------------------------------------------------------------------
# GAP-01 / DIV-01: 7 Leis Estaduais TO, PROSPERAR restrito a Turismo,
# FINAM/SUDAM (Lei 9.532/1997 — guarda Lucro Real) e Alerta Transição IBS
# ---------------------------------------------------------------------------


def test_zero_referencia_lei_1201_2000_em_src():
    """Critério GAP-01: nenhuma ocorrência de '1.201/2000' em todo src/."""
    src_dir = Path(__file__).resolve().parent.parent / "src"
    ocorrencias = []
    for py_file in src_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        if "1.201/2000" in content:
            ocorrencias.append(str(py_file.relative_to(src_dir.parent)))
    assert ocorrencias == [], f"Referência proibida '1.201/2000' encontrada em: {ocorrencias}"


def test_catalogo_sete_leis_estaduais_icms_to():
    """Catálogo SICS-TO deve conter exatamente as 7 leis oficiais com citações corretas."""
    assert len(LEIS_INCENTIVOS_ICMS_TO) == 7
    leis_txt = " | ".join(item["lei"] for item in LEIS_INCENTIVOS_ICMS_TO)
    for lei_esperada in [
        "1.385/2003",
        "1.641/2005",
        "1.695/2006",
        "1.790/2007",
        "2.229/2009",
        "2.679/2012",
        "3.074/2016",
        "1.355/2002",
    ]:
        assert lei_esperada in leis_txt, f"Lei oficial ausente do catálogo: {lei_esperada}"
    assert "1.201/2000" not in leis_txt


@pytest.mark.parametrize(
    "kwargs,codigo_esperado,lei_esperada,aliquota_esperada",
    [
        # 1. Indústria — PROINDÚSTRIA (Lei 1.385/2003): 75% crédito presumido sobre 17% -> 4,25%
        (
            {"setor": "INDUSTRIA", "produto_principal": "Charque (kg)", "cnae_principal": "1011-2/01"},
            "PROINDUSTRIA",
            "1.385/2003",
            4.25,
        ),
        # 2. Comércio via Internet — Lei 1.641/2005 (ICMS efetivo 1% interestadual; 5 anos)
        (
            {"setor": "COMERCIO", "produto_principal": "E-commerce de Eletrônicos", "cnae_principal": "4791-1/00"},
            "LEI_INTERNET_1641",
            "1.641/2005",
            1.0,
        ),
        # 3. Complexos Agroindustriais (aves/suínos/caprinos/ovinos/ovos) — Lei 1.695/2006
        (
            {"setor": "INDUSTRIA", "produto_principal": "Abate de Aves e Ovos", "cnae_principal": "1012-1/01"},
            "LEI_AGROINDUSTRIA_1695",
            "1.695/2006",
            0.5,
        ),
        # 4. Atacadista Farmacêutico — Lei 1.790/2007
        (
            {"setor": "COMERCIO", "produto_principal": "Distribuição de Medicamentos", "cnae_principal": "4644-3/01"},
            "LEI_FARMACEUTICO_1790",
            "1.790/2007",
            1.0,
        ),
        # 5. Indústria de Confecção — Lei 2.229/2009
        (
            {"setor": "INDUSTRIA", "produto_principal": "Confecção de Uniformes", "cnae_principal": "1412-6/01"},
            "LEI_CONFECCAO_2229",
            "2.229/2009",
            4.25,
        ),
        # 6. PROLOGÍSTICA — Lei 2.679/2012 alterada pela Lei 3.074/2016 (75% saldo devedor + portos)
        (
            {"setor": "SERVICOS", "produto_principal": "Terminal Portuário Fluvial Rio Tocantins", "cnae_principal": "5231-1/01"},
            "PROLOGISTICA",
            "2.679/2012",
            4.25,
        ),
        # 7. Turismo — PROSPERAR (Lei 1.355/2002)
        (
            {"setor": "SERVICOS", "produto_principal": "Pousada de Ecoturismo no Jalapão", "cnae_principal": "5510-8/01"},
            "PROSPERAR",
            "1.355/2002",
            17.0,
        ),
    ],
)
def test_sete_leis_icms_to_por_setor_e_cnae(kwargs, codigo_esperado, lei_esperada, aliquota_esperada):
    inp = MinimumViableProjectInputs(municipio="Palmas", uf="TO", **kwargs)
    res = evaluate_to_icms_incentives(inp)

    assert res["elegivel"] is True
    codigos = [item["codigo"] for item in res["leis_aplicaveis"]]
    assert codigo_esperado in codigos
    alvo = next(item for item in res["leis_aplicaveis"] if item["codigo"] == codigo_esperado)
    assert lei_esperada in alvo["lei"]
    assert res["aliquota_efetiva_recomendada_pct"] == aliquota_esperada

    # PROSPERAR nunca deve contaminar projetos não-turísticos
    if codigo_esperado != "PROSPERAR":
        assert res["elegivel_prosperar"] is False
        assert "PROSPERAR" not in res["programas_elegiveis"]
    else:
        assert res["elegivel_prosperar"] is True
        assert res["elegivel_proindustria"] is False
        assert "PROSPERAR" in res["programas_elegiveis"]

    # Alerta de transição ICMS -> IBS (2029-2032) sempre presente
    alerta = res["alerta_transicao_ibs_2029_2032"]
    assert alerta["ativo"] is True
    assert alerta["periodo_transicao"] == "2029-2032"
    assert alerta["ano_extincao_icms"] == 2033
    assert "EC nº 132/2023" in alerta["base_legal"]
    assert "LC nº 214/2025" in alerta["base_legal"]
    assert "2029" in alerta["mensagem"] and "2032" in alerta["mensagem"]


@pytest.mark.parametrize("setor", ["INDUSTRIA", "COMERCIO", "SERVICOS", "AGROPECUARIA", "INOVACAO_CTI"])
def test_prosperar_restrito_exclusivamente_a_turismo(setor):
    """PROSPERAR (Lei 1.355/2002) jamais pode ser recomendado para setores não-turísticos."""
    inp = MinimumViableProjectInputs(
        municipio="Araguatins",
        uf="TO",
        setor=setor,
        produto_principal="Serviço / Produto Genérico",
        razao_social="Empresa Genérica Ltda",
    )
    res = evaluate_regional_policy_benefits(inp)
    inc = res["incentivos_estaduais_to"]
    assert inc["elegivel_prosperar"] is False
    assert "PROSPERAR" not in inc["programas_elegiveis"]
    assert "PROSPERAR" not in res["parecer_socioeconomico_formal"]


def test_turismo_em_to_elegivel_prosperar_e_fora_to_inelegivel():
    inp_to = MinimumViableProjectInputs(
        municipio="Mateiros",
        uf="TO",
        setor="TURISMO",
        produto_principal="Ecoturismo e Hospedagem no Jalapão",
        cnae_principal="7911-2/00",
    )
    res_to = evaluate_regional_policy_benefits(inp_to)
    inc_to = res_to["incentivos_estaduais_to"]
    assert inc_to["elegivel"] is True
    assert inc_to["elegivel_prosperar"] is True
    assert inc_to["elegivel_proindustria"] is False
    assert inc_to["programas_elegiveis"] == ["PROSPERAR"]
    assert "1.355/2002" in inc_to["lei_principal"]

    inp_go = MinimumViableProjectInputs(
        municipio="Alto Paraíso",
        uf="GO",
        setor="TURISMO",
        produto_principal="Pousada de Ecoturismo",
        cnae_principal="5510-8/01",
    )
    res_go = evaluate_to_icms_incentives(inp_go)
    assert res_go["elegivel"] is False
    assert res_go["elegivel_prosperar"] is False
    assert res_go["programas_elegiveis"] == []


@pytest.mark.parametrize(
    "uf,regime,esperado_elegivel",
    [
        ("TO", "lucro_real", True),
        ("PA", "lucro_real", True),
        ("TO", "lucro_estimado", True),
        ("TO", "lucro_presumido", False),
        ("TO", "simples_anexo_ii", False),
        ("TO", "simples_nacional", False),
        ("TO", "legado", False),
        ("SP", "lucro_real", False),
        ("GO", "lucro_real", False),
    ],
)
def test_finam_sudam_lei_9532_1997_guarda_lucro_real(uf, regime, esperado_elegivel):
    """FINAM/SUDAM (Lei 9.532/1997) exige Amazônia Legal + Lucro Real (ou estimado)."""
    inp = MinimumViableProjectInputs(municipio="Palmas", uf=uf, regime_tributario=regime)
    finam = evaluate_finam_sudam_incentive(inp)

    assert "9.532/1997" in finam["base_legal"]
    assert finam["exige_lucro_real"] is True
    assert finam["elegivel"] is esperado_elegivel
    if esperado_elegivel:
        assert finam["destinacao_ir_finam_pct"] == 18.0
        assert finam["reducao_irpj_pct"] == 75.0
        assert any("ADA/SUDAM" in r for r in finam["requisitos_basa"])
        assert any("CVM" in r for r in finam["requisitos_basa"])
    else:
        assert finam["destinacao_ir_finam_pct"] == 0.0
        assert finam["reducao_irpj_pct"] == 0.0
        assert finam["motivo_enquadramento"]


def test_condicoes_especificas_internet_5_anos_e_prologistica_tempestivo():
    inp_net = MinimumViableProjectInputs(
        municipio="Palmas", uf="TO", setor="COMERCIO", cnae_principal="4791-1/00", produto_principal="Loja Virtual"
    )
    res_net = evaluate_to_icms_incentives(inp_net)
    lei_net = res_net["leis_aplicaveis"][0]
    assert "5 anos" in lei_net["condicoes"]

    inp_log = MinimumViableProjectInputs(
        municipio="Porto Nacional", uf="TO", setor="LOGISTICA", cnae_principal="5211-7/99", produto_principal="Armazém Geral"
    )
    res_log = evaluate_to_icms_incentives(inp_log)
    lei_log = res_log["leis_aplicaveis"][0]
    assert "3.074/2016" in lei_log["lei"]
    assert "tempestivo" in lei_log["condicoes"]


def test_bovino_nao_dispara_falso_positivo_ovino_lei_1695():
    """'Charque Bovino' não pode casar substring 'ovino' da Lei 1.695/2006."""
    inp = MinimumViableProjectInputs(
        municipio="Araguatins",
        uf="TO",
        setor="INDUSTRIA",
        produto_principal="Charque Bovino Curado",
        razao_social="Frigorífico e Charqueada Norte Tocantins S.A.",
    )
    res = evaluate_to_icms_incentives(inp)
    codigos = [item["codigo"] for item in res["leis_aplicaveis"]]
    assert codigos == ["PROINDUSTRIA"]
    assert res["programa_principal"] == "PROINDÚSTRIA"
    assert res["aliquota_efetiva_recomendada_pct"] == 4.25


def test_participacao_do_fno_segue_o_quadro_3():
    from src import fno2026
    p = fno2026.participacao
    for porte in ("MINI_MICRO", "PEQUENO", "PEQUENO_MEDIO", "MEDIO_I", "MEDIO_II"):
        assert p("Média Renda e Alto Dinamismo", porte)["pct"] == 100.0
    assert p("Baixa Renda", "GRANDE")["pct"] == 95.0
    alta = {k: (p("Alta Renda", k)["pct"], p("Alta Renda", k)["pct_linha_verde"]) for k in fno2026._QUADRO3}
    assert alta == {"MINI_MICRO": (100, 100), "PEQUENO": (100, 100), "PEQUENO_MEDIO": (80, 100), "MEDIO_I": (75, 90),
                    "MEDIO_II": (60, 85), "GRANDE": (60, 70)}
    assert p("Alta Renda", "GRANDE", "INOVACAO_CTI")["pct"] == 95.0
    assert p(None) is None


def test_limite_do_municipio_nao_depende_de_ser_prioritario():
    """Prioritário muda os juros. Antes, 64 municípios de Média Renda apareciam com 80%."""
    from src import territorial
    base = [m for m in territorial.get_municipalities() if not m.get("dados_parciais")]
    assert {m["teto_fno"]["curto"] for m in base if m["nome"] != "Palmas"} == {"100%"}
    assert next(m for m in base if m["nome"] == "Gurupi")["prioritario_fno"] is False
    assert next(m for m in base if m["nome"] == "Palmas")["teto_fno"]["curto"] == "60% a 100%"


def test_giro_no_fco_e_30_por_cento_do_valor_financiado():
    from src import fno2026
    from src.engine import FinancialViabilityDAG
    def giro(**k):
        i = MinimumViableProjectInputs(uf="GO", **k)
        return fno2026.giro_do_resultado(FinancialViabilityDAG(i).evaluate(include_stress=False), i)
    ok, alto = giro(), giro(pct_capital_giro_associado=0.6)
    assert ok["teto_pct"] == 30.0 and not ok["acima_do_teto"] and "Tabela 26" in ok["texto"] and "FNO" not in ok["texto"]
    assert alto["acima_do_teto"] and "FCO 2026, de 30% do financiamento" in alto["alerta"]
    assert not giro(pct_capital_giro_associado=alto["campo_max_pct"] / 100)["acima_do_teto"]
    r = FinancialViabilityDAG(MinimumViableProjectInputs(uf="GO")).evaluate(include_stress=False)
    assert "30% do valor financiado (FCO" in r["checkup_basa"]["travas_por_codigo"]["capital_giro_financiamento"]["criterio_oficial"]
    i = MinimumViableProjectInputs(uf="BA")
    assert fno2026.giro_do_resultado(FinancialViabilityDAG(i).evaluate(include_stress=False), i) is None
