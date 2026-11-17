"""Testes do mapa de linguagem simples (plain language) — UX-1.

Garante o contrato de auditabilidade do ``src/plain_language.py``:

1. traduções canônicas da fila (NCG → 'dinheiro parado no giro',
   ICSD → 'folga de caixa p/ banco', TIR → 'rentabilidade');
2. todo termo tem rótulo + tooltip de exatamente 1 frase;
3. ``GET /plain-language`` expõe o glossário completo;
4. cobertura obrigatória: para cada termo ``critico=True``, o rótulo e o
   tooltip constam literalmente em ``src/static_index.html`` — se alguém
   remover o label traduzido ou a dica de 1 frase da UI, este teste quebra.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src import plain_language

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


# --- traduções canônicas exigidas pela tarefa UX-1 ---------------------------


def test_traducoes_canonicas_da_fila():
    assert plain_language.rotulo("NCG") == "dinheiro parado no giro"
    assert plain_language.rotulo("ICSD") == "folga de caixa p/ banco"
    assert plain_language.rotulo("TIR") == "rentabilidade"


# --- integridade do mapa ----------------------------------------------------


def test_todo_termo_tem_rotulo_e_tooltip():
    for key, termo in plain_language.PLAIN_LANGUAGE_MAP.items():
        assert termo.termo.strip(), f"{key}: termo vazio"
        assert termo.rotulo.strip(), f"{key}: rotulo vazio"
        assert termo.tooltip.strip(), f"{key}: tooltip vazio"


def test_tooltip_e_uma_frase_so():
    for key, termo in plain_language.PLAIN_LANGUAGE_MAP.items():
        tip = termo.tooltip.strip()
        assert tip.endswith("."), f"{key}: tooltip não termina em ponto"
        corpo = tip[:-1]
        assert "." not in corpo, f"{key}: tooltip com mais de uma frase"
        assert "!" not in corpo and "?" not in corpo, f"{key}: tooltip não é 1 frase"


def test_termos_criticos_sao_subconjunto():
    crit = plain_language.termos_criticos()
    assert crit
    assert set(crit) <= set(plain_language.PLAIN_LANGUAGE_MAP)
    assert all(t.critico for t in crit.values())
    for key in ("NCG", "ICSD", "TIR"):
        assert key in crit, f"{key} deveria ser crítico"


def test_helpers_fallback_e_case():
    assert plain_language.rotulo("tir") == "rentabilidade"
    assert plain_language.tooltip("ncg").endswith(".")
    assert plain_language.get_termo("inexistente") is None
    assert plain_language.rotulo("inexistente") == "inexistente"
    assert plain_language.tooltip("inexistente") == ""


# --- endpoint da API ---------------------------------------------------------


def test_endpoint_plain_language(client):
    r = client.get("/plain-language")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == len(plain_language.PLAIN_LANGUAGE_MAP)
    assert data["version"] == plain_language.PLAIN_LANGUAGE_VERSION
    por_key = {g["key"]: g for g in data["glossary"]}
    assert por_key["NCG"]["rotulo"] == "dinheiro parado no giro"
    assert por_key["TIR"]["tooltip"].endswith(".")


# --- auditoria de cobertura na UI -------------------------------------------


def test_cobertura_critica_no_static_index(html):
    """Todo termo crítico tem rótulo simples + tooltip aplicados na SPA."""
    faltando = []
    for key, termo in plain_language.termos_criticos().items():
        if termo.rotulo.lower() not in html.lower():
            faltando.append(f"{key}: rótulo '{termo.rotulo}' ausente")
        if termo.tooltip not in html:
            faltando.append(f"{key}: tooltip ausente")
    assert not faltando, "Cobertura plain language quebrada:\n" + "\n".join(faltando)


def test_termo_critico_tem_tooltip_na_ui(html):
    """Cada rótulo crítico aparece com dica de 1 frase (atributo title)."""
    for key, termo in plain_language.termos_criticos().items():
        assert termo.tooltip in html, f"{key}: tooltip de 1 frase não está na UI"
