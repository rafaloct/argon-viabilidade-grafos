"""Testes do contrato "prévia ao vivo nunca cobre a navegação" — UXF-8.

Auditoria UX de produção v2 (docs/vault/24_AUDITORIA_UX_PRODUCAO_V2.md):
o card ``#trilhaLive`` (``PREVIA AO VIVO DO SEU PROJETO``) era
``position: fixed; bottom/right: 1rem`` e cobria parcialmente o botão
primário ("Ver meu resultado →") e o quadro informativo do FNO
(``#trilhaFinInfo``) na Etapa 3.

Contrato desta correção:

1. **Docked em fluxo, nunca fixed**: ``.trilha-live`` não usa mais
   ``position: fixed``. O JS move o elemento para dentro do
   ``.trilha-card`` da etapa ativa (2 ou 3), imediatamente antes de
   ``.trilha-nav`` — portanto, em fluxo, ele jamais sobrepõe os botões
   Voltar/Continuar nem o quadro do FNO.
2. **Flutuação preservada via sticky**: ``position: sticky;
   bottom: 1rem`` mantém o card flutuando no rodapé da viewport enquanto
   o produtor digita nas seções do meio da etapa (o sticky só o "puxa
   para cima"; nunca desce além de sua posição natural acima do nav).
3. **Recolhível**: botão ``.live-toggle`` alterna o estado ``.mini``,
   que esconde os KPIs e exibe o resumo de uma linha ``.live-mini``.

Se alguém recolocar ``position: fixed`` no card, remover o docking antes
de ``.trilha-nav`` ou apagar o botão de recolher, este teste quebra.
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
def live_css(html: str) -> str:
    m = re.search(r"\.trilha-live\s*\{([^}]*)\}", html)
    assert m, "bloco CSS .trilha-live não encontrado"
    return m.group(1)


@pytest.fixture(scope="module")
def step3(html: str) -> str:
    m = re.search(
        r'id="trilhaStep3"(.*?)(?=<div class="trilha-step"|$)', html, re.S
    )
    assert m, "trilhaStep3 não encontrado"
    return m.group(1)


@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Não é mais position: fixed — docked em fluxo acima de .trilha-nav
# ---------------------------------------------------------------------------


def test_previa_nao_usa_mais_position_fixed(live_css):
    assert "position: fixed" not in live_css, (
        ".trilha-live voltou a ser position:fixed — era o que cobria o "
        "botão primário e o quadro do FNO na Etapa 3 (UXF-8)"
    )


def test_previa_usa_sticky_no_rodape(live_css):
    assert "position: sticky" in live_css
    assert "bottom" in live_css, (
        "sticky sem bottom — o card perde a flutuação no rodapé da viewport"
    )


def test_dock_insere_card_antes_do_trilha_nav(html):
    # O alvo do dock é o .trilha-nav do card da etapa ativa.
    assert "_trilhaLiveDockTarget" in html
    m = re.search(
        r"function _trilhaLiveDockTarget\(step\)(.*?)\n    \}", html, re.S
    )
    assert m, "_trilhaLiveDockTarget não encontrado"
    assert ".trilha-card" in m.group(1) and ".trilha-nav" in m.group(1), (
        "dock não aponta para o .trilha-nav dentro do .trilha-card"
    )
    assert "insertBefore(bar, nav)" in html, (
        "card não é mais inserido antes de .trilha-nav — a prévia pode "
        "voltar a cobrir os botões Voltar/Continuar"
    )


def test_quadro_fno_permanece_acima_do_nav_na_etapa3(step3):
    # Ordem no DOM: #trilhaFinInfo → (#trilhaLive docked) → .trilha-nav.
    # O card ancorado nunca passa do nav, logo também nunca cobre o quadro.
    i_fin = step3.find('id="trilhaFinInfo"')
    i_nav = step3.find('class="trilha-nav"')
    assert i_fin != -1 and i_nav != -1
    assert i_fin < i_nav, (
        "#trilhaFinInfo precisa vir antes de .trilha-nav na Etapa 3 para o "
        "dock da prévia ficar entre eles"
    )


# ---------------------------------------------------------------------------
# 2. Recolher/expandir (.live-toggle + estado .mini + resumo .live-mini)
# ---------------------------------------------------------------------------


def test_botao_recolher_existe_no_card(html):
    assert 'class="live-toggle"' in html
    assert "trilhaLiveToggleMini" in html


def test_estado_mini_esconde_kpis_e_exibe_resumo(html):
    assert ".trilha-live.mini .live-mini" in html
    m = re.search(
        r"\.trilha-live\.mini\s+\.live-kpis,\s*\.trilha-live\.mini\s+\.live-note\s*\{[^}]*\}",
        html,
    )
    assert m, "regra .mini que esconde .live-kpis/.live-note não encontrada"
    assert "display: none" in m.group(0)


def test_resumo_mini_mantem_cifras_chave(html):
    m = re.search(r'<div class="live-mini">(.*?)</div>', html, re.S)
    assert m, "resumo .live-mini não encontrado na prévia"
    corpo = m.group(1)
    for frag in ("FNO", "VPL", "TIR"):
        assert frag in corpo, f"resumo recolhido perdeu a cifra {frag}"


def test_toggle_sincroniza_aria_e_rotulo(html):
    fn = re.search(r"function trilhaLiveToggleMini\(\)(.*?)\n    \}", html, re.S)
    assert fn, "trilhaLiveToggleMini não encontrado"
    apply = re.search(r"function _trilhaLiveApplyState\(\)(.*?)\n    \}", html, re.S)
    assert apply, "_trilhaLiveApplyState não encontrado"
    assert "aria-expanded" in apply.group(1)
    assert "recolher prévia" in apply.group(1)


# ---------------------------------------------------------------------------
# 3. Home continua servindo a prévia docked
# ---------------------------------------------------------------------------


def test_home_serve_previa_docked(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert 'id="trilhaLive"' in resp.text
    assert "_trilhaLiveDockTarget" in resp.text
