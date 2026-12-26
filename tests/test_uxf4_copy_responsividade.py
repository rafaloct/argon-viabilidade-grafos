"""Testes do contrato "copy de viabilidade + barra sem overflow" — UXF-4.

Auditoria UX de produção (docs/vault/23_AUDITORIA_UX_PRODUCAO.md, atritos
UX 1, 3 e 4):

1. **Jargão de engenharia exposto**: a barra do Modo Técnico e os
   painéis usavam nomes internos da arquitetura ("14 Abas K-Dense",
   "Grafo DAG (Cytoscape)", "Engenharia reversa e reestruturação
   algorítmica", "Recalcular Grafo DAG", "Ver Monte Carlo") — linguagem
   de quem construiu o sistema, não de quem analisa viabilidade. A copy
   passou a usar os termos da análise bancária (Simulador,
   Demonstrativos, Dependências, Sensibilidade, Risco — nomenclatura do
   Modo Analista proposta no doc 23).
2. **Placeholders truncados**: "Ex.: Queijaria Capim Dourado —
   Associação de M..." e "Buscar nó (ex: rob, vpl, pef, obra" cortavam
   dentro do input — encurtados para caber na largura real.
3. **Overflow horizontal da barra de abas**: ``.nav-tabs`` usava
   ``overflow-x: auto`` e cortava o rótulo ("e-FNO Di...") em desktop —
   agora ``flex-wrap: wrap`` quebra a linha em vez de esconder abas.

Os painéis didáticos "!" (``.explain-panel``) mantêm as definições
técnicas (K-Dense, DAG, Tornado, Monte Carlo) de propósito — a função
deles é ensinar o termo, não navegar. O contrato cobre o cromo de
navegação (abas, títulos, subtítulos, botões, placeholders, legendas).

Se alguém recolocar jargão de engenharia nos rótulos, devolver
placeholders longos ou remover o wrap da barra, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def nav_tabs(html: str) -> str:
    m = re.search(r'<div class="nav-tabs">(.*?)</div>', html, re.S)
    assert m, "bloco .nav-tabs não encontrado no static_index.html"
    return m.group(1)


@pytest.fixture(scope="module")
def nav_tabs_css(html: str) -> str:
    m = re.search(r"\.nav-tabs\s*\{([^}]+)\}", html)
    assert m, "regra CSS .nav-tabs não encontrada"
    return m.group(1)


@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Jargão de engenharia fora do cromo de navegação
# ---------------------------------------------------------------------------


def test_nav_tabs_sem_jargao_de_engenharia(nav_tabs):
    for jargao in ("K-Dense", "Cytoscape", "DAG", "Tornado", "Monte Carlo"):
        assert jargao not in nav_tabs, (
            f"barra de abas voltou a exibir jargão interno '{jargao}' — "
            "usar termo de análise de viabilidade (doc 23)"
        )


def test_nav_tabs_usa_nomenclatura_modo_analista(nav_tabs):
    # Nomenclatura proposta na auditoria: Simulador, Demonstrativos,
    # Dependências, Sensibilidade, Risco.
    for rotulo in ("Simulador", "Demonstrativos", "Dependências",
                   "Sensibilidade", "Risco"):
        assert rotulo in nav_tabs, f"aba '{rotulo}' sumiu da barra"


def test_abas_renomeadas_nao_cortam_e_identificam_destino(nav_tabs):
    assert "e-FNO (BASA)" in nav_tabs
    assert "e-FNO Digital" not in nav_tabs  # rótulo que a auditoria viu cortado
    assert "139 Municípios" in nav_tabs
    assert "Coleta de Dados" in nav_tabs


def test_subtitulo_simulador_sem_engenharia_reversa(html):
    assert "Engenharia reversa" not in html
    assert "reestruturação algorítmica" not in html


def test_titulos_de_painel_em_termos_de_viabilidade(html):
    assert "Demonstrativos recalculados pelo motor" in html  # F03: sem claim bancária
    assert "Mapa de Dependências do Cálculo" in html
    assert "Mega-Painel Vertical" not in html
    assert "Padrão K-Dense AI)" not in html
    assert "(Cytoscape.js)" not in html
    assert "K-Dense AI Architecture" not in html


def test_botoes_em_termos_de_viabilidade(html):
    assert "Recalcular Viabilidade" in html
    assert "Ver Dependências" in html
    assert "Ver Sensibilidade" in html
    assert "Ver Simulação de Risco" in html
    for antigo in ("Recalcular Grafo DAG", "Ver Grafo Interativo",
                   "Ver Tornado", "Ver Monte Carlo"):
        assert antigo not in html, f"botão '{antigo}' voltou ao jargão"


def test_carregamento_do_mapa_sem_jargao(html):
    assert "Carregando Grafo DAG" not in html
    assert "Carregando mapa de dependências" in html


# ---------------------------------------------------------------------------
# 2. Placeholders curtos o suficiente para a largura do input
# ---------------------------------------------------------------------------


def _placeholder(html: str, element_id: str) -> str:
    m = re.search(rf'id="{element_id}"[^>]*placeholder="([^"]*)"', html)
    assert m, f"placeholder do #{element_id} não encontrado"
    return m.group(1)


def test_placeholder_nome_do_projeto_cabia_no_input(html):
    ph = _placeholder(html, "trilhaNome")
    assert "Associação" not in ph, "placeholder voltou a truncar no input"
    assert len(ph) <= 40, f"placeholder longo demais para o campo: {ph!r}"


def test_placeholder_busca_do_mapa_curto(html):
    ph = _placeholder(html, "graphFilterInput")
    assert "rob" not in ph and "pef" not in ph, (
        "placeholder da busca voltou a listar ids internos truncados"
    )
    assert len(ph) <= 40, f"placeholder longo demais para o input: {ph!r}"
    assert "Buscar" in ph


# ---------------------------------------------------------------------------
# 3. Barra de abas sem overflow horizontal (wrap em vez de scroll)
# ---------------------------------------------------------------------------


def test_nav_tabs_quebra_linha_em_vez_de_overflow(nav_tabs_css):
    assert re.search(r"flex-wrap\s*:\s*wrap", nav_tabs_css), (
        ".nav-tabs sem flex-wrap: wrap — abas voltam a transbordar"
    )
    assert "overflow-x" not in nav_tabs_css, (
        ".nav-tabs voltou ao scroll horizontal que cortava rótulos "
        "em desktop (atrito 1 da auditoria)"
    )


def test_home_serve_copy_nova(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Grafo DAG (Cytoscape)" not in resp.text
    assert "Demonstrativos" in resp.text
    assert "Dependências" in resp.text
