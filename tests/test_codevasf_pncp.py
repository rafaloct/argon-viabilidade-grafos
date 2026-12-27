"""Contrato da API do PNCP para a CODEVASF, com respostas inventadas. Sem rede."""

import importlib.util
from pathlib import Path

import httpx
import pytest

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("conferir_codevasf_pncp", RAIZ / "scripts/conferir_codevasf_pncp.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


@pytest.fixture(autouse=True)
def sem_pausa(monkeypatch):
    monkeypatch.setattr(C, "PAUSA_S", 0)


def cliente(responde):
    return httpx.Client(transport=httpx.MockTransport(responde))


def contrato(i):
    return {"numeroControlePNCP": f"x-{i}", "objetoContrato": "Pavimentação", "dataAssinatura": "2026-08-01",
            "valorGlobal": None, "niFornecedor": "00000000000", "nomeRazaoSocialFornecedor": "Fornecedor Inventado",
            "unidadeOrgao": {"ufSigla": "DF", "municipioNome": "Brasília"}}


def paginas(total, declarado=None):
    pedidos = []

    def responde(req):
        p = dict(req.url.params)
        pedidos.append(p)
        n, tam = int(p["pagina"]), int(p["tamanhoPagina"])
        return httpx.Response(200, json={"data": [contrato(i) for i in range(total)][(n - 1) * tam:n * tam],
                                         "totalPaginas": -(-total // tam), "totalRegistros": declarado or total})
    return responde, pedidos


def test_le_todas_as_paginas_e_nao_leva_fornecedor():
    responde, pedidos = paginas(120)
    lidos = list(C.contratos(cliente(responde), "20260701", "20260930"))
    assert len(lidos) == 120 and [p["pagina"] for p in pedidos] == ["1", "2", "3"]
    assert all(p["cnpjOrgao"] == C.CNPJ and p["tamanhoPagina"] == "50" for p in pedidos)
    assert set(lidos[0]) == {*C.CAMPOS, "uf_da_unidade"} and "Inventado" not in str(lidos)
    assert lidos[0]["valorGlobal"] is None  # sem valor não vira zero


def test_total_que_nao_fecha_e_periodo_grande_param_com_erro(monkeypatch):
    with pytest.raises(C.RespostaInesperada, match="lidos 60, declarados 99"):
        list(C.contratos(cliente(paginas(60, 99)[0]), "20260701", "20260930"))
    monkeypatch.setattr(C, "MAX_PAGINAS", 1)
    with pytest.raises(C.RespostaInesperada, match="período menor"):
        list(C.contratos(cliente(paginas(60)[0]), "20260701", "20260930"))


def test_sem_resultado_e_204_e_erro_nao_vira_vazio():
    assert list(C.contratos(cliente(lambda r: httpx.Response(204)), "20261001", "20261231")) == []
    with pytest.raises(httpx.HTTPStatusError):
        list(C.contratos(cliente(lambda r: httpx.Response(403, text="Just a moment...")), "20261001", "20261231"))


def test_unidade_do_estado_e_cnpj_conferido():
    u = [{"codigoUnidade": "1", "nomeUnidade": "Sede", "municipio": {"nome": "Brasília", "uf": {"siglaUF": "DF"}}},
         {"codigoUnidade": "2", "nomeUnidade": "Regional", "municipio": {"nome": "Palmas", "uf": {"siglaUF": "TO"}}}]
    assert C.unidades(cliente(lambda r: httpx.Response(200, json=u))) == [
        {"codigo": "2", "nome": "Regional", "municipio": "Palmas"}]
    outro = {"cnpj": "0", "razaoSocial": "Outro", "esferaId": "F"}
    with pytest.raises(C.RespostaInesperada):
        C.orgao(cliente(lambda r: httpx.Response(200, json=outro)))


def test_sistema_nao_chama_o_geoportal_bloqueado():
    fontes = [*(RAIZ / "src").rglob("*.py"), *(RAIZ / "scripts").glob("*.py"),
              *(RAIZ / "apps/desenvolve_to_flutter/lib").rglob("*.dart"), RAIZ / "src/static_index.html"]
    assert [p.name for p in fontes if "geoportal.codevasf" in p.read_text("utf-8")] == []
