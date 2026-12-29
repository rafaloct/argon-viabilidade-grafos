"""Uma volta da captação, com banco e bucket de mentira; e a leitura que não toca no projeto."""

import gzip
import json

import httpx
import pytest

from src import captacao, fontes_oficiais, r2


class _Banco:
    def __init__(self, sha=None, fila=("ibama",)):
        self.fila, self.sha, self.chamadas = [{"mensagem": 7, "fonte": f, "tentativa": 1} for f in fila], sha, []

    def rpc(self, nome, dados=None):
        self.chamadas.append((nome, dados))
        if nome == "captacao_pegar":
            return [self.fila.pop(0)] if self.fila else []
        return self.sha if nome == "captacao_ultimo_sha" else None

    def feito(self, nome):
        return [d for n, d in self.chamadas if n == nome]


class _Balde:
    def __init__(self, recusa=False):
        self.objetos, self.recusa = {}, recusa

    def grava(self, chave, corpo, tipo, metadados=None, se_etag=None):
        if self.recusa:
            raise r2.FalhaR2(500, chave)
        self.objetos[chave] = corpo


BRUTO = json.dumps({"x": 1}).encode()
DADOS = {"base": "Base sintética", "situacao": "lida", "municipios": {"1721000": [{"rotulo": "R", "valor": 1, "unidade": "n"}]}}


def test_guarda_o_bruto_no_endereco_do_proprio_conteudo():
    banco, balde = _Banco(), _Balde()
    assert captacao.uma_volta(banco, balde, lambda f: ([BRUTO], DADOS)) == "completa"
    (chave, corpo), = balde.objetos.items()
    d, = banco.feito("captacao_concluir")
    assert chave == f"captacao/ibama/{d['p_sha256']}.json.gz" and gzip.decompress(corpo) == BRUTO
    assert (d["p_registros"], d["p_bytes"], d["p_chaves"]) == (1, len(BRUTO), [chave])


def test_conteudo_igual_nao_e_guardado_de_novo():
    banco, balde = _Banco(sha=captacao._soma([BRUTO])), _Balde()
    assert captacao.uma_volta(banco, balde, lambda f: ([BRUTO], DADOS)) == "igual"
    assert balde.objetos == {} and banco.feito("captacao_concluir")[0]["p_municipios"] == {}


@pytest.mark.parametrize("erro,diz", [
    (httpx.HTTPStatusError("", request=None, response=httpx.Response(403)), "a fonte recusou a leitura (403)"),
    (httpx.HTTPStatusError("", request=None, response=httpx.Response(503)), "a fonte está com erro (503)"),
    (httpx.ReadTimeout("https://x/?token=SEGREDO"), "a fonte demorou demais"),
    (httpx.ConnectError("https://x/?token=SEGREDO"), "a fonte não respondeu"),
    (ValueError("https://x/?token=SEGREDO"), "a resposta da fonte mudou de formato"),
])
def test_falha_vira_registro_em_portugues_e_sem_endereco(erro, diz):
    def cai(_):
        raise erro
    banco = _Banco()
    assert captacao.uma_volta(banco, _Balde(), cai) == "falhou"
    d, = banco.feito("captacao_falhar")
    assert d["p_motivo"] == diz and not banco.feito("captacao_concluir")


def test_bucket_fora_do_ar_nao_marca_como_lida():
    banco = _Banco()
    assert captacao.uma_volta(banco, _Balde(recusa=True), lambda f: ([BRUTO], DADOS)) == "falhou"
    assert banco.feito("captacao_falhar")[0]["p_motivo"] == "o bucket não aceitou o arquivo"


def test_fila_vazia_e_chave_desligada(monkeypatch):
    assert captacao.uma_volta(_Banco(fila=()), _Balde()) is None
    monkeypatch.delenv("CAPTACAO_ATIVA", raising=False)
    assert captacao.iniciar() is False


def test_ler_usa_o_leitor_do_projeto_sem_gravar_nele(monkeypatch):
    from scripts.fontes import comum
    antes = (fontes_oficiais.PASTA / "ana.json").read_bytes()
    corpo = {"features": [{"attributes": {"muncd": 1721000, "nmmun": "Palmas", "totirrha": 10, "pivoha": 1}}]}
    monkeypatch.setattr(comum.httpx, "get", lambda *a, **k: httpx.Response(200, json=corpo, request=httpx.Request("GET", "https://x")))
    brutos, dados = captacao.ler("ana")
    assert json.loads(brutos[0]) == corpo and dados["municipios"]["1721000"][0]["valor"] == 10
    assert (fontes_oficiais.PASTA / "ana.json").read_bytes() == antes and comum.captura.get() is None
    with pytest.raises(ValueError):
        captacao.ler("os")
