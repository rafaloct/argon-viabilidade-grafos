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
const log = {urls: [], abas: [], tecnico: false, foco: null};
let graphDataCache, lastEvaluatedResult, activeProjectId = null;
const el = id => ({id, style: {}, focus() { log.foco = id; }, scrollIntoView() {}});
const document = {getElementById: el};
const location = {hash: HASH};
const alert = () => {}, getSimulatorInputs = () => ({});
const initTrilhaMunicipios = () => {}, initTrilhaPresets = () => {}, aiMicInit = () => {}, wizInit = () => {};
const toggleExpertMode = v => { log.tecnico = v; }, switchTab = n => log.abas.push(n);
const fetchJsonWithRetry = async u => { log.urls.push(u); throw new Error('fim do teste'); };
"""


def _abre_pagina(hash_="", depois=""):
    return _roda_js(
        _PAGINA.replace("HASH", json.dumps(hash_)) + _funcao("evaluateProject") + _funcao("abrirGestao")
        + f"(async () => {{ {_abertura()}\n await 0; {depois} console.log(JSON.stringify(log)); }})();")


def test_abrir_a_pagina_calcula_sem_salvar_projeto():
    assert _abre_pagina()["urls"] == ["/projects/evaluate"]


def test_calcular_por_acao_do_usuario_continua_salvando():
    urls = _abre_pagina(depois="await evaluateProject();")["urls"]
    assert urls[1:] == ["/projects/evaluate?persist=true&persist_graph=true"]
    # formulário, modelo pronto, "Ver meu resultado" e "Aplicar cenário"
    assert len(re.findall(r"evaluateProject\(\);", HTML)) == 4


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
