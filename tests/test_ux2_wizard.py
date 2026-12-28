"""Testes do contrato estático do wizard progressivo — UX-2.

Garante que ``src/static_index.html`` mantém o stepper de 6 etapas
(Identificação → Enquadramento → Custos → Financeiro → Documentos →
Revisão) sobre o formulário técnico, com barra de progresso, navegação
voltar/avançar, perguntas condicionais e modo formulário completo
alternativo. Se alguém remover uma etapa, uma função-chave ou um campo
migrado entre painéis, este teste quebra.
"""

import re
from pathlib import Path

import pytest

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def _count_id(html: str, element_id: str) -> int:
    return len(re.findall(r'id="' + re.escape(element_id) + r'"', html))


# --- estrutura das 6 etapas --------------------------------------------------

ETAPAS = ["Identificação", "Enquadramento", "Custos", "Financeiro", "Documentos", "Revisão"]


def test_seis_etapas_marcadas(html):
    """Todo painel do formulário técnico pertence a uma das 6 etapas."""
    stages = set(re.findall(r'data-wstage="(\d)"', html))
    assert stages == {"1", "2", "3", "4", "5", "6"}, f"etapas presentes: {stages}"


def test_rail_tem_os_seis_pontos_nomeados(html):
    rail = re.search(r'<div class="wiz-rail" id="wizRail">(.*?)</div>\s*<div class="wiz-mode-toggle">', html, re.S)
    assert rail, "rail do wizard não encontrada"
    for nome in ETAPAS:
        assert nome in rail.group(1), f"etapa '{nome}' ausente no rail"


def test_paineis_dedicados_existem(html):
    """Enquadramento, Documentos e Revisão são painéis novos dedicados."""
    for pid in ("sec-wiz-enquadramento", "sec-wiz-documentos", "sec-wiz-revisao"):
        assert f'id="{pid}"' in html, f"painel {pid} ausente"


# --- navegação e progresso ---------------------------------------------------


def test_chrome_progresso_e_cabecalho(html):
    for eid in ("wizChrome", "wizRail", "wizProgressFill", "wizStageTitle", "wizStageSub"):
        assert _count_id(html, eid) == 1, f"id {eid} deveria existir exatamente 1x"


def test_botoes_voltar_avancar(html):
    assert _count_id(html, "wizBtnPrev") == 1
    assert _count_id(html, "wizBtnNext") == 1
    assert 'onclick="wizPrev()"' in html
    assert 'onclick="wizNext()"' in html


def test_funcoes_nucleo_do_wizard(html):
    for fn in ("wizGoTo", "wizNext", "wizPrev", "wizSetMode", "wizShowStage",
               "wizApplyConditionals", "wizRenderReview", "wizInit"):
        assert re.search(r"function " + fn + r"\s*\(", html), f"função {fn} ausente"


def test_modulos_de_entrada_mapeados_para_etapas(html):
    """goToModule deve delegar os módulos de entrada (1-5) ao wizard."""
    m = re.search(r"WIZ_MODULE_STAGE\s*=\s*\{([^}]*)\}", html)
    assert m, "mapa módulo→etapa ausente"
    mapa = m.group(1)
    for mod in ("1", "2", "3", "4", "5"):
        assert re.search(mod + r"\s*:", mapa), f"módulo {mod} não mapeado"


# --- modo formulário completo alternativo ------------------------------------


def test_toggle_modo_completo(html):
    assert 'id="wizModeGuided"' in html
    assert 'id="wizModeFull"' in html
    assert "wizSetMode('guided')" in html
    assert "wizSetMode('full')" in html
    assert "Formulário completo" in html


def test_regra_css_modo_guiado(html):
    """No modo guiado, só o painel .wiz-on aparece; fora dele, tudo visível."""
    assert re.search(r"#viabilityForm\.wiz-guided \[data-wstage\]\s*\{[^}]*display:\s*none", html)
    assert re.search(r"#viabilityForm\.wiz-guided \[data-wstage\]\.wiz-on\s*\{[^}]*display:\s*block", html)


def test_modo_persistido_em_localstorage(html):
    assert "dto_wiz_mode" in html, "modo guiado/completo deveria persistir"


# --- perguntas condicionais --------------------------------------------------


def test_campos_condicionais_marcados(html):
    conds = set(re.findall(r'data-cond="([a-z_]+)"', html))
    assert {"subproduto", "bom", "st", "cesta"} <= conds, f"data-cond presentes: {conds}"


def test_condicionais_por_setor_regime_e_checkbox(html):
    """As regras precisam ler setor, regime de consumo e o checkbox de ICMS-ST."""
    fn = re.search(r"function wizCondVisible\(cond\)(.*?)function ", html, re.S)
    assert fn, "wizCondVisible ausente"
    corpo = fn.group(1)
    for gatilho in ("setor", "regimeConsumo", "aplicarIcmsSt"):
        assert gatilho in corpo, f"condicional não consulta {gatilho}"


def test_hints_contextuais_por_municipio_e_programa(html):
    for hint in ("wizMunHint", 'data-cond-hint="teto"', 'data-cond-hint="pronampe"',
                 'data-cond-hint="nofno"', 'data-cond-hint="inovacao"'):
        assert hint in html, f"hint condicional {hint} ausente"
    assert "wizMunicipioHint" in html
    assert "wizPorteEstimado" in html or "wizPorteFaixa" in html


# --- integridade dos campos migrados -----------------------------------------

CAMPOS_MIGRADOS = [
    # movidos para o painel Enquadramento (etapa 2)
    "programaFomento", "regimeTributario", "regimeConsumo", "produtoCestaBasica",
    "metodoTma", "proLaboreClassificacao", "csllEmCaixa", "icmsCreditoDetalhado",
    "cnaePrincipal",
    # movidos para o painel Documentos (etapa 5)
    "dataDocumento", "garantiasBancarias",
    # ações de dossiê movidas do resultsPanel para a etapa 5
    "btnGoogleDoc", "googleDocStatus", "btnCheckoutTaxa", "checkoutTaxaStatus",
]


@pytest.mark.parametrize("element_id", CAMPOS_MIGRADOS)
def test_campo_migrado_existe_uma_vez(html, element_id):
    """Campos remanejados entre etapas não podem sumir nem duplicar id."""
    assert _count_id(html, element_id) == 1, f"id {element_id}: {_count_id(html, element_id)}x"


def test_campos_migrados_dentro_das_etapas_certas(html):
    """programaFomento na etapa 2; dataDocumento e garantias na etapa 5."""
    enq = re.search(r'id="sec-wiz-enquadramento"(.*?)data-wstage="3"', html, re.S)
    assert enq and 'id="programaFomento"' in enq.group(1)
    docs = re.search(r'id="sec-wiz-documentos"(.*?)data-wstage="6"', html, re.S)
    assert docs and 'id="dataDocumento"' in docs.group(1)
    assert docs and 'id="garantiasBancarias"' in docs.group(1)


# --- tela de revisão ----------------------------------------------------------


def test_tela_revisao_renderiza_resumo(html):
    assert 'id="wizReviewBody"' in html
    assert 'id="wizReviewWarn"' in html
    assert 'id="wizKpiStrip"' in html
    fn = re.search(r"function wizRenderReview\(\)(.*?)function ", html, re.S)
    assert fn, "wizRenderReview ausente"
    corpo = fn.group(1)
    for campo in ("razaoSocial", "municipio", "programaFomento", "pctFinanciamento"):
        assert campo in corpo, f"revisão não resume {campo}"


def test_submit_row_vive_na_revisao(html):
    """O submit do formulário foi para a etapa 6 (revisão final)."""
    rev = re.search(r'id="sec-wiz-revisao".*?id="btnSubmit"', html, re.S)
    assert rev, "btnSubmit deveria estar no painel de Revisão"


# --- hooks de integração ------------------------------------------------------


def test_wizard_inicializa_no_load_e_no_modo_tecnico(html):
    assert re.search(r"DOMContentLoaded[^}]*wizInit\(\)", html), "wizInit ausente no boot"
    assert re.search(r"function toggleExpertMode\(show\).*?wizInit\(\)", html, re.S)


def test_condicionais_reativas_ao_formulario(html):
    assert re.search(r"addEventListener\('change',\s*\(\)\s*=>\s*\{\s*wizApplyConditionals\(\);", html)


def test_sync_trilha_atualiza_condicionais(html):
    fn = re.search(r"function trilhaSyncToEngine\(\)(.*?)\n    }", html, re.S)
    assert fn and "wizApplyConditionals()" in fn.group(1), "trilhaSyncToEngine não avisa o wizard"
