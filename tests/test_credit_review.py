"""Testes do motor de revisão pré-protocolo (porte pt-BR do credit-DD-review).

O pacote de revisão é determinístico: consome o dict de resultado do motor
(``FinancialViabilityDAG.evaluate``) e os inputs MVPS, e emite bloqueadores,
verificações prioritárias, atenção geral, gaps de evidência e um parecer
(seguir / seguir_com_ressalvas / travar).
"""

import dataclasses
import json

import pytest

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


def test_parecer_ressalvas_projeto_completo_garantia_abaixo_piso():
    """Caso-base calibrado com os 7 nós-raiz preenchidos (cnpj incluído).

    Valores pinados do motor: media_icsd_cfads=6.04, vpl=417339.34,
    tir_6_anos=42.42% > TMA 12% — nenhum bloqueador dispara, mas as travas
    de garantia do Check_up BASA (inicial 42,96% / final 102,64% < 130%)
    são NAO_CONFORME e viram verificações prioritárias (AUD-MET-04).
    """
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_RESSALVAS
    assert review["bloqueadores"] == []
    assert review["verificacoes_prioritarias"]
    assert all("motor" not in v["item"].lower() for v in review["verificacoes_prioritarias"])
    assert any("Garantias" in v["item"] for v in review["verificacoes_prioritarias"])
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
    # e o resultado completo do motor segue sem bloqueadores (ressalvas
    # apenas pelas garantias NAO_CONFORME do Check_up — AUD-MET-04)
    rv_ok = build_credit_review(kpis, inp)
    assert rv_ok["parecer"] == PARECER_RESSALVAS
    assert rv_ok["bloqueadores"] == []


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


def _achados_json(review) -> str:
    return json.dumps(
        [review["bloqueadores"], review["verificacoes_prioritarias"],
         review["atencao_geral"]],
        ensure_ascii=False,
    )


def test_toda_trava_nao_conforme_tem_achado_no_parecer():
    """AUD-MET-04: nenhuma trava Check_up NAO_CONFORME fica invisível —
    seu indicador ou valor formatado deve aparecer em algum achado."""
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(kpis, inp)
    texto = _achados_json(review)
    faltantes = []
    for codigo, trava in review["checkup_basa"]["travas_por_codigo"].items():
        if trava.get("status") != "NAO_CONFORME":
            continue
        indicador = str(trava.get("indicador") or "")
        valor = str(trava.get("valor_formatado") or "")
        if (indicador and indicador in texto) or (valor and valor in texto):
            continue
        faltantes.append(codigo)
    assert not faltantes, f"travas NAO_CONFORME sem achado: {faltantes}"


def test_caso_base_parecer_ressalvas_garantia_final_102():
    """AUD-MET-04: garantia final 102,64% (< 130%) não pode emitir 'seguir'."""
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(kpis, inp)
    trava = review["checkup_basa"]["travas_por_codigo"]["garantia_final_financiamento"]
    assert trava["status"] == "NAO_CONFORME" and trava["valor"] < 130.0
    assert review["parecer"] != PARECER_SEGUIR
    texto = _achados_json(review)
    assert "102,64%" in texto and "Garantias" in texto


def test_fase_garantia_contratacao_promove_trava_a_bloqueador():
    """AUD-MET-04: na fase de garantia/contratação, garantia NAO_CONFORME
    vira bloqueador (travar); sem fase informada permanece ressalva."""
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    payload = dataclasses.asdict(inp)
    assert build_credit_review(kpis, payload)["parecer"] == PARECER_RESSALVAS
    for fase in ("garantia", "contratacao"):
        rv = build_credit_review(kpis, {**payload, "fase_processo": fase})
        assert rv["parecer"] == PARECER_TRAVAR, f"fase={fase} → {rv['parecer']!r}"
        texto = json.dumps(rv["bloqueadores"], ensure_ascii=False)
        assert "Garantias" in texto, f"fase={fase} sem bloqueador de garantia"
        # promovida a bloqueador: não duplica como verificação
        assert not any(
            "Garantias" in v["item"] for v in rv["verificacoes_prioritarias"]
        ), f"fase={fase} duplicou garantia em verificações"


# ---------------------------------------------------------------------------
# FIX-MET-11 (AUD-MET-11) — trava de insolvência/comprometimento
# ---------------------------------------------------------------------------

_ITEM_INSOLVENCIA = "Insolvência: comprometimento"


def test_parecer_trava_insolvencia_vpl_tir_negativos_comprometimento_120(monkeypatch):
    monkeypatch.delenv("CREDIT_REVIEW_TRAVA_INSOLVENCIA", raising=False)
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE, preco_venda_principal_kg=2.0)
    ck = kpis["checkup_basa"]
    assert kpis["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] < 0
    assert kpis["indicadores_viabilidade"]["tir_interna_6_anos_pct"] < 0
    assert ck["comprometimento_maximo_pct"] > 100 > ck["teto_comprometimento_pct"]
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_TRAVAR
    assert any(b["item"].startswith(_ITEM_INSOLVENCIA) for b in review["bloqueadores"])


def test_dscr_entre_1_e_teto_e_ressalva_forte_nao_trava(monkeypatch):
    monkeypatch.delenv("CREDIT_REVIEW_TRAVA_INSOLVENCIA", raising=False)
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE, preco_venda_principal_kg=2.053)
    ck = kpis["checkup_basa"]
    assert 1.0 <= kpis["solvencia_bancaria"]["politica"]["dscr_minimo_observado"] < 1.43
    assert ck["comprometimento_maximo_pct"] > ck["teto_comprometimento_pct"]
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_RESSALVAS
    assert not any(b["item"].startswith(_ITEM_INSOLVENCIA) for b in review["bloqueadores"])
    assert any(v["item"].startswith("RESSALVA FORTE") for v in review["verificacoes_prioritarias"])


@pytest.mark.parametrize("valor", ["0", "false", "OFF"])
def test_flag_desligada_preserva_comportamento_anterior(monkeypatch, valor):
    monkeypatch.setenv("CREDIT_REVIEW_TRAVA_INSOLVENCIA", valor)
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE, preco_venda_principal_kg=2.0)
    review = build_credit_review(kpis, inp)
    assert review["parecer"] == PARECER_RESSALVAS
    assert not any(b["item"].startswith(_ITEM_INSOLVENCIA) for b in review["bloqueadores"])
    assert not any(v["item"].startswith("RESSALVA FORTE") for v in review["verificacoes_prioritarias"])


def test_caso_base_saudavel_nao_dispara_trava_insolvencia(monkeypatch):
    monkeypatch.delenv("CREDIT_REVIEW_TRAVA_INSOLVENCIA", raising=False)
    inp, kpis = _evaluate(cnpj_ou_cpf=CNPJ_TESTE)
    review = build_credit_review(kpis, inp)
    assert not any(b["item"].startswith(_ITEM_INSOLVENCIA) for b in review["bloqueadores"])


def test_disclaimer_descreve_trava_de_comprometimento():
    assert "NÃO PROTOCOLAR" in DISCLAIMER_PARECER
    assert "ressalva forte" in DISCLAIMER_PARECER
