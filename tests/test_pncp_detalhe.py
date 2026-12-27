"""Detalhe de compra do PNCP. Dados sintéticos; nenhuma ida à rede."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, pncp_compras, pncp_detalhe as D

ID = "00000000000000-1-000007/2026"
BASE = "/api/pncp/v1/orgaos/00000000000000"
ROTA = "/territorial/compras-abertas/detalhe"


def item(n=1, **m):
    return {"numeroItem": n, "descricao": "Item  sintético 000.000.000-00", "quantidade": 2.0, "unidadeMedida": "Unidade",
            "valorUnitarioEstimado": 10.5, "situacaoCompraItemNome": "Em andamento", "temResultado": False, **m}


def contrato(n=3, **m):
    return {"orgaoEntidade": {"cnpj": "00000000000000"}, "anoContrato": 2026, "sequencialContrato": n,
            "numeroContratoEmpenho": "9", "tipoPessoa": "PJ", "nomeRazaoSocialFornecedor": "EMPRESA SINTETICA LTDA",
            "valorGlobal": 100.0, "dataVigenciaInicio": "2026-01-01", "dataVigenciaFim": "2027-01-01", **m}


class Fonte:
    def __init__(self, **rotas):
        self.rotas = {"itens/quantidade": 1, "itens": [item()], "arquivos": 204, "contratos": 404, **rotas}
        self.pedidos = []

    def __call__(self, req):
        c = req.url.path.removeprefix(BASE)
        self.pedidos.append(c)
        chave = ("contratos" if c == "/contratos/contratacao/2026/7" else c.removeprefix("/compras/2026/7/").lstrip("/"))
        r = self.rotas.get(chave, 204)
        return httpx.Response(r) if type(r) is int and chave != "itens/quantidade" else httpx.Response(200, json=r)


@pytest.fixture(autouse=True)
def isolado(monkeypatch, tmp_path):
    copia = tmp_path / "compras.json"
    copia.write_text(json.dumps({"versao": 1, "compras": [{"id": ID, "url": "https://pncp.gov.br/app/editais/x"}]}))
    monkeypatch.setenv("PNCP_COMPRAS_CACHE_PATH", str(copia))
    monkeypatch.setenv("PNCP_COMPRAS_ATIVA", "true")
    monkeypatch.setattr(D, "_guardadas", type(D._guardadas)())
    monkeypatch.setattr(D, "_travas", {})


def pedir(monkeypatch, **rotas):
    f = Fonte(**rotas)
    monkeypatch.setattr(D, "_transporte", httpx.MockTransport(f))
    return TestClient(api.app).get(ROTA, params={"id": ID}), f


def test_desligada_por_padrao_e_sem_rede(monkeypatch):
    monkeypatch.delenv("PNCP_COMPRAS_ATIVA")
    r, f = pedir(monkeypatch)
    assert r.json() == {"ativa": False} and f.pedidos == []


def test_so_atende_compra_da_lista(monkeypatch):
    _, f = pedir(monkeypatch)
    f.pedidos.clear()
    for ruim in ("00000000000000-1-000008/2026", "../../x", ""):
        assert TestClient(api.app).get(ROTA, params={"id": ruim}).status_code == 404
    assert f.pedidos == [] and pncp_compras.copia.ler()["compras"][0]["id"] == ID


def test_204_e_404_de_contratos_sao_vazio_e_nao_falha(monkeypatch):
    r, _ = pedir(monkeypatch)
    d = r.json()
    assert (d["arquivos"], d["contratos"], d["falhas"]) == ([], {"total": 0, "lista": []}, [])
    i = d["itens"]["lista"][0]
    assert i["descricao"] == "Item sintético [documento omitido]" and i["valor_unitario"] == 10.5
    assert d["url"].startswith("https://pncp.gov.br/app/editais/")


def test_valor_simbolico_e_sigiloso_nao_viram_preco(monkeypatch):
    r, _ = pedir(monkeypatch, itens=[item(1, valorUnitarioEstimado=0.0001), item(2, valorUnitarioEstimado=0),
                                     item(3, orcamentoSigiloso=True)])
    lista = r.json()["itens"]["lista"]
    assert [i["valor_unitario"] for i in lista] == [None] * 3 and lista[2]["sigiloso"]


def test_nome_de_pessoa_fisica_nunca_sai(monkeypatch):
    def res(**m):
        return {"tipoPessoa": "PJ", "nomeRazaoSocialFornecedor": "FULANO SINTETICO", "valorUnitarioHomologado": 1.0, **m}
    r, _ = pedir(monkeypatch, itens=[item(temResultado=True)], **{"itens/1/resultados": [
        res(tipoPessoa="PF"), res(naturezaJuridicaId="2135"), res(nomeRazaoSocialFornecedor="FULANO SINTETICO 00000000000"),
        res(nomeRazaoSocialFornecedor="00.000.000 FULANO SINTETICO"), res(nomeRazaoSocialFornecedor="CLINICA SINTETICA LTDA"),
        res(nomeRazaoSocialFornecedor="CANCELADA LTDA", dataCancelamento="2026-01-01")]},
        contratos={"data": [contrato(tipoPessoa="PF", nomeRazaoSocialFornecedor="FULANO SINTETICO")], "totalRegistros": 1})
    assert "FULANO" not in r.text
    nomes = [x["fornecedor"] for x in r.json()["itens"]["lista"][0]["resultados"]]
    assert nomes == ["Pessoa física, nome omitido"] + ["Empresário individual, nome omitido"] * 3 + ["CLINICA SINTETICA LTDA"]


def test_contrato_traz_termos(monkeypatch):
    r, _ = pedir(monkeypatch, contratos={"data": [contrato()], "totalRegistros": 12}, **{
        "contratos/2026/3/termos": [{"tipoTermoContratoNome": "Termo Aditivo", "objetoTermoContrato": "Prazo",
                                     "dataAssinatura": "2026-05-08", "valorAcrescido": None}]})
    c = r.json()["contratos"]
    assert c["total"] == 12 and c["lista"][0]["termos"][0]["tipo"] == "Termo Aditivo" and "_termos" not in c["lista"][0]


def test_link_de_arquivo_so_do_pncp(monkeypatch):
    def a(url, **m):
        return {"titulo": "Edital", "tipoDocumentoNome": "Edital", "url": url, "statusAtivo": True, **m}
    bom = "https://pncp.gov.br/pncp-api/v1/orgaos/x/arquivos/1"
    r, _ = pedir(monkeypatch, arquivos=[a(bom), a("https://exemplo.invalid/x"), a(bom, statusAtivo=False)])
    assert [x["url"] for x in r.json()["arquivos"]] == [bom]


def test_uma_parte_fora_nao_derruba_as_outras(monkeypatch):
    r, _ = pedir(monkeypatch, arquivos=500)
    d = r.json()
    assert (d["arquivos"], d["falhas"], d["itens"]["total"]) == (None, ["arquivos"], 1)


def test_segunda_abertura_nao_volta_a_fonte_e_fonte_fora_usa_a_copia(monkeypatch):
    _, f = pedir(monkeypatch)
    n = len(f.pedidos)
    assert TestClient(api.app).get(ROTA, params={"id": ID}).json()["copia_antiga"] is False and len(f.pedidos) == n
    D._guardadas[ID]["em"] -= D.VALIDADE_S + 1
    r, _ = pedir(monkeypatch, itens=500, arquivos=500, contratos=500)
    d = r.json()
    assert d["copia_antiga"] is True and d["itens"]["total"] == 1


def test_fonte_fora_sem_copia_diz_que_falhou(monkeypatch):
    r, _ = pedir(monkeypatch, itens=500, arquivos=500, contratos=500)
    d = r.json()
    assert d["falhas"] == ["arquivos", "contratos", "itens"] and d["copia_antiga"] is False
