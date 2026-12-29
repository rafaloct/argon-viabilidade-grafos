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
let SO_NO_PUT = false, LIGADO = false, responde = true;
const confirm = m => { log.perguntas.push(m); return responde; }, fmtBRL = v => String(v);
const log = {puts: [], perguntas: [], urls: [], tokens: [], abas: [], tecnico: false, foco: null, saiu: false, alertas: []};
let graphDataCache, lastEvaluatedResult, activeProjectId = null, sessao = SESSAO;
const els = {}, el = id => els[id] = els[id] || {id, style: {}, focus() { log.foco = id; }, scrollIntoView() {}};
const document = {getElementById: el, querySelectorAll: () => []};
const location = {hash: HASH};
const alert = m => log.alertas.push(m), getSimulatorInputs = () => ({...campos});
const _auth = () => sessao, _authClear = () => { sessao = null; log.saiu = true; };
const initTrilhaMunicipios = () => {}, initTrilhaPresets = () => {}, aiMicInit = () => {}, wizInit = () => {};
const toggleExpertMode = v => { log.tecnico = v; }, switchTab = n => log.abas.push(n);
const requestCredReview = () => { throw new Error('fim do teste'); };
const fetchJsonWithRetry = async (u, o) => {
  log.urls.push(u); log.tokens.push((o.headers || {}).Authorization || null);
  const salva = u.includes('persist=true') || o.method === 'PUT';
  if (o.method === 'PUT') log.puts.push(JSON.parse(o.body));
  if (salva && RECUSA && (!SO_NO_PUT || o.method === 'PUT')) throw Object.assign(new Error('recusado'), {status: RECUSA});
  return salva ? {project_id: 'novo', ...(LIGADO ? {atualizacao: {base: 'b' + log.urls.length}} : {})} : {};
};
"""

_AVISO = "let _vezCalculo = 0, _inputsSalvos = null, _inputsCalculados = null, _projetoSalvo = null, campos = {preco: 1};\n"


# A trava é a real; o regime já escolhido, para testar o que vem depois dela.
_REGIME = "let regime = 'lucro_real'; const PEDE_REGIME = 'pede', _regime = () => regime;\n" + _funcao("_recusaSemRegime") + (
    "const _escolheRegime = v => { log.regime = v; };\n")


def _abre_pagina(hash_="", depois="", sessao=None, recusa=None):
    pagina = _PAGINA.replace("HASH", json.dumps(hash_)).replace(
        "SESSAO", json.dumps(sessao)).replace("RECUSA", json.dumps(recusa))
    return _roda_js(
        pagina + _AVISO + _funcao("_estadoSalvar") + _funcao("salvarProjeto") + _funcao("atualizarProjeto") + _funcao("_recusaNumeroIlegivel") + _REGIME + _funcao("evaluateProject") + _funcao("abrirGestao")
        + f"(async () => {{ {_abertura()}\n await new Promise(r => setTimeout(r, 0)); {depois} "
        "console.log(JSON.stringify({...log, projeto: activeProjectId, "
        "estado: el('salvarEstado').textContent, mostra: el('salvarBtn').style.display, botao: el('salvarBtn').textContent, travado: el('salvarBtn').disabled, "
        "atualiza: el('salvarAtualiza').style.display, trilha: el('salvarProjetoTrilha').style.display})); })();")


SALVA = "/projects/evaluate?persist=true&persist_graph=true"
CALCULA = "/projects/evaluate"
CLIQUE = "await evaluateProject();"
SALVAR = "await salvarProjeto();"
EQUIPE = {"access_token": "t"}


def test_calcular_nunca_salva():
    for sessao in (None, EQUIPE):
        r = _abre_pagina(depois=CLIQUE + CLIQUE, sessao=sessao)
        assert r["urls"] == [CALCULA] * 2 and r["tokens"] == [None] * 2  # abrir a página não calcula
        assert r["projeto"] is None and r["travado"] is False
    # formulário, "Ver meu resultado", "Aplicar cenário" e a conta antes de
    # atualizar só calculam; quem salva é o botão.
    assert len(re.findall(r"evaluateProject\(\);", HTML)) == 4
    assert HTML.count("evaluateProject({ persist: true })") == 1
    assert HTML.count('onclick="salvarProjeto()"') == 2


def test_salvar_com_login_guarda_uma_vez():
    r = _abre_pagina(depois=CLIQUE + SALVAR, sessao=EQUIPE)
    assert r["urls"] == [CALCULA, SALVA] and r["tokens"][-1] == "Bearer t"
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
    assert r["urls"] == [CALCULA]
    assert r["abas"] == ["processos"] and r["foco"] == "loginEmail"
    assert r["botao"] == "Entrar para salvar" and "Só a equipe salva" in r["estado"]
    assert r["trilha"] == "none"  # o produtor não vê a caixa


@pytest.mark.parametrize("recusa, saiu, trecho, botao", [
    (401, True, "sessão venceu", "Entrar para salvar"), (403, False, "não permite salvar", "Salvar projeto")])
def test_recusa_ao_salvar_nao_perde_o_calculo(recusa, saiu, trecho, botao):
    r = _abre_pagina(depois=SALVAR, sessao=EQUIPE, recusa=recusa)
    assert r["urls"] == [SALVA, CALCULA]
    assert r["saiu"] is saiu and r["projeto"] is None
    assert trecho in r["estado"] and r["botao"] == botao and r["travado"] is False
    assert r["trilha"] == "flex"  # quem tinha entrado vê o aviso também na Trilha


def test_outro_erro_ao_salvar_aparece_e_libera_o_botao():
    r = _abre_pagina(depois=SALVAR, sessao=EQUIPE, recusa=502)
    assert r["urls"] == [SALVA] and "Erro ao salvar projeto: recusado" in r["alertas"]
    assert r["projeto"] is None and r["travado"] is False


LIGA = "LIGADO = true; "
MUDA = "campos.preco = 2;" + CLIQUE
ATUALIZAR = "await atualizarProjeto();"


def test_desligado_nao_oferece_atualizar():
    r = _abre_pagina(depois=SALVAR + MUDA + ATUALIZAR, sessao=EQUIPE)
    assert r["atualiza"] == "none" and r["puts"] == [] and r["botao"] == "Salvar projeto"


def test_mudou_numero_oferece_atualizar_ou_salvar_como_novo():
    salvo = _abre_pagina(depois=LIGA + SALVAR, sessao=EQUIPE)
    assert salvo["atualiza"] == "none"  # nada mudou, nada a atualizar
    r = _abre_pagina(depois=LIGA + SALVAR + MUDA, sessao=EQUIPE)
    assert (r["atualiza"], r["botao"]) == ("", "Salvar como novo")
    assert r["puts"] == [] and "continua com os anteriores" in r["estado"]


def test_atualizar_pergunta_antes_e_nao_grava_sem_confirmacao():
    r = _abre_pagina(depois=LIGA + SALVAR + MUDA + "responde = false;" + ATUALIZAR, sessao=EQUIPE)
    assert len(r["perguntas"]) == 1 and "versão anterior fica guardada" in r["perguntas"][0]
    assert r["puts"] == [] and r["projeto"] is None and r["atualiza"] == ""


def test_atualizar_confirmado_usa_o_mesmo_projeto_e_a_base_do_salvamento():
    r = _abre_pagina(depois=LIGA + SALVAR + MUDA + ATUALIZAR, sessao=EQUIPE)
    assert r["urls"][-1] == "/projects/novo" and r["tokens"][-1] == "Bearer t"
    assert r["puts"] == [{"base": "b1", "confirmar": True, "inputs": {"preco": 2}}]
    assert r["projeto"] == "novo" and r["mostra"] == "none" and r["atualiza"] == "none"
    # A segunda atualização usa a base nova.
    outra = _abre_pagina(depois=LIGA + SALVAR + MUDA + ATUALIZAR + "campos.preco = 3;" + CLIQUE + ATUALIZAR, sessao=EQUIPE)
    assert [p["base"] for p in outra["puts"]] == ["b1", "b3"]


def test_formulario_mexido_sem_calcular_recalcula_antes_de_perguntar():
    r = _abre_pagina(depois=LIGA + SALVAR + MUDA + "campos.preco = 7;" + ATUALIZAR, sessao=EQUIPE)
    assert r["urls"][-2:] == [CALCULA, "/projects/novo"] and r["puts"][0]["inputs"] == {"preco": 7}


def test_banco_recusou_atualizar_so_resta_salvar_como_novo():
    r = _abre_pagina(depois=LIGA + "SO_NO_PUT = true;" + SALVAR + MUDA + ATUALIZAR, sessao=EQUIPE, recusa=409)
    assert r["estado"] == "recusado" and r["projeto"] is None
    assert (r["atualiza"], r["botao"], r["travado"]) == ("none", "Salvar projeto", False)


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


def _restaura_js(responde, falha="null"):
    return _roda_js("""
const log = {posts: [], perguntas: [], alertas: [], recarregou: 0}; let activeProjectId = 'p1', _inputsSalvos = 'x', _projetoSalvo = null;
const confirm = m => { log.perguntas.push(m); return RESPONDE; }, alert = m => log.alertas.push(m), fmtBRL = v => 'R$' + v;
const _estadoSalvar = m => { log.estado = m; }, html = (s, ...v) => String.raw({raw: s}, ...v);
const authFetch = async (u, o) => { log.posts.push([u, JSON.parse(o.body)]); return u; };
const parseJsonResponse = async r => { const e = FALHA; if (e) throw new Error(e); return {project_id: r.split('/')[2], base: 'nova', razao_social: 'A', vpl_rs: 1}; };
const carregarVersoes = async () => { log.recarregou++; };
const caixa = id => ({_versoes: {project_id: id, base: 'b-' + id, vpl_atual_rs: 9, versoes: [{versao: 1, vpl_rs: 1}]},
  querySelector: () => ({insertAdjacentHTML() {}})});
const botao = c => ({disabled: false, closest: () => c});
""".replace("RESPONDE", responde).replace("FALHA", falha) + _funcao("restaurarVersao") + """
(async () => { const um = caixa('p1'), dois = caixa('p2'), b1 = botao(um);
  await restaurarVersao(botao(dois), 1); log.depoisDoOutro = activeProjectId; await restaurarVersao(b1, 1);
  console.log(JSON.stringify({...log, ativo: activeProjectId, salvo: _projetoSalvo, travado: b1.disabled})); })();""")


def test_restaurar_pergunta_antes_e_nao_faz_nada_sem_confirmacao():
    r = _restaura_js("false")
    assert len(r["perguntas"]) == 2 and "ficam guardados" in r["perguntas"][0]
    assert "VPL atual: R$9" in r["perguntas"][0] and "VPL da versão 1: R$1" in r["perguntas"][0]
    assert r["posts"] == [] and r["ativo"] == "p1"


def test_restaurar_usa_o_projeto_da_propria_lista():
    r = _restaura_js("true")
    assert r["posts"] == [[f"/projects/{p}/versoes/1/restaurar", {"base": f"b-{p}", "confirmar": True}] for p in ("p2", "p1")]
    assert r["depoisDoOutro"] == "p1"  # restaurar outro projeto não mexe no que está na tela
    # Documentos do projeto não valem para os números que continuam na tela.
    assert r["ativo"] is None and r["salvo"]["base"] == "nova" and "voltou à versão 1" in r["estado"]


def test_restaurar_recusado_avisa_e_libera_o_botao():
    r = _restaura_js("true", "'já foi despachado'")
    assert r["ativo"] == "p1" and r["travado"] is False and "já foi despachado" in r["alertas"][0]


def test_resposta_atrasada_nao_cobre_a_do_calculo_novo():
    """O cálculo da abertura pode responder depois do que a pessoa pediu."""
    r = _roda_js(
        _PAGINA.replace("HASH", '""').replace("SESSAO", "null").replace("RECUSA", "null").replace(
            "const fetchJsonWithRetry = async", "const naoUsado = async")
        + _AVISO + _funcao("_estadoSalvar") + _funcao("_recusaNumeroIlegivel") + _REGIME + """
        const solta = [];
        const fetchJsonWithRetry = (u, o) => new Promise(r => solta.push(() => r({pedido: JSON.parse(o.body).inputs.preco})));
        """ + _funcao("evaluateProject") + """
        (async () => {
          const velho = evaluateProject(); campos.preco = 2; const novo = evaluateProject();
          solta[1](); await novo; solta[0](); await velho;
          console.log(JSON.stringify(lastEvaluatedResult));
        })();""")
    assert r == {"pedido": 2}


def test_abertura_nao_troca_o_percentual_ja_digitado():
    def pct(valor, abertura):
        return _roda_js("""
        const caixa = {classList: {add() {}, remove() {}}}, campo = {value: VALOR, defaultValue: '80'};
        const document = {getElementById: id => id === 'pctFinanciamento' ? campo : id === 'trilhaMunicipio' ? {value: 'Palmas'} : caixa};
        const html = () => '', rawHtml = x => x; let trilhaMunProfile, _doModelo = {};
        const fetch = async () => ({ok: true}), parseJsonResponse = async () => ({municipio: {prioritario_fno: false}, oportunidades: []});
        """.replace("VALOR", json.dumps(valor)) + _funcao("_tetoFno") + _funcao("onTrilhaMunicipioChange")
                        + f"onTrilhaMunicipioChange({json.dumps(abertura)}).then(() => console.log(JSON.stringify(campo.value)));")
    assert pct("100", True) == "100"
    # Trocar o município depois continua aplicando o teto dele.
    assert pct("100", False) == 80 and pct("80", True) == 80


def test_dia_do_projeto_salvo_e_o_do_tocantins():
    r = _roda_js(_funcao("_diaLocal") + "console.log(JSON.stringify([_diaLocal('2026-12-29T02:10:00+00:00'), _diaLocal('2026-12-29T03:10:00+00:00'), _diaLocal(null)]));")
    assert r == ["28/12/2026", "29/12/2026", "data não registrada"]
