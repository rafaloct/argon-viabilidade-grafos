"""O que o código pede ao Obrasgov.br existe na API nova. Sem rede.

O contrato gravado em ``fixtures/obrasgov_contrato.json`` sai do openapi oficial.
Para conferir de novo na fonte: ``python scripts/conferir_obrasgov.py``.
"""

import json
from pathlib import Path

import httpx
import pytest

from src import codevasf_obras as K

RAIZ = Path(__file__).resolve().parents[1]
CONTRATO = json.loads((RAIZ / "tests/fixtures/obrasgov_contrato.json").read_text(encoding="utf-8"))["rotas"]
API_ANTIGA = "https://api.obrasgov.gestao.gov.br"   # encerrada em 31/08/2026: devolve 403


class SoDoContrato(dict):
    """Linha da fonte que recusa ler campo que a API não tem."""

    def __init__(self, campos, valores):
        super().__init__(valores)
        self.campos = campos

    def get(self, campo, padrao=None):
        assert campo in self.campos, f"campo fora do contrato: {campo}"
        return super().get(campo, padrao)

    def __getitem__(self, campo):
        assert campo in self.campos, f"campo fora do contrato: {campo}"
        return super().__getitem__(campo)


def linha(campos, valores):
    return SoDoContrato(campos, {
        k: [linha(campos[k], i) for i in v] if isinstance(campos.get(k), dict) else v for k, v in valores.items()})


def test_nenhum_codigo_usa_a_api_antiga():
    achados = [str(p.relative_to(RAIZ)) for pasta in ("src", "scripts", "apps/desenvolve_to_flutter/lib")
               for p in (RAIZ / pasta).rglob("*") if p.suffix in {".py", ".dart", ".html"}
               and API_ANTIGA in p.read_text(encoding="utf-8")]
    assert achados == []
    assert K.BASE_URL == "https://api-publica.obrasgov.gestao.gov.br/obras"


def test_coleta_so_pede_rota_e_filtro_do_contrato_e_comeca_pela_data_da_base(monkeypatch):
    pedidos = []

    def responder(req):
        rota = "/" + req.url.path.removeprefix("/obras/")
        pedidos.append(rota)
        assert rota in CONTRATO, f"rota fora do contrato: {rota}"
        fora = set(req.url.params) - set(CONTRATO[rota]["filtros"])
        assert not fora, f"{rota}: filtro fora do contrato {fora}"
        if rota == "/data-atualizacao":
            return httpx.Response(200, json={"data_ultima_atualizacao": "2026-12-26T00:00:00"})
        dados = [{"id_projeto_investimento": "1.17-00", "desc_nome": "Obra sintética", "organizacao_resp": "CODEVASF"}]
        dados = dados if rota == "/projeto-investimento" else []
        return httpx.Response(200, json={"data": dados, "total_pages": 1, "total_items": len(dados)})

    monkeypatch.setattr(K, "_transporte", httpx.MockTransport(responder))
    resultado = K.coletar()
    assert pedidos[0] == "/data-atualizacao" and resultado["data_base"] == "2026-12-26"
    assert set(pedidos) == {"/data-atualizacao", "/projeto-investimento", "/geometria", "/execucao-fisica", "/empenho"}


def test_montagem_so_le_campo_que_a_api_tem():
    projeto = linha(CONTRATO["/projeto-investimento"]["campos"], {
        "id_projeto_investimento": "1.17-00", "desc_nome": "Ponte sintética", "desc_projeto": "",
        "organizacao_resp": "CODEVASF", "executores": [{"organizacao_executor": "X"}],
        "repassadores": [{"organizacao_repassador": "Y"}], "eixos_tipos": [{"subtipo": "Pontes"}],
        "investimentos_previstos": [{"vl_investimento_previsto": 10.0}]})
    obra = K.montar_obra(
        projeto,
        [linha(CONTRATO["/geometria"]["campos"], {"cod_ibge": 1})],
        [linha(CONTRATO["/execucao-fisica"]["campos"], {"percentual_execucao_fisica": 50, "dt_atualizacao_execucao": "2026-01-01"})],
        [linha(CONTRATO["/empenho"]["campos"], {"nr_empenho": "1", "valor_empenho": 5.0, "pago": 2.0})],
        {1: "Palmas"})
    assert (obra["previsto"], obra["empenhado"], obra["pago"], obra["execucao_fisica"]) == (10.0, 5.0, 2.0, 50)


def test_o_teste_acusa_campo_inexistente():
    with pytest.raises(AssertionError, match="campo fora do contrato"):
        linha(CONTRATO["/empenho"]["campos"], {}).get("valor_pago")
