import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
HTML = (Path(__file__).resolve().parents[1] / "src" / "static_index.html").read_text(encoding="utf-8")

def test_login_equipe_form_submit_e_autocomplete():
    assert 'onsubmit="event.preventDefault();doLogin()"' in HTML
    assert 'autocomplete="username"' in HTML
    assert 'autocomplete="current-password"' in HTML
    assert 'id="loginBtn" type="submit"' in HTML

def test_login_equipe_erro_inline_sem_alert():
    assert 'id="loginErro" role="alert"' in HTML
    bloco = HTML.split("async function doLogin()")[1].split("function doLogout()")[0]
    assert "_loginErro('Login recusado" in bloco
    assert "alert(" not in bloco
    assert "toLowerCase()" in bloco
    assert "btn.disabled = true" in bloco


def _funcao(nome):
    """Código de uma função de primeiro nível do script (fecha com 4 espaços)."""
    return re.search(rf"^    (?:async )?function {nome}\(.*?^    }}$", HTML, re.S | re.M).group(0)


def _abertura():
    return HTML.split("window.addEventListener('DOMContentLoaded', () => {")[-1].split("\n    });")[0]


def _roda_js(codigo):
    if not shutil.which("node"):
        pytest.skip("node ausente")
    saida = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=30)
    assert saida.returncode == 0, saida.stderr
    return json.loads(saida.stdout)


# Página mínima: executa o código real de abertura e registra o que aconteceu.
_PAGINA = """
const log = {urls: [], tokens: [], abas: [], tecnico: false, foco: null, saiu: false, alertas: []};
let graphDataCache, lastEvaluatedResult, activeProjectId = null, sessao = SESSAO;
const els = {}, el = id => els[id] = els[id] || {id, style: {}, focus() { log.foco = id; }, scrollIntoView() {}};
const document = {getElementById: el};
const location = {hash: HASH};
const alert = m => log.alertas.push(m), getSimulatorInputs = () => ({...campos});
const _auth = () => sessao, _authClear = () => { sessao = null; log.saiu = true; };
const initTrilhaMunicipios = () => {}, initTrilhaPresets = () => {}, aiMicInit = () => {}, wizInit = () => {};
const toggleExpertMode = v => { log.tecnico = v; }, switchTab = n => log.abas.push(n);
const requestCredReview = () => { throw new Error('fim do teste'); };
const fetchJsonWithRetry = async (u, o) => {
  log.urls.push(u); log.tokens.push((o.headers || {}).Authorization || null);
  const salva = u.includes('persist=true');
  if (salva && RECUSA) throw Object.assign(new Error('recusado'), {status: RECUSA});
  return salva ? {project_id: 'novo'} : {};
};
"""

_AVISO = "let _inputsSalvos = null, campos = {preco: 1};\n"


def _abre_pagina(hash_="", depois="", sessao=None, recusa=None):
    pagina = _PAGINA.replace("HASH", json.dumps(hash_)).replace(
        "SESSAO", json.dumps(sessao)).replace("RECUSA", json.dumps(recusa))
    return _roda_js(
        pagina + _AVISO + _funcao("_estadoSalvar") + _funcao("salvarProjeto") + _funcao("evaluateProject") + _funcao("abrirGestao")
        + f"(async () => {{ {_abertura()}\n await new Promise(r => setTimeout(r, 0)); {depois} "
        "console.log(JSON.stringify({...log, projeto: activeProjectId, "
        "estado: el('salvarEstado').textContent, mostra: el('salvarBtn').style.display, botao: el('salvarBtn').textContent, travado: el('salvarBtn').disabled, "
        "trilha: el('salvarProjetoTrilha').style.display})); })();")


SALVA = "/projects/evaluate?persist=true&persist_graph=true"
CALCULA = "/projects/evaluate"
CLIQUE = "await evaluateProject();"
SALVAR = "await salvarProjeto();"
EQUIPE = {"access_token": "t"}


def test_calcular_nunca_salva():
    for sessao in (None, EQUIPE):
        r = _abre_pagina(depois=CLIQUE + CLIQUE, sessao=sessao)
        assert r["urls"] == [CALCULA] * 3 and r["tokens"] == [None] * 3
        assert r["projeto"] is None and r["travado"] is False
    # formulário, modelo pronto, "Ver meu resultado" e "Aplicar cenário" só calculam;
    # o único que salva é o botão.
    assert len(re.findall(r"evaluateProject\(\);", HTML)) == 4
    assert HTML.count("evaluateProject({ persist: true })") == 1
    assert HTML.count('onclick="salvarProjeto()"') == 2


def test_salvar_com_login_guarda_uma_vez():
    r = _abre_pagina(depois=CLIQUE + SALVAR, sessao=EQUIPE)
    assert r["urls"][1:] == [CALCULA, SALVA] and r["tokens"][-1] == "Bearer t"
    assert r["projeto"] == "novo"
    assert (r["estado"], r["mostra"], r["travado"]) == ("Projeto salvo com estes números.", "none", True)
    assert r["trilha"] == "flex"


def test_recalcular_igual_mantem_salvo_e_mudar_numero_pede_novo_salvamento():
    igual = _abre_pagina(depois=SALVAR + CLIQUE, sessao=EQUIPE)
    assert igual["projeto"] == "novo" and igual["travado"] is True
    mudou = _abre_pagina(depois=SALVAR + "campos.preco = 2;" + CLIQUE, sessao=EQUIPE)
    assert mudou["projeto"] is None  # documentos do projeto salvo não valem para outros números
    assert (mudou["botao"], mudou["mostra"], mudou["travado"]) == ("Salvar projeto", "", False)
    # Voltar ao número antigo não ressuscita o projeto anterior.
    voltou = _abre_pagina(depois=SALVAR + "campos.preco = 2;" + CLIQUE + "campos.preco = 1;" + CLIQUE, sessao=EQUIPE)
    assert voltou["projeto"] is None


def test_salvar_sem_login_leva_ao_login_e_nao_perde_os_numeros():
    r = _abre_pagina(depois=CLIQUE + SALVAR)
    assert r["urls"] == [CALCULA] * 2
    assert r["abas"] == ["processos"] and r["foco"] == "loginEmail"
    assert r["botao"] == "Entrar para salvar" and "Só a equipe salva" in r["estado"]
    assert r["trilha"] == "none"  # o produtor não vê a caixa


@pytest.mark.parametrize("recusa, saiu, trecho, botao", [
    (401, True, "sessão venceu", "Entrar para salvar"), (403, False, "não permite salvar", "Salvar projeto")])
def test_recusa_ao_salvar_nao_perde_o_calculo(recusa, saiu, trecho, botao):
    r = _abre_pagina(depois=SALVAR, sessao=EQUIPE, recusa=recusa)
    assert r["urls"][1:] == [SALVA, CALCULA]
    assert r["saiu"] is saiu and r["projeto"] is None
    assert trecho in r["estado"] and r["botao"] == botao and r["travado"] is False
    assert r["trilha"] == "flex"  # quem tinha entrado vê o aviso também na Trilha


def test_outro_erro_ao_salvar_aparece_e_libera_o_botao():
    r = _abre_pagina(depois=SALVAR, sessao=EQUIPE, recusa=502)
    assert r["urls"][1:] == [SALVA] and "Erro ao salvar projeto: recusado" in r["alertas"]
    assert r["projeto"] is None and r["travado"] is False


def test_pagamento_da_taxa_pede_projeto_salvo():
    bloco = _funcao("checkoutTaxaElaboracao")
    assert bloco.index("if (!activeProjectId)") < bloco.index("fetch('/pagamentos/")


def test_link_da_equipe_abre_direto_no_login():
    aberta = _abre_pagina("#gestao")
    assert aberta["tecnico"] is True
    assert aberta["abas"] == ["processos"]
    assert aberta["foco"] == "loginEmail"
    dart = (RAIZ / "apps/desenvolve_to_flutter/lib/main.dart").read_text(encoding="utf-8")
    assert "rotaEquipe = '/equipe#gestao'" in dart


def test_equipe_sem_atalho_abre_como_antes():
    aberta = _abre_pagina()
    assert aberta["tecnico"] is False and aberta["abas"] == []
