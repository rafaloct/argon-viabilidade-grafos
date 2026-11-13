"""Testes do motor de revisão pré-protocolo (porte pt-BR do credit-DD-review).

O pacote de revisão é determinístico: consome o dict de resultado do motor
(``FinancialViabilityDAG.evaluate``) e os inputs MVPS, e emite bloqueadores,
verificações prioritárias, atenção geral, gaps de evidência e um parecer
(seguir / seguir_com_ressalvas / travar).
"""

import dataclasses

from src.credit_review import (
    DISCLAIMER_PARECER,
    PARECER_RESSALVAS,
    PARECER_SEGUIR,
    PARECER_TRAVAR,
    build_credit_review,
    render_parecer_markdown,
)
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    detect_missing_human_inputs,
)

CNPJ_TESTE = "12.345.678/0001-90"


def _evaluate(produto="Charque (kg)", **kw):
    inp = MinimumViableProjectInputs(razao_social="Charque Teste", municipio="Palmas",
                                   produto_principal=produto, **kw)
    return inp, FinancialViabilityDAG(inp).evaluate()


def test_parecer_seguir_projeto_completo():
    """Caso-base calibrado com os 7 nós-raiz preenchidos (cnpj incluído).

    Valores pinados do motor: media_icsd_cfads=6.04, vpl=417339.34,
    tir_6_anos=42.42% > TMA 12% — nenhuma regra de severidade dispara.
    """
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_SEGUIR
    assert review["bloqueadores"] == []
    assert review["verificacoes_prioritarias"] == []
    assert review["disclaimer"]
    assert review["proponente"] == "Charque Teste"
    assert review["resumo"]["media_icsd_cfads"] == 6.04
    assert review["resumo"]["campos_requires_confirmation"] == 0


def test_bloqueador_dados_ausentes():
    inp = MinimumViableProjectInputs(razao_social="", produto_principal="")
    review = build_credit_review({}, inp)
    assert review["parecer"] == PARECER_TRAVAR
    # um bloqueador por nó-raiz ausente + "Proponente não identificado"
    missing = detect_missing_human_inputs(dataclasses.asdict(inp))
    assert len(missing) >= 2
    assert len(review["bloqueadores"]) >= len(missing) + 1
    assert any(b["item"].startswith("Dado-raiz ausente") for b in review["bloqueadores"])
    assert any(b["item"] == "Proponente não identificado." for b in review["bloqueadores"])
    assert review["disclaimer"]
    for b in review["bloqueadores"]:
        assert b["por_que_importa"] and b["como_resolver"]


def test_verificacao_icsd_abaixo_piso():
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    kpis["solvencia_bancaria"]["politica"]["anos_abaixo_do_piso"] = [2]
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_RESSALVAS
    assert any("ICSD" in v["item"] and "2" in v["item"]
               for v in review["verificacoes_prioritarias"])


def test_bloqueador_icsd_sem_caixa():
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    kpis["solvencia_bancaria"]["media_icsd_cfads"] = 0.8
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_TRAVAR
    assert any("dívida" in b["item"] for b in review["bloqueadores"])


def test_bloqueador_usos_fontes():
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    kpis["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] = 100.0
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_TRAVAR
    assert any("Usos" in b["item"] and "Fontes" in b["item"]
               for b in review["bloqueadores"])


def test_atencao_sem_financiamento():
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    kpis["usos_e_fontes"]["financiamento_fomento_rs"] = 0.0
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_SEGUIR
    assert any("Sem demanda de crédito" in a["item"] for a in review["atencao_geral"])
    assert not any("crédito" in b["item"].lower() or "financiamento" in b["item"].lower()
                   for b in review["bloqueadores"])


def test_gaps_checklist_bloqueantes():
    inp, kpis = _evaluate()
    review = build_credit_review(kpis, inp)
    bloqueantes = [g for g in review["gaps_evidencia"] if g["bloqueia_protocolo"]]
    assert bloqueantes
    assert all(g["orgao_emissor"] for g in bloqueantes)
    assert all(g["fase"] for g in bloqueantes)
    assert all(g["doc"] and g["linha"] for g in bloqueantes)
    # bloqueantes vêm antes dos demais obrigatórios
    flags = [g["bloqueia_protocolo"] for g in review["gaps_evidencia"]]
    assert flags == sorted(flags, reverse=True)
    assert review["resumo"]["documentos_bloqueantes_total"] == len(bloqueantes)
    assert review["complementos_solicitados"]


def test_deterministico():
    inp, kpis = _evaluate()
    assert build_credit_review(kpis, inp) == build_credit_review(kpis, inp)


def test_nunca_quebra_kpis_none():
    """Inputs completos + resultado ausente → travar honesto (não 'seguir')."""
    inp, _ = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(None, inp)
    assert isinstance(review, dict)
    assert review["parecer"] == PARECER_TRAVAR
    assert any("motor" in b["item"] or "Resultado" in b["item"]
               for b in review["bloqueadores"])
    assert review["disclaimer"]


def test_travar_sem_resultado_motor():
    """Resultado vazio também bloqueia (dict presente, sem seções núcleo)."""
    inp, _ = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review({"observacao": "sem avaliação"}, inp)
    assert review["parecer"] == PARECER_TRAVAR
    assert any("motor de viabilidade ausente" in b["item"]
               for b in review["bloqueadores"])


def test_travar_resultado_motor_parcial():
    """Resultado parcial/truncado bloqueia: uma única seção núcleo não basta.

    Regressão M91: ``tem_resultado`` exige as três seções núcleo como dicts
    não vazios — antes, qualquer seção truthy admitia 'seguir' sem evidência
    de solvência.
    """
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(
        {"usos_e_fontes": {"usos_total_rs": 1}}, inp,
    )
    assert review["parecer"] == PARECER_TRAVAR
    assert any("motor de viabilidade ausente" in b["item"]
               for b in review["bloqueadores"])
    # e o resultado completo do motor segue emitindo 'seguir'
    assert build_credit_review(kpis, inp)["parecer"] == PARECER_SEGUIR


def test_autofinanciado_sem_bloqueador_icsd():
    """Projeto 100% próprio: motor emite media_icsd=0.0 sem dívida a servir.

    Não é insolvência — o bloqueador de ICSD não pode disparar; a atenção
    'sem demanda de crédito' segue presente.
    """
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    kpis["usos_e_fontes"]["financiamento_fomento_rs"] = 0.0
    kpis["solvencia_bancaria"]["media_icsd_cfads"] = 0.0
    kpis["solvencia_bancaria"]["icsd_cfads_ano_a_ano"] = [None] * 6
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_SEGUIR
    assert not any("dívida" in b["item"] for b in review["bloqueadores"])
    assert any("Sem demanda de crédito" in a["item"] for a in review["atencao_geral"])


def test_render_markdown():
    inp, kpis = _evaluate()
    review = build_credit_review(kpis, inp)
    md = render_parecer_markdown(review, inp)
    assert "PARECER" in md
    assert review["parecer"] in md
    for secao in ("Bloqueadores", "Verificações prioritárias", "Atenção geral",
                  "Gaps de evidência", "Complementos", "Perguntas", "Mitigação"):
        assert secao in md
    assert review["disclaimer"] in md
    assert DISCLAIMER_PARECER == review["disclaimer"]
    # chaves de checklist viram nomes legíveis no resumo
    assert "fno_basa" not in md
    assert "FNO" in md
    ultima = md.rstrip().splitlines()[-1]
    assert ultima.startswith("*") and ultima.endswith("*")


def test_template_inheritance_vai_para_verificacao():
    inp, kpis = _evaluate(produto="Queijo Coalho (kg)", cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(kpis, inp)
    verif = review["verificacoes_prioritarias"]
    assert any("REQUIRES_CONFIRMATION" in str(v) for v in verif)
    assert not any("REQUIRES_CONFIRMATION" in str(b) for b in review["bloqueadores"])
    assert review["resumo"]["campos_requires_confirmation"] > 0
