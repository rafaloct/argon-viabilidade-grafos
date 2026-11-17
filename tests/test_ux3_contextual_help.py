"""Testes do contrato de ajuda contextual inline — UX-3.

Garante o contrato de auditabilidade do ``src/contextual_help.py``:

1. os 4 campos sensíveis da tarefa (FATURAMENTO, DIVIDAS, GARANTIAS,
   SOCIOS) têm card "por que pedimos isso" com por_que + onde_encontrar +
   exemplo;
2. cada uma das 6 etapas do wizard tem 1 exercício de pensamento;
3. ``GET /contextual-help`` expõe cards + exercícios;
4. cobertura obrigatória: todo conteúdo ``critico=True`` consta
   literalmente em ``src/static_index.html`` — se alguém remover um card
   ou um exercício da UI, este teste quebra;
5. os cards estão dentro do painel da etapa correta do wizard.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src import contextual_help

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def _stage_panel(html: str, stage: int) -> str:
    """Trecho do HTML entre ``data-wstage="N"`` e ``data-wstage="N+1"``.

    Algumas etapas têm mais de um painel (3=Custos e 4=Financeiro), então
    o recorte vai do primeiro ``data-wstage="N"`` até a etapa seguinte —
    cobrindo todos os painéis da etapa.
    """
    nxt = f'data-wstage="{stage + 1}"' if stage < 6 else "</form>"
    m = re.search(
        r'data-wstage="' + str(stage) + r'"(.*?)(?=' + re.escape(nxt) + r")",
        html,
        re.S,
    )
    return m.group(1) if m else ""


# --- campos sensíveis exigidos pela tarefa UX-3 ------------------------------

CAMPOS_SENSIVEIS = ["FATURAMENTO", "DIVIDAS", "GARANTIAS", "SOCIOS"]


@pytest.mark.parametrize("key", CAMPOS_SENSIVEIS)
def test_card_campo_sensivel_existe(key):
    card = contextual_help.get_card(key)
    assert card is not None, f"card {key} ausente no mapa"
    assert card.critico, f"card {key} deveria ser crítico"


def test_todo_card_tem_porque_onde_e_exemplo():
    for key, card in contextual_help.SENSITIVE_FIELD_CARDS.items():
        assert card.titulo.strip(), f"{key}: titulo vazio"
        assert card.por_que.strip(), f"{key}: por_que vazio"
        assert card.onde_encontrar.strip(), f"{key}: onde_encontrar vazio"
        assert card.exemplo.strip(), f"{key}: exemplo vazio"
        assert card.campo.strip(), f"{key}: campo vazio"


def test_helpers_de_card():
    assert contextual_help.get_card("garantias").titulo.startswith("Garantias")
    assert contextual_help.get_card("inexistente") is None
    crit = contextual_help.cards_criticos()
    assert set(crit) <= set(contextual_help.SENSITIVE_FIELD_CARDS)


# --- exercícios de pensamento por etapa --------------------------------------


def test_exercicio_para_cada_uma_das_6_etapas():
    etapas = {ex.etapa for ex in contextual_help.STAGE_EXERCISES}
    assert etapas == {1, 2, 3, 4, 5, 6}, f"etapas cobertas: {etapas}"


def test_todo_exercicio_tem_pergunta():
    for ex in contextual_help.STAGE_EXERCISES:
        assert ex.slug.strip(), f"etapa {ex.etapa}: slug vazio"
        assert ex.pergunta.strip(), f"etapa {ex.etapa}: pergunta vazia"


def test_exercicios_canonicos_da_fila():
    """Os exemplos da tarefa UX-3 estão preservados nos exercícios."""
    custos = contextual_help.get_exercise(3)
    assert "ração" in custos.pergunta and "frete" in custos.pergunta
    assert "embalagem" in custos.pergunta and "saco" in custos.pergunta
    financeiro = contextual_help.get_exercise(4)
    assert "mês" in financeiro.pergunta and "aperta" in financeiro.pergunta


def test_helper_get_exercise():
    assert contextual_help.get_exercise(1).slug == "Identificação"
    assert contextual_help.get_exercise(6).slug == "Revisão"
    assert contextual_help.get_exercise(0) is None
    assert contextual_help.get_exercise(7) is None


# --- endpoint da API ----------------------------------------------------------


def test_endpoint_contextual_help(client):
    r = client.get("/contextual-help")
    assert r.status_code == 200
    data = r.json()
    assert data["version"] == contextual_help.CONTEXTUAL_HELP_VERSION
    cards = {c["key"]: c for c in data["cards"]}
    assert set(cards) == set(contextual_help.SENSITIVE_FIELD_CARDS)
    assert cards["FATURAMENTO"]["por_que"].strip()
    assert len(data["exercises"]) == len(contextual_help.STAGE_EXERCISES)
    assert {e["etapa"] for e in data["exercises"]} == {1, 2, 3, 4, 5, 6}


# --- auditoria de cobertura na UI --------------------------------------------


def test_cobertura_cards_criticos_no_static_index(html):
    """Todo card crítico tem por_que + onde_encontrar + exemplo na SPA."""
    faltando = []
    for key, card in contextual_help.cards_criticos().items():
        for nome, texto in (
            ("titulo", card.titulo),
            ("por_que", card.por_que),
            ("onde_encontrar", card.onde_encontrar),
            ("exemplo", card.exemplo),
        ):
            if texto not in html:
                faltando.append(f"{key}: {nome} ausente na UI")
    assert not faltando, "Cobertura de cards UX-3 quebrada:\n" + "\n".join(faltando)


def test_cobertura_exercicios_criticos_no_static_index(html):
    """Todo exercício crítico aparece na SPA (caixa 'Pense com calma')."""
    faltando = [
        f"etapa {ex.etapa} ({ex.slug}): exercício ausente"
        for ex in contextual_help.exercicios_criticos()
        if ex.pergunta not in html
    ]
    assert not faltando, "Exercícios UX-3 ausentes:\n" + "\n".join(faltando)


def test_exercicio_dentro_da_etapa_correta(html):
    """Cada exercício consta dentro do painel data-wstage da sua etapa."""
    for ex in contextual_help.exercicios_criticos():
        painel = _stage_panel(html, ex.etapa)
        assert painel, f"painel da etapa {ex.etapa} não encontrado"
        assert ex.pergunta in painel, (
            f"exercício da etapa {ex.etapa} fora do painel data-wstage={ex.etapa}"
        )


# --- posicionamento dos cards nas etapas certas -------------------------------

CARD_ETAPA = {
    "FATURAMENTO": 4,   # sec-modulo-5 (Vendas Projetadas)
    "DIVIDAS": 4,       # sec-modulo-3 (Financiamento)
    "SOCIOS": 3,        # sec-modulo-2 (CAPEX/contrapartida)
    "GARANTIAS": 5,     # sec-wiz-documentos
}


@pytest.mark.parametrize("key,etapa", CARD_ETAPA.items())
def test_card_na_etapa_certa(html, key, etapa):
    card = contextual_help.get_card(key)
    painel = _stage_panel(html, etapa)
    assert painel, f"painel da etapa {etapa} não encontrado"
    assert f'data-why="{key.lower()}"' in painel, (
        f"card {key} não está no painel da etapa {etapa}"
    )
    assert card.por_que in painel, f"por_que de {key} fora da etapa {etapa}"


def test_quatro_cards_e_seis_exercicios_na_ui(html):
    assert len(re.findall(r'class="why-card"', html)) >= 4
    assert len(re.findall(r'class="wiz-exercise"', html)) >= 6
