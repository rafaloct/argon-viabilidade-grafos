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
const alert = m => log.alertas.push(m), getSimulatorInputs = () => ({});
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

_AVISO = "const _AVISO_SALVAR = 'O projeto ainda não está salvo.';\n"


def _abre_pagina(hash_="", depois="", sessao=None, recusa=None):
    pagina = _PAGINA.replace("HASH", json.dumps(hash_)).replace(
        "SESSAO", json.dumps(sessao)).replace("RECUSA", json.dumps(recusa))
    return _roda_js(
        pagina + _AVISO + _funcao("_avisoNaoSalvo") + _funcao("evaluateProject") + _funcao("abrirGestao")
        + f"(async () => {{ {_abertura()}\n await new Promise(r => setTimeout(r, 0)); {depois} "
        "console.log(JSON.stringify({...log, projeto: activeProjectId, "
        "aviso: el('avisoNaoSalvo').textContent || '', trilha: el('avisoNaoSalvoTrilha').textContent || ''})); })();")


SALVA = "/projects/evaluate?persist=true&persist_graph=true"
CALCULA = "/projects/evaluate"
CLIQUE = "await evaluateProject();"
EQUIPE = {"access_token": "t"}


def test_abrir_a_pagina_calcula_sem_salvar_projeto():
    aberta = _abre_pagina(sessao=EQUIPE)
    assert aberta["urls"] == [CALCULA] and aberta["aviso"] == ""


def test_calcular_com_login_da_equipe_salva():
    r = _abre_pagina(depois=CLIQUE, sessao=EQUIPE)
    assert r["urls"][1:] == [SALVA] and r["tokens"][1] == "Bearer t"
    assert r["projeto"] == "novo" and r["aviso"] == ""
    # formulário, modelo pronto, "Ver meu resultado" e "Aplicar cenário"
    assert len(re.findall(r"evaluateProject\(\);", HTML)) == 4


def test_calcular_sem_login_mostra_o_resultado_e_avisa_so_no_painel_da_equipe():
    r = _abre_pagina(depois="activeProjectId = 'anterior'; " + CLIQUE)
    assert r["urls"][1:] == [CALCULA] and r["tokens"][1] is None
    assert r["projeto"] is None  # documentos do projeto anterior não valem para estes números
    assert "não está salvo" in r["aviso"] and r["trilha"] == ""


@pytest.mark.parametrize("recusa, saiu, trecho", [(401, True, "sessão venceu"), (403, False, "não permite salvar")])
def test_recusa_ao_salvar_nao_perde_o_calculo(recusa, saiu, trecho):
    r = _abre_pagina(depois=CLIQUE, sessao=EQUIPE, recusa=recusa)
    assert r["urls"][1:] == [SALVA, CALCULA]
    assert r["saiu"] is saiu and r["projeto"] is None
    assert trecho in r["aviso"] and r["trilha"] == r["aviso"]


def test_outro_erro_ao_salvar_aparece_e_nao_vira_calculo_sem_salvar():
    r = _abre_pagina(depois=CLIQUE, sessao=EQUIPE, recusa=502)
    assert r["urls"][1:] == [SALVA] and "Erro ao calcular projeto: recusado" in r["alertas"]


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
