"""AUD-MET-1 — evidência reproduzível da auditoria do motor determinístico.

Convenção (ver docs/audit/AUDITORIA-METODOLOGIA-2026-11-22.md):

* ``test_*_controle`` → controles POSITIVOS: comportamento correto que deve
  continuar valendo (Golden Master, reprodutibilidade, limiares oficiais).
* ``test_AUD_MET_NN_*`` marcados ``xfail(strict=True, raises=AssertionError)`` →
  o teste afirma o comportamento CORRETO; hoje ele falha (= defeito
  reproduzido). Ao corrigir o defeito o teste vira XPASS, a suíte quebra por
  ``strict`` e o marcador deve ser removido — o achado fica provadamente
  fechado.

Para ver a evidência crua (assert + valores):
``python -m pytest tests/audit --runxfail -q -k AUD_MET``

Nenhum teste faz rede nem altera o motor.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import math
from collections import defaultdict, deque

import pytest

from src import checkup_basa, credit_review, domain_fco, endividamento_scr
from src import participantes_societario as ps
from src.engine import GRAPH_DEP_ALIASES, FinancialViabilityDAG, MinimumViableProjectInputs

CNPJ_OK = "11222333000181"


def _ev(**kw):
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_OK, **kw)
    return inp, FinancialViabilityDAG(inp).evaluate()


def _parecer(**kw) -> str:
    inp, res = _ev(**kw)
    return credit_review.build_credit_review(res, inp)["parecer"]


def _h(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


xfail_aud = lambda ident: pytest.mark.xfail(  # noqa: E731
    strict=True, raises=AssertionError, reason=ident
)

# ---------------------------------------------------------------------------
# Controles positivos (Golden Master, reprodutibilidade, limiares oficiais)
# ---------------------------------------------------------------------------


def test_golden_master_legado_controle():
    r = FinancialViabilityDAG(
        MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)
    ).evaluate()
    assert abs(r["resumo_investimento"]["inv_total_empreendimento_rs"] - 351712.47) < 0.05
    assert abs(r["resumo_investimento"]["financiamento_fomento_rs"] - 224900.92) < 0.05
    assert abs(r["indicadores_viabilidade"]["vp_fluxos_descontados_rs"] - 809125.53) < 0.05
    assert abs(r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 457413.06) < 0.05


def test_golden_master_corrigido_controle():
    r = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    assert abs(r["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 354310.08) < 0.05
    assert abs(r["indicadores_viabilidade"]["tir_interna_6_anos_pct"] - 40.25) < 0.01
    uf = r["usos_e_fontes"]
    assert abs(uf["usos_total_rs"] - uf["fontes_total_rs"]) < 0.01


def test_reprodutibilidade_bit_a_bit_controle():
    a = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    b = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    assert _h(a) == _h(b)
    inp = MinimumViableProjectInputs()
    assert _h(FinancialViabilityDAG(inp).evaluate()) == _h(FinancialViabilityDAG(inp).evaluate())
    mc1 = FinancialViabilityDAG(MinimumViableProjectInputs()).monte_carlo_simulation(iterations=40)
    mc2 = FinancialViabilityDAG(MinimumViableProjectInputs()).monte_carlo_simulation(iterations=40)
    assert _h(mc1) == _h(mc2)


def test_dag_declarado_e_aciclico_controle():
    d = FinancialViabilityDAG(MinimumViableProjectInputs())
    d.evaluate()
    g, indeg, nomes = defaultdict(set), defaultdict(int), set()
    for a, b in set(d.edges):
        nomes |= {a, b}
        if b not in g[a]:
            g[a].add(b)
            indeg[b] += 1
    fila = deque(n for n in nomes if indeg[n] == 0)
    vistos = 0
    while fila:
        n = fila.popleft()
        vistos += 1
        for m in g[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                fila.append(m)
    assert vistos == len(nomes), "ciclo detectado nas arestas declaradas do DAG"


def test_limiares_checkup_conformes_motor_oficial_controle():
    # MOTOR-OFICIAL-BASA.md §4.2 / §6.1-6.2 e checkup 05 (Check_up)
    assert checkup_basa.TETO_COMPROMETIMENTO_FNO_PCT == 70.0
    assert checkup_basa.DSCR_MINIMO_BASA_FNO == 1.43
    assert checkup_basa.TETO_COMPROMETIMENTO_PRONAF_PCT == 80.0
    assert checkup_basa.DSCR_MINIMO_BASA_PRONAF == 1.25
    assert checkup_basa.PISO_GARANTIA_FINAL_PCT == 130.0
    assert (checkup_basa.TIR_FAIXA_MIN_PCT, checkup_basa.TIR_FAIXA_MAX_PCT) == (15.0, 35.0)
    assert domain_fco.LIMIAR_ROV_MAX_RS == 500_000.0
    assert domain_fco.LIMIAR_VALIDACAO_BASA_RS == 1_000_000.0
    assert domain_fco.FATOR_ONUS_EM_SER_BASA == 1.30


def test_escada_avaliacao_imovel_fronteiras_controle():
    G = domain_fco.GuaranteeType.IMOVEL_RURAL
    E = domain_fco.GuaranteeEvaluationType
    assert domain_fco.classify_guarantee_evaluation(500_000.00, G) == E.ROV_ATE_500K
    assert domain_fco.classify_guarantee_evaluation(500_000.01, G) == E.LAUDO_NBR_14653
    assert domain_fco.classify_guarantee_evaluation(1_000_000.00, G) == E.LAUDO_NBR_14653
    assert domain_fco.classify_guarantee_evaluation(1_000_000.01, G) == E.VALIDACAO_BASA_1M


def test_rating_bloqueado_d_a_h_controle():
    for r in ("D", "d", " E ", "H"):
        o = endividamento_scr.avaliar_restritivos_protocolo({"rating_risco_basa": r})
        assert o["trava_rating_bloqueado"] is True
    for r in ("AA", "A", "B", "C"):
        o = endividamento_scr.avaliar_restritivos_protocolo({"rating_risco_basa": r})
        assert o["trava_rating_bloqueado"] is False


# ---------------------------------------------------------------------------
# Achados — comportamento correto afirmado; falha hoje = defeito reproduzido
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("pct_financiamento_fomento", -0.5),
        ("pct_financiamento_fomento", 5.0),
        ("taxa_juros_anual_pos_carencia", -0.5),
        ("preco_venda_principal_kg", 1e300),
    ],
)
def test_AUD_MET_01_dominio_de_entrada_negativo_ou_absurdo_nao_gera_seguir(campo, valor):
    """Entradas fora do domínio econômico devem ser rejeitadas (ValueError) ou
    pelo menos nunca produzir parecer 'seguir'. Hoje o núcleo não valida nada."""
    try:
        parecer = _parecer(**{campo: valor})
    except ValueError:
        return  # rejeição explícita é comportamento aceitável
    assert parecer == credit_review.PARECER_TRAVAR, (
        f"{campo}={valor!r} → parecer {parecer!r} (esperado: rejeição ou 'travar')"
    )


@pytest.mark.parametrize("campo,valor", [
    ("preco_venda_principal_kg", -5.0), ("capacidade_instalada_anual_kg", -1000.0),
])
def test_AUD_MET_01_valor_negativo_impossivel_e_rejeitado_explicitamente(campo, valor):
    """Preço/capacidade negativos não existem: o núcleo deve levantar ValueError
    (hoje devolve KPIs de bilhões negativos e a API responde 200)."""
    try:
        FinancialViabilityDAG(MinimumViableProjectInputs(**{campo: valor})).evaluate()
    except ValueError:
        return
    raise AssertionError(f"{campo}={valor!r} aceito sem erro (KPIs calculados normalmente)")


def test_AUD_MET_01_curva_ocupacao_fora_de_0_1_rejeitada():
    for curva in ([5.0] * 6, [-1.0] * 6):
        try:
            res = FinancialViabilityDAG(
                MinimumViableProjectInputs(curva_ocupacao_capacidade=curva)
            ).evaluate()
        except ValueError:
            continue
        raise AssertionError(
            f"curva {curva[:1]} aceita; TIR={res['indicadores_viabilidade']['tir_interna_6_anos_pct']}"
        )


@pytest.mark.parametrize("campo", ["preco_venda_principal_kg", "capacidade_instalada_anual_kg", "tma_desconto_anual"])
def test_AUD_MET_02_nan_nunca_resulta_em_seguir(campo):
    """NaN no insumo contamina VPL/DSCR; o parecer tem de falhar fechado."""
    try:
        parecer = _parecer(**{campo: float("nan")})
    except ValueError:
        return
    assert parecer == credit_review.PARECER_TRAVAR, f"{campo}=NaN → {parecer!r}"


def test_AUD_MET_02_resultado_com_nan_nos_kpis_trava_parecer():
    inp, res = _ev()
    res = copy.deepcopy(res)
    res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] = float("nan")
    res["indicadores_viabilidade"]["tir_interna_6_anos_pct"] = float("nan")
    res["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] = float("nan")
    assert credit_review.build_credit_review(res, inp)["parecer"] == credit_review.PARECER_TRAVAR


def test_AUD_MET_03_parecer_nao_ignora_garantia_final_abaixo_do_piso():
    inp, res = _ev()
    trava = res["checkup_basa"]["travas_por_codigo"]["garantia_final_financiamento"]
    assert trava["status"] == "NAO_CONFORME" and trava["valor"] < 130.0  # pré-condição
    rv = credit_review.build_credit_review(res, inp)
    texto = json.dumps(
        [rv["bloqueadores"], rv["verificacoes_prioritarias"], rv["atencao_geral"]],
        ensure_ascii=False,
    ).lower()
    assert "garantia" in texto and rv["parecer"] != credit_review.PARECER_SEGUIR, (
        f"Check_up garantia_final={trava['valor_formatado']} (<130%) e parecer={rv['parecer']!r}"
    )


def test_AUD_MET_04_parse_monetario_ptbr_milhar_sem_decimal():
    f = endividamento_scr._to_float
    assert f("1.500.000") == 1_500_000.0
    assert f("R$ 250.000") == 250_000.0
    assert f("R$ 1.000") == 1_000.0


def test_AUD_MET_04_scr_string_ptbr_nao_subestima_servico_da_divida():
    base = {"banco": "Banco do Brasil", "num_parcelas": 60, "taxa_juros": 12.0,
            "data_vencimento_final": "2031-12-01"}
    num = endividamento_scr.avaliar_endividamento_scr([{
        **base, "saldo_devedor_rs": 1_500_000.0, "valor_contratado_rs": 2_000_000.0,
        "valor_parcela_rs": 35_000.0}])["resumo"]
    txt = endividamento_scr.avaliar_endividamento_scr([{
        **base, "saldo_devedor_rs": "1.500.000", "valor_contratado_rs": "2.000.000",
        "valor_parcela_rs": "35.000"}])["resumo"]
    assert txt["saldo_devedor_total_rs"] == num["saldo_devedor_total_rs"]
    assert txt["servico_anual_total_rs"] == num["servico_anual_total_rs"]


def test_AUD_MET_04_participantes_to_float_ptbr():
    assert ps._to_float("1.500.000") == 1_500_000.0
    assert ps._to_float("250.000") == 250_000.0


def test_AUD_MET_05_rating_invalido_ou_ausente_nao_passa_em_silencio():
    """MOTOR §6.1 #09/#25: 'sem risco calculado' ou risco > C bloqueia. Rating
    inválido/numérico (escala PIOR_RISCO 1..9) deve bloquear ou, no mínimo,
    gerar bloqueio/alerta acionável."""
    for r in ("Z", "D-", 7, None):
        o = endividamento_scr.avaliar_restritivos_protocolo({"rating_risco_basa": r})
        assert o["bloqueado_protocolo"] or o["motivos_bloqueio"] or o["alertas"], (
            f"rating {r!r} passou sem bloqueio nem alerta"
        )
    o = endividamento_scr.avaliar_restritivos_protocolo({"rating_risco_basa": 7})
    assert o["trava_rating_bloqueado"] is True  # 7 == F na escala numérica 1..9


def test_AUD_MET_06_tir_indefinida_nao_e_zero():
    irr = FinancialViabilityDAG._compute_irr
    for cf in ([-100.0, -50.0], [100.0, 100.0], [0.0, 0.0, 0.0]):
        v = irr(cf)
        assert v is None or (isinstance(v, float) and math.isnan(v)), f"TIR{cf} = {v!r} (indefinida)"


def test_AUD_MET_06_payback_nunca_se_paga_nao_igual_ao_horizonte():
    _, res = _ev(preco_venda_principal_kg=0.01)
    pb = res["indicadores_viabilidade"]["payback_descontado_anos"]
    assert pb is None or pb > 6.0 or (isinstance(pb, float) and math.isnan(pb)), (
        f"payback={pb!r} para projeto sem receita (reportado como se pagasse no último ano)"
    )


def test_AUD_MET_06_multiplas_raizes_sinalizadas():
    """[-100, 230, -132] tem duas raízes (10% e 20%): TIR única sem alerta."""
    assert not hasattr(FinancialViabilityDAG, "_compute_irr") or (
        FinancialViabilityDAG._compute_irr([-100.0, 230.0, -132.0]) is None
    )


def test_AUD_MET_07_grafo_com_ciclo_e_rejeitado_pelo_consumidor():
    d = FinancialViabilityDAG(MinimumViableProjectInputs())
    d.evaluate()
    d._add_node("aud_a", 1, ["rob"])  # aresta legítima rob→aud_a
    d.edges.append(("aud_a", "rob"))  # back-edge fecha o ciclo rob→aud_a→rob
    try:
        d.build_graph_payload({})
    except Exception:
        return  # rejeição explícita do ciclo
    raise AssertionError("build_graph_payload aceitou ciclo rob→aud_a→rob (sem validação de aciclicidade)")


def test_AUD_MET_07_add_node_rejeita_duplicata_e_dep_inexistente():
    """_add_node é o único ponto de mutação do grafo: nome duplicado,
    dependência inexistente (nem nó calculado nem raiz de entrada MVPS)
    e auto-loop devem levantar ValueError."""
    d = FinancialViabilityDAG(MinimumViableProjectInputs())
    d.evaluate()
    with pytest.raises(ValueError, match="duplicad"):
        d._add_node("rob", 0.0)  # 'rob' já registrado por evaluate()
    with pytest.raises(ValueError, match="inexist|desconhec"):
        d._add_node("aud_novo", 1, ["nao_existe_como_no_nem_input"])
    with pytest.raises(ValueError):
        d._add_node("aud_self", 1, ["aud_self"])  # auto-loop = ciclo de 1
    # dep de raiz de entrada (campo MVPS ou alias conhecido) segue aceitável
    d._add_node("aud_ok", 1, ["preco_venda_principal_kg", "maquinas"])
    assert "aud_ok" in d.nodes


def test_AUD_MET_07_ordem_de_registro_respeita_dependencias_declaradas():
    d = FinancialViabilityDAG(MinimumViableProjectInputs())
    d.evaluate()
    pos = {n: i for i, n in enumerate(d.nodes)}
    viol = [(a, b) for a, b in set(d.edges) if a in pos and b in pos and pos[a] > pos[b]]
    assert not viol, f"{len(viol)} dependências registradas DEPOIS do dependente: {sorted(viol)[:5]}"


def test_AUD_MET_07_contrato_leituras_inp_vs_deps_declaradas():
    """Contrato de linhagem (AUD-MET-14 iii): instrumenta as leituras de
    ``inp`` via proxy ``__getattr__`` e compara com as deps declaradas.
    Toda dep que resolve (via GRAPH_DEP_ALIASES) para um campo MVPS deve
    constar entre os atributos efetivamente lidos durante evaluate(); e
    toda dep deve resolver para um nó calculado ou uma raiz de entrada."""
    class _ReadProxy:
        """Envolve o dataclass MVPS e registra cada atributo lido."""

        def __init__(self, alvo):
            object.__setattr__(self, "_alvo", alvo)
            object.__setattr__(self, "lidos", set())

        def __getattr__(self, nome):
            lidos = object.__getattribute__(self, "lidos")
            lidos.add(nome)
            return getattr(object.__getattribute__(self, "_alvo"), nome)

        def __setattr__(self, nome, valor):
            setattr(object.__getattribute__(self, "_alvo"), nome, valor)

    field_names = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
    configs = (
        {},  # convenção legada (defaults do Golden Master)
        {  # todos os caminhos modais ativos (L7, transição IVA, ICMS-ST)
            "icms_credito_detalhado": True,
            "regime_consumo": "iva_dual_transicao",
            "aplicar_icms_st": True,
        },
    )
    for cfg in configs:
        proxy = _ReadProxy(MinimumViableProjectInputs(**cfg))
        d = FinancialViabilityDAG(proxy)
        # include_stress=False: os cenários de estresse usam dataclasses.replace
        # (incompatível com proxy) e instâncias novas do DAG — o conjunto de
        # nós/arestas do grafo auditado é idêntico.
        d.evaluate(include_stress=False)
        deps_canon = {GRAPH_DEP_ALIASES.get(dep, dep) for dep, _ in set(d.edges)}
        fantasmas = sorted(deps_canon - set(d.nodes) - field_names)
        assert not fantasmas, (
            f"cfg={cfg}: deps que não são nó calculado nem raiz MVPS: {fantasmas}"
        )
        nao_lidos = sorted((deps_canon & field_names) - proxy.lidos)
        assert not nao_lidos, (
            f"cfg={cfg}: deps de input declaradas sem leitura real: {nao_lidos}"
        )


def test_AUD_MET_08_nucleo_levanta_valueerror_e_nao_excecao_crua():
    for kw in ({"tma_desconto_anual": -1.0}, {"curva_ocupacao_capacidade": []}):
        try:
            FinancialViabilityDAG(MinimumViableProjectInputs(**kw)).evaluate()
        except ValueError:
            continue
        except Exception as exc:  # ZeroDivisionError / IndexError crus
            raise AssertionError(f"{kw} → {type(exc).__name__} (esperado ValueError de domínio)") from exc
        raise AssertionError(f"{kw} aceito sem erro")


def test_AUD_MET_09_garantia_imovel_sem_valor_nao_e_dispensada():
    E = domain_fco.GuaranteeEvaluationType
    G = domain_fco.GuaranteeType.IMOVEL_RURAL
    for v in (float("nan"), 0.0, -10.0):
        assert domain_fco.classify_guarantee_evaluation(v, G) == E.PENDENTE_AVALIACAO, (
            f"imóvel rural com valor {v!r} dispensado de ROV/Laudo"
        )


def test_AUD_MET_09_modelo_garantia_rejeita_valor_negativo_ou_nan():
    for v in (-5e6, float("nan")):
        try:
            domain_fco.ProjectGuaranteeModel(
                project_id="p", guarantee_type=domain_fco.GuaranteeType.MAQUINAS,
                description="x", appraised_value=v,
            )
        except Exception:
            continue
        raise AssertionError(f"ProjectGuaranteeModel aceitou appraised_value={v!r}")


def test_AUD_MET_10_restritivos_falham_fechado_em_dado_invalido():
    f = endividamento_scr.avaliar_restritivos_protocolo
    o = f({}, total_vencido_rs=float("nan"), total_prejuizo_rs=0.0)
    assert o["trava_vencido_prejuizo_ativa"] or o["alertas"], "NaN em vencido ignorado"
    o = f({"data_consulta": "22/13/2026"}, data_protocolo_ref="2026-11-22")
    assert o["consulta_vencida"] or o["alertas"], "data de consulta inválida ignorada"
    o = f({"data_consulta": "2026-11-23"}, data_protocolo_ref="2026-11-22")
    assert o["alertas"], "data de consulta no futuro (relativa ao protocolo) sem alerta"
    try:  # tipo inesperado não pode virar TypeError (HTTP 500)
        f({}, total_vencido_rs="R$ 1.500", total_prejuizo_rs=0)
    except TypeError as exc:
        raise AssertionError(f"TypeError não tratado (HTTP 500): {exc}") from exc


def test_AUD_MET_11_dscr_1_30_a_1_42_nao_e_aprovado_quando_checkup_e_insatisfatorio():
    """Dois padrões explícitos (AUD-MET-17): política interna (piso 1,30) ×
    Check_up oficial (comprometimento ≤70% ≡ DSCR ≥1,43). 'aprovado' é o
    sinal consolidado: nunca True com trava oficial 'Insatisfatório'."""
    # preço 2,053 → DSCR mínimo 1,32 / comprometimento 75,76%
    # (entre o piso interno 1,30 e o oficial 1,43)
    inp, res = _ev(preco_venda_principal_kg=2.053)
    pol = res["solvencia_bancaria"]["politica"]
    trava = res["checkup_basa"]["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]
    assert 1.30 <= pol["dscr_minimo_observado"] < 1.43  # pré-condição
    assert trava["veredito"] == "Insatisfatório"  # pré-condição
    assert pol["aprovado_politica_interna"] is True  # piso interno 1,30 atendido
    assert pol["aprovado_checkup_basa"] is False  # régua oficial reprova (75,76% > 70%)
    assert pol["aprovado"] is False  # consolidado = interna AND checkup
    assert not (pol["aprovado"] and trava["veredito"] == "Insatisfatório"), (
        f"DSCR {pol['dscr_minimo_observado']} 'aprovado' pela política e Insatisfatório "
        f"({trava['valor_formatado']}) no Check_up oficial"
    )
    # Os dois vereditos chegam ao resumo pré-protocolo e ao parecer markdown.
    rv = credit_review.build_credit_review(res, inp)
    dv = rv["resumo"]["dscr_vereditos"]
    assert dv["dscr_minimo_observado"] == pol["dscr_minimo_observado"]
    assert dv["piso_dscr_politica_interna"] == 1.30
    assert dv["aprovado_politica_interna"] is True
    assert dv["veredito_checkup_basa"] == "Insatisfatório"
    assert dv["aprovado_checkup_basa"] is False
    assert dv["aprovado_consolidado"] is False
    md = credit_review.render_parecer_markdown(rv, inp)
    assert "política interna" in md and "Check_up BASA" in md


def test_AUD_MET_11_ajuda_nao_apresenta_130pct_nem_130x_como_regra_unica():
    """AUD-MET-17: textos de ajuda parametrizados por linha — nenhum card
    pode apresentar '130%' ou '1,30/1.30x' como exigência universal única."""
    from src import contextual_help, legal

    card = contextual_help.get_card("GARANTIAS")
    assert "exige cobertura mínima de 130%" not in card.por_que
    assert "depende da linha" in card.por_que
    assert "167%" in card.por_que and "PRONAF" in card.por_que

    # helper legal devolve pisos diferentes por linha (fonte única)
    txt_pronaf = legal.resumo_piso_cobertura_garantia_linha("PRONAF Mais Alimentos")
    txt_fno = legal.resumo_piso_cobertura_garantia_linha("FNO Empresarial")
    txt_outras = legal.resumo_piso_cobertura_garantia_linha("BNDES FINAME")
    assert txt_pronaf != txt_fno != txt_outras
    assert "50%" in txt_pronaf and "65%" in txt_pronaf
    assert "130%" in txt_fno and "100%" in txt_fno
    assert "167%" in txt_outras


def test_AUD_MET_12_parecer_trava_quando_comprometimento_excede_teto_oficial():
    """MOTOR §4.2 (CRÍTICA!AB13): comprometimento > 70% é trava de aprovação.
    Hoje projeto com VPL<0, TIR<0, comprometimento 120% e ICSD<1 sai como
    'seguir_com_ressalvas' (só 'travar' quando TODOS os anos falham)."""
    inp, res = _ev(preco_venda_principal_kg=2.0)
    ck = res["checkup_basa"]
    assert ck["comprometimento_maximo_pct"] > ck["teto_comprometimento_pct"]  # pré-condição
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] < 0  # pré-condição
    assert credit_review.build_credit_review(res, inp)["parecer"] == credit_review.PARECER_TRAVAR


@pytest.mark.parametrize("secao,chave", [
    ("indicadores_viabilidade", "vpl_liquido_12aa_rs"),
    ("indicadores_viabilidade", "tir_interna_6_anos_pct"),
    ("solvencia_bancaria", "media_icsd_cfads"),
])
@pytest.mark.parametrize("valor", [float("nan"), float("inf"), float("-inf")])
def test_AUD_MET_02_kpi_nao_finito_gera_bloqueador(secao, chave, valor):
    inp, res = _ev()
    res = copy.deepcopy(res)
    res[secao][chave] = valor
    rv = credit_review.build_credit_review(res, inp)
    assert rv["parecer"] == credit_review.PARECER_TRAVAR
    assert any("inválido" in b["item"] for b in rv["bloqueadores"])


def test_AUD_MET_02_num_rejeita_nan_e_inf():
    from src import checkup_basa
    for fn in (credit_review._num, checkup_basa._num):
        assert not fn(float("nan")) and not fn(float("inf")) and not fn(float("-inf"))
        assert fn(0.0) and fn(1) and not fn(True)
    assert endividamento_scr._to_float(float("inf")) == 0.0
    assert ps._to_float(float("inf")) == 0.0
