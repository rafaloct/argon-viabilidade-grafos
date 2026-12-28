"""Tela da equipe para a Embrapa: roda as funções reais da página com respostas fictícias."""

import json
import re

import pytest
from fastapi.testclient import TestClient

from src import api, auth
from test_login_equipe import HTML, _funcao, _roda_js

FUNCOES = ["escapeHtml", "rawHtml", "html", "parseJsonResponse", "_authClear", "authFetch", "loadAgro",
           *re.findall(r"^    (?:async )?function (_agro\w+|agroConsultar)\(", HTML, re.M)]

_BASE = """
const _RAW_HTML = Symbol('raw');
const log = [], els = {}, LOGADO = %(logado)s, RESP = %(respostas)s;
let token = LOGADO;
const _auth = () => token ? {access_token: 'ficticio'} : null;
const sessionStorage = {removeItem() { token = false; }}, localStorage = {removeItem() {}};
const el = id => els[id] = els[id] || {id, value: '', innerHTML: '', focus() {}};
// Só existe o que a tela já desenhou, como no navegador.
const document = {getElementById: id => id === 'agroPainel' || Object.values(els).some(e => e.innerHTML.includes(`id="${id}"`)) ? el(id) : null};
const fetch = async url => {
  if (url.startsWith('/interno')) log.push(url);
  const chave = Object.keys(RESP).filter(k => url.includes(k)).sort((a, b) => b.length - a.length)[0];
  let r = RESP[chave]; if (Array.isArray(r[0])) r = r.length > 1 ? r.shift() : r[0];
  return {ok: r[0] < 400, status: r[0], json: async () => r[1], text: async () => JSON.stringify(r[1])};
};
const tela = () => Object.values(els).map(e => e.innerHTML).join('\\n');
const gastam = () => log.filter(u => !u.includes('somente_cache=true') && !u.endsWith('/situacao'));
const botao = () => ({disabled: false, textContent: ''});
const escolher = (m, c, p) => { el('agroMunicipio').value = m; el('agroCultura').value = c; el('agroPlantio').value = p || ''; };
"""

SITUACAO = {"ativa": True, "motivo": None, "orcamento": 900, "teto_diario": 60, "usadas": 5, "restantes": 895,
            "usadas_hoje": 5, "em_pausa": [], "ultima_resposta_em": "2026-12-26T13:19:11+00:00"}
CULTURAS = {"dados": [{"id": 60, "nome": "SOJA", "safra": "NÃO INFORMADO", "cultivo": "SEQUEIRO"}]}
ZARC = {"municipio": "Palmas", "cultura": CULTURAS["dados"][0], "desatualizado": False, "fonte": "Embrapa",
        "consultado_em": "2026-12-26T13:19:11+00:00",
        "janelas": [{"ciclo": "GRUPO I", "solo": "AD1", "risco_pct": 20, "inicio": [11, 1], "fim": [1, 10],
                     "safra": [2026, 2027], "portaria": "Port. fictícia"}]}
FALTA = [409, {"detail": {"motivo": "gastaria_quota", "mensagem": "x", "custo": 2}}]


def _tela(acao, logado=True, **trocas):
    respostas = {"/situacao": [200, SITUACAO], "/culturas": [200, CULTURAS], "/zarc": [200, ZARC],
                 "/territorial/municipalities": [200, {"municipalities": [{"nome": "Palmas"}, {"nome": "Arraias"}]}]}
    respostas.update({"/" + k: v for k, v in trocas.items()})
    constantes = "\n".join(re.search(rf"^    (?:const|let) {n} = .*?;(?: +//[^\n]*)?$", HTML, re.S | re.M).group(0)
                           for n in ("_AGRO_MOTIVOS", "_agroPendente", "_agroVez", "_agroInicial", "_procAgroDe"))
    return _roda_js(_BASE % {"logado": json.dumps(logado), "respostas": json.dumps(respostas)}
                    + constantes + "\n" + "\n".join(_funcao(f) for f in FUNCOES)
                    + f"(async () => {{ await loadAgro(); {acao}\n console.log(JSON.stringify("
                      "{html: tela(), log, gastam: gastam(), extra: globalThis.extra})); })();")


def test_sem_login_nao_pede_nada():
    r = _tela("", logado=False)
    assert "só para a equipe" in r["html"] and r["log"] == []


def test_abrir_mostra_contador_e_nao_gasta():
    r = _tela("")
    assert "5 de 900" in r["html"] and "895" in r["html"] and "26/12/2026, 10:19" in r["html"]
    assert r["gastam"] == [] and len(r["log"]) == 2
    assert "SOJA · SEQUEIRO<" in r["html"]   # "NÃO INFORMADO" não polui o nome


def test_resposta_guardada_aparece_sem_aviso():
    r = _tela("escolher('Palmas', '60'); await agroConsultar();")
    assert "SOJA em Palmas" in r["html"] and "01/11 a 10/01" in r["html"] and "20%" in r["html"]
    assert r["gastam"] == [] and "deve gastar" not in r["html"]


def test_sem_resposta_guardada_avisa_e_so_gasta_no_clique():
    acao = "escolher('Palmas', '60', '2026-11-05'); await agroConsultar(); globalThis.extra = [gastam().length, tela()];"
    r = _tela(acao + "const b = botao(); await Promise.all([_agroConfirmar(b), _agroConfirmar(b)]);",
              zarc=[FALTA, [200, ZARC]])
    assert r["extra"][0] == 0 and "deve gastar 2 consultas" in r["extra"][1]
    assert r["gastam"] == ["/interno/agro/zarc?municipio=Palmas&cultura_id=60&plantio=2026-11-05"]   # clique duplo: um pedido
    assert "SOJA em Palmas" in r["html"] and r["log"][-1].endswith("/situacao")


def test_cancelar_ou_trocar_campo_desarma_a_confirmacao():
    r = _tela("escolher('Palmas', '60'); await agroConsultar(); _agroLimpar(); await _agroConfirmar(botao());", zarc=FALTA)
    assert r["gastam"] == []
    assert 'onchange="_agroLimpar()"' in r["html"]


def test_lista_de_culturas_ausente_tambem_pede_confirmacao():
    r = _tela("globalThis.extra = [gastam().length, tela()]; await _agroConfirmar(botao());",
              culturas=[FALTA, [200, CULTURAS]])
    assert r["extra"][0] == 0 and "lista de culturas" in r["extra"][1]
    assert r["gastam"] == ["/interno/agro/culturas"] and 'id="agroMunicipio"' in r["html"]


def test_resposta_antiga_so_atualiza_com_aviso():
    r = _tela("escolher('Palmas', '60'); await agroConsultar(); els.agroAtualizar.onclick();",
              zarc=[200, {**ZARC, "desatualizado": True, "custo_atualizar": 1}])
    assert "deve gastar 1 consulta<" in r["html"] and r["gastam"] == []


@pytest.mark.parametrize("motivo,texto", [("desligada", "não foi ligada"), ("sem_credenciais", "credencial"),
                                          ("outro", "incompleta")])
def test_desligada_explica_e_nao_oferece_consulta(motivo, texto):
    r = _tela("", situacao=[200, {"ativa": False, "motivo": motivo, "orcamento": 900, "teto_diario": 60}])
    assert "desligada" in r["html"] and texto in r["html"]
    assert 'id="agroMunicipio"' not in r["html"] and len(r["log"]) == 1


def test_vazio_e_data_sem_zoneamento():
    r = _tela("escolher('Palmas', '60'); await agroConsultar();", zarc=[200, {
        **ZARC, "janelas": [], "plantio": {"data": "2028-01-05", "riscos": [], "sem_dado_para_a_safra": True}}])
    assert "Sem janela publicada" in r["html"] and "05/01/2028" in r["html"]


@pytest.mark.parametrize("resposta,texto", [
    ([503, {"detail": {"motivo": "em_pausa", "mensagem": "Tente mais tarde."}}], "Tente mais tarde."),
    ([403, {"detail": "papel insuficiente"}], "operadores da equipe"),
    ([422, {"detail": [{"msg": "x"}]}], "Confira o município"),
    ([401, {"detail": "expirou"}], "Ir para o login da equipe"),
])
def test_erros_claros(resposta, texto):
    r = _tela("escolher('Palmas', '60'); await agroConsultar();", zarc=resposta)
    assert texto in r["html"] and r["gastam"] == []


def test_solos_com_o_mesmo_resultado_viram_uma_linha():
    j = ZARC["janelas"][0]
    riscos = [{"ciclo": "GRUPO I", "solo": s, "menor_risco_pct": p} for s, p in (("AD1", 20), ("AD2", 20), ("AD3", None))]
    r = _tela("escolher('Palmas', '60'); await agroConsultar();", zarc=[200, {
        **ZARC, "janelas": [j, {**j, "solo": "AD2"}, {**j, "solo": "AD3", "risco_pct": 40}],
        "plantio": {"data": "2026-11-05", "riscos": riscos, "sem_dado_para_a_safra": False}}])
    for linha in ("<td>GRUPO I</td><td>AD1, AD2</td><td>20%</td>", "<td>AD3</td><td>fora da janela</td>",
                  "<td>01/11 a 10/01</td><td>AD1, AD2</td><td>20%</td>", "<td>AD3</td><td>40%</td>"):
        assert linha in r["html"]


def test_texto_da_embrapa_nao_vira_codigo():
    r = _tela("escolher('Palmas', '60'); await agroConsultar();",
              zarc=[200, {**ZARC, "cultura": {"id": 60, "nome": "<img src=x onerror=1>"}}])
    assert "<img" not in r["html"] and "&lt;img" in r["html"]


def test_porta_de_entrada_so_depois_do_login_e_clima_fora():
    nav = HTML.split('class="tab-btn active"')[1].split('id="tab-simulador"')[0]
    assert "agro" not in nav
    assert "switchTab('agro')" in _funcao("loadFilaProcessos").split("doLogout()")[1]
    assert "/interno/agro/clima" not in HTML and "'clima" not in HTML


def test_leitor_nao_acessa(monkeypatch):
    class Banco:
        with_token = lambda self, _t: self
        select = lambda self, *_a: [{"papel": "leitor", "nome": "Teste"}]

    monkeypatch.setattr("src.db.get_client", Banco)
    monkeypatch.setattr("src.db.get_service_role_client", lambda: None)
    monkeypatch.setattr(auth, "verify_jwt", lambda _t: {"id": "u1", "email": "a@b"})
    cliente = TestClient(api.app)
    for rota in ("situacao", "culturas?somente_cache=true", "zarc?municipio=Palmas&cultura_id=60&somente_cache=true"):
        assert cliente.get("/interno/agro/" + rota, headers={"Authorization": "Bearer x"}).status_code == 403


# --- Época de plantio dentro do processo -------------------------------------
LISTA = {"dados": [{"id": 5757, "nome": "MILHO 2ª SAFRA (NÍVEL MANEJO)"}, {"id": 57, "nome": "MILHO 2ª SAFRA"},
                   {"id": 56, "nome": "MILHO"}, {"id": 60, "nome": "SOJA"}, {"id": 62, "nome": "FEIJÃO"},
                   {"id": 139, "nome": "MANDIOCA (AIPIM, MACAXEIRA)"}]}


def _processo(produto="Soja em grão (kg)", municipio="Palmas", depois="", **trocas):
    p = json.dumps({"id": "p1", "projeto": {"mvps_inputs": {"produto_principal": produto, "municipio": municipio}}})
    hoje = {**ZARC, "plantio": {"data": "2026-12-28", "sem_dado_para_a_safra": False, "riscos": [
        {"ciclo": "GRUPO I", "solo": "AD1", "menor_risco_pct": 30}, {"ciclo": "GRUPO I", "solo": "AD2", "menor_risco_pct": 20},
        {"ciclo": "GRUPO II", "solo": "AD1", "menor_risco_pct": None}]}}
    respostas = {"culturas": [200, LISTA], "zarc": [200, hoje], **trocas}
    return _tela("log.length = 0; el('casca').innerHTML = '<div id=\"procAgro\"></div>';"
                 f"await _agroNoProcesso({p}); globalThis.extra = el('procAgro').innerHTML; {depois}", **respostas)


def test_processo_mostra_o_risco_de_hoje_sem_gastar():
    r = _processo()
    assert "SOJA em Palmas" in r["extra"] and "menor risco publicado é 20%" in r["extra"]
    assert "26/12/2026, 10:19" in r["extra"] and "Embrapa" in r["extra"]
    assert r["gastam"] == [] and all("somente_cache=true" in u for u in r["log"]) and len(r["log"]) == 2


@pytest.mark.parametrize("produto,cultura", [("Milho verde", "56"), ("Farinha de mandioca", "139"), ("FEIJAO carioca", "62")])
def test_produto_casa_com_a_lavoura(produto, cultura):
    assert any(f"cultura_id={cultura}&" in u for u in _processo(produto)["log"])


@pytest.mark.parametrize("produto", ["Charque (kg)", "Queijo coalho", "Sojado", ""])
def test_produto_sem_lavoura_nao_mostra_nada(produto):
    r = _processo(produto)
    assert r["extra"] == "" and not any("zarc" in u for u in r["log"])


def test_sem_resposta_guardada_so_oferece_o_botao():
    r = _processo(zarc=FALTA)
    assert "Ainda não consultada" in r["extra"] and "Ver época de plantio" in r["extra"] and r["gastam"] == []


@pytest.mark.parametrize("plantio,texto", [
    ({"sem_dado_para_a_safra": True, "riscos": []}, "safra de hoje"),
    ({"sem_dado_para_a_safra": False, "riscos": [{"ciclo": "I", "solo": "AD1", "menor_risco_pct": None}]}, "fora da época")])
def test_processo_diz_quando_nao_ha_risco(plantio, texto):
    assert texto in _processo(zarc=[200, {**ZARC, "plantio": plantio}])["extra"]


@pytest.mark.parametrize("resposta", [[503, {"detail": {"motivo": "desligada", "mensagem": "x"}}], [403, {"detail": "x"}]])
def test_desligada_ou_sem_acesso_o_processo_segue_sem_o_bloco(resposta):
    assert _processo(culturas=[[200, LISTA], resposta])["extra"] == ""


def test_vindo_do_processo_a_tela_abre_preenchida_e_nao_gasta():
    r = _processo(zarc=FALTA, depois="globalThis.switchTab = () => {}; _agroAbrir('Palmas', 60); await loadAgro();"
                                     "await new Promise(ok => setTimeout(ok, 20)); globalThis.extra = [el('agroMunicipio').value, el('agroCultura').value];")
    assert r["extra"] == ["Palmas", "60"] and "deve gastar 2 consultas" in r["html"] and r["gastam"] == []


def test_o_processo_chama_o_bloco():
    f = _funcao("renderProcesso")
    assert 'id="procAgro"' in f and "_agroNoProcesso(p)" in f
