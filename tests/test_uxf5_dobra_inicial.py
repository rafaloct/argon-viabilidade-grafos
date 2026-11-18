"""Testes do contrato "dobra inicial leve" — UXF-5.

Auditoria UX de produção (docs/vault/23_AUDITORIA_UX_PRODUCAO.md, atrito
"Primeira dobra pesada" e proposta "Assistente IA -> acionador discreto
abrindo gaveta sob demanda"):

1. **Assistente IA recolhido**: o bloco ``#aiAssistBox`` ocupava o topo da
   Etapa 1 e empurrava o formulário para baixo da dobra. Virou uma gaveta
   ``<details class="ai-gaveta">`` fechada por padrão, aberta pelo
   acionador discreto "Prefere contar por áudio ou texto?" — toda a
   funcionalidade (textarea, Analisar, mic, reply) permanece intacta.
2. **Link duplicado removido**: a Trilha tinha três entradas concorrentes
   para o mesmo destino ("Sou técnico / analista → abrir plataforma
   completa" na Etapa 1 e "abrir modo técnico" no callout final). Resta
   uma única entrada persistente no cabeçalho — "Visão do Analista →" —
   que alterna nos dois sentidos ("← Visão do Produtor" dentro do modo
   analista). O CTA contextual "Ver análise completa (modo técnico)" da
   Etapa 4 permanece: é ação de tarefa pós-resultado, não navegação
   duplicada na dobra inicial.

Se alguém reabrir o bloco da IA por padrão, recolocar links concorrentes
para o modo técnico ou remover a entrada única do cabeçalho, este teste
quebra.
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
def gaveta(html: str) -> str:
    m = re.search(
        r'<details class="ai-gaveta"[^>]*>(.*?)</details>', html, re.S
    )
    assert m, "gaveta <details class=\"ai-gaveta\"> não encontrada"
    return m.group(0)


@pytest.fixture(scope="module")
def header(html: str) -> str:
    m = re.search(r"<header[^>]*>(.*?)</header>", html, re.S)
    assert m, "<header> não encontrado"
    return m.group(1)


@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Assistente IA como gaveta sob demanda (não empurra o formulário)
# ---------------------------------------------------------------------------


def test_assistente_recolhido_em_gaveta_fechada(gaveta):
    tag = gaveta.split(">", 1)[0]
    assert "open" not in tag, (
        "gaveta da IA nasceu aberta — o bloco voltou a empurrar o "
        "formulário para baixo da dobra (atrito da auditoria)"
    )


def test_acionador_discreto_com_copy_da_spec(gaveta):
    m = re.search(r"<summary>(.*?)</summary>", gaveta, re.S)
    assert m, "summary da gaveta ausente"
    assert "Prefere contar por áudio ou texto?" in m.group(1)


def test_funcionalidade_do_assistente_preservada(gaveta):
    for frag in ('id="aiAssistBox"', 'id="aiTranscript"',
                 "aiAssistAnalyze()", 'id="aiMicBtn"', 'id="aiAssistReply"'):
        assert frag in gaveta, f"{frag} sumiu ao recolher a gaveta"


def test_assistente_nao_volta_a_ser_bloco_sempre_visivel(html):
    # #aiAssistBox só pode existir dentro da gaveta — não pode haver um
    # segundo bloco solto na Etapa 1.
    assert html.count('id="aiAssistBox"') == 1


# ---------------------------------------------------------------------------
# 2. Entrada única "Visão do Analista" no cabeçalho (sem links concorrentes)
# ---------------------------------------------------------------------------


def test_entrada_unica_no_cabecalho(header):
    assert 'id="analistaLink"' in header
    assert "Visão do Analista" in header
    assert "toggleAnalista()" in header


def test_apenas_uma_entrada_visao_do_analista(html):
    # Uma única entrada renderizada na página: o JS troca o rótulo para
    # "← Visão do Produtor" dentro do modo analista (strings em <script>
    # não são entradas de navegação).
    sem_script = re.sub(r"<script.*?</script>", "", html, flags=re.S)
    assert sem_script.count("Visão do Analista") == 1
    assert sem_script.count('id="analistaLink"') == 1


def test_links_duplicados_removidos(html):
    for frag in ("Sou técnico / analista", "abrir plataforma completa",
                 "abrir modo técnico", "expert-callout", "expert-link"):
        assert frag not in html, (
            f"link duplicado '{frag}' voltou — manter só a entrada do "
            "cabeçalho (UXF-5)"
        )


def test_cta_contextual_da_etapa4_preservado(html):
    # Ação de tarefa após o resultado — não é navegação duplicada da dobra.
    assert "Ver análise completa (modo técnico)" in html


def test_toggle_bidirecional_sincroniza_rotulo(html):
    assert "function toggleAnalista()" in html
    m = re.search(r"function toggleExpertMode\(show\).*?Visão do Produtor",
                  html, re.S)
    assert m, "toggleExpertMode não sincroniza o rótulo do cabeçalho"


# ---------------------------------------------------------------------------
# 3. Home serve a nova dobra
# ---------------------------------------------------------------------------


def test_home_serve_dobra_leve(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "Visão do Analista" in resp.text
    assert "Prefere contar por áudio ou texto?" in resp.text
    assert "Sou técnico / analista" not in resp.text
