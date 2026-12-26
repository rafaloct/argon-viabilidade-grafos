"""Testes do enriquecimento por CNPJ (BrasilAPI) — sem rede real."""

import httpx
import pytest
from fastapi import Request
from fastapi.testclient import TestClient

from src import api, documento_fiscal, documents, efno_campos, enrich
from src.api import app

FAKE_CNPJ_PAYLOAD = {
    "cnpj": "11222333000181",
    "razao_social": "Fazenda Boa Vista LTDA",
    "municipio": "Araguaína",
    "uf": "to",
    "cnae_fiscal": 4711302,
    "cnae_fiscal_descricao": "Comércio varejista de mercadorias em geral",
}

CNPJ = "11.222.333/0001-81"
CNPJ_DIGITS = "11222333000181"


def _mock_client(payload=None, status=200):
    def handler(request):
        return httpx.Response(status, json=payload if payload is not None else FAKE_CNPJ_PAYLOAD)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture()
def client():
    return TestClient(app)


def test_cnae_to_setor_ranges():
    assert enrich.cnae_to_setor("0101301") == "AGROPECUARIA"
    assert enrich.cnae_to_setor(1091101) == "INDUSTRIA"
    assert enrich.cnae_to_setor(3101200) == "INDUSTRIA"
    assert enrich.cnae_to_setor(4711302) == "COMERCIO"
    assert enrich.cnae_to_setor(6201501) == "SERVICOS"
    assert enrich.cnae_to_setor(8411600) == "SERVICOS"
    assert enrich.cnae_to_setor(None) == "SERVICOS"
    assert enrich.cnae_to_setor("abc") == "SERVICOS"


def test_enrich_from_cnpj_resolves_fields():
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client())
    assert res["fonte"] == "brasilapi"
    assert res["resolved"]["cnpj_ou_cpf"] == CNPJ_DIGITS
    assert res["resolved"]["razao_social"] == "Fazenda Boa Vista LTDA"
    assert res["resolved"]["municipio"] == "Araguaína"
    assert res["resolved"]["uf"] == "TO"
    assert res["resolved"]["setor"] == "COMERCIO"
    assert res["cnae"]["codigo"] == 4711302
    assert res["cnae"]["setor_derivado"] == "COMERCIO"
    assert "produto_principal" in res["unresolved"]
    assert "coeficientes_insumos" in res["unresolved"]
    assert "cnpj_ou_cpf" not in res["unresolved"]


def test_enrich_from_cnpj_agro_setor():
    payload = dict(FAKE_CNPJ_PAYLOAD, cnae_fiscal="0151301")
    res = enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(payload=payload))
    assert res["resolved"]["setor"] == "AGROPECUARIA"


def test_enrich_from_cnpj_http_error_raises():
    with pytest.raises(httpx.HTTPError):
        enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(status=404))


def test_enrich_from_cnpj_invalid():
    with pytest.raises(ValueError):
        enrich.enrich_from_cnpj("123", client=_mock_client())


def test_enrich_endpoint_success(client, monkeypatch):
    monkeypatch.setattr(
        "src.enrich.enrich_from_cnpj",
        lambda digits: {
            "resolved": {"razao_social": "X", "uf": "TO", "setor": "INDUSTRIA"},
            "unresolved": ["produto_principal"],
            "fonte": "brasilapi",
            "cnae": {"codigo": 1},
        },
    )
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ})
    assert res.status_code == 200
    body = res.json()
    assert body["fonte"] == "brasilapi"
    assert body["resolved"]["uf"] == "TO"


def test_enrich_endpoint_setor_override(client, monkeypatch):
    monkeypatch.setattr(
        "src.enrich.enrich_from_cnpj",
        lambda digits: {"resolved": {"setor": "SERVICOS"}, "unresolved": [], "fonte": "brasilapi", "cnae": {}},
    )
    res = client.post(
        "/projects/enrich",
        json={"cnpj_ou_cpf": CNPJ_DIGITS, "setor_override": "agropecuaria"},
    )
    assert res.status_code == 200
    assert res.json()["resolved"]["setor"] == "AGROPECUARIA"


def test_enrich_endpoint_cpf_422(client):
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": "123.456.789-01"})
    assert res.status_code == 422
    assert "CPF" in res.json()["detail"]


@pytest.fixture()
def consultas(monkeypatch):
    """Registra o que sairia para a BrasilAPI; nenhum teste usa rede."""
    feitas = []

    def falso(doc):
        feitas.append(doc)
        return {"resolved": {}, "fonte": "brasilapi"}

    monkeypatch.setattr("src.enrich.enrich_from_cnpj", falso)
    return feitas


@pytest.mark.parametrize("doc,trecho", [
    ("", "incompleto"),
    ("12345", "incompleto"),
    ("11222333000180", "inválido"),
    ("11111111111111", "inválido"),
    ("12ABC34501DE34", "inválido"),
    ("12ABC34501DEA5", "inválido"),
    ("00.000.000/0001-91", "exemplo"),
])
def test_documento_ruim_e_recusado_antes_da_consulta(client, consultas, doc, trecho):
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": doc})
    assert res.status_code == 422
    assert trecho in res.json()["detail"]
    assert consultas == []


@pytest.mark.parametrize("doc", ["12ABC34501DE35", "12.ABC.345/01DE-35", " 12.abc.345/01de-35 "])
def test_cnpj_com_letras_e_valido_mas_nao_e_consultado(client, consultas, doc):
    """Exemplo da própria Receita. Antes, as letras sumiam (sobravam 9 números)."""
    assert documento_fiscal.normalizar(doc) == "12ABC34501DE35"
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": doc})
    assert res.status_code == 422
    assert "válido" in res.json()["detail"] and "manualmente" in res.json()["detail"]
    assert consultas == []


def test_cnpj_com_tres_letras_nao_vira_cpf(client, consultas):
    base = "11A22B330C01"
    doc = next(f"{base}{d:02d}" for d in range(100) if documento_fiscal.cnpj_valido(f"{base}{d:02d}"))
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": doc})
    assert "CPF" not in res.json()["detail"]


def test_documento_fiscal_numerico_e_cpf():
    assert documento_fiscal.cnpj_valido("11222333000181")
    assert documento_fiscal.cpf_valido("52998224725")
    assert not documento_fiscal.cpf_valido("52998224726")
    assert documento_fiscal.normalizar("abc") == ""
    assert documento_fiscal.normalizar(None) == ""


def test_efno_aceita_cnpj_com_letras_sem_apagar():
    assert documents.efno_pendencias_documento("12.abc.345/01de-35") == []
    assert documents.efno_pendencias_documento("12ABC34501DE36")
    assert efno_campos._fmt_doc("12.abc.345/01de-35") == "12ABC34501DE35"
    assert efno_campos._fmt_doc("11.222.333/0001-81") == "11222333000181"


@pytest.mark.parametrize("valor,ligada", [
    ("", True), ("true", True), ("1", True), ("SIM", True),
    ("false", False), ("0", False), ("off", False), ("flase", False),
])
def test_chave_desliga_consulta_externa(client, consultas, monkeypatch, valor, ligada):
    monkeypatch.setenv("CNPJ_CONSULTA_EXTERNA", valor)
    assert client.get("/projects/enrich/config").json() == {"consulta_externa": ligada}
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ})
    assert res.status_code == (200 if ligada else 503)
    assert consultas == ([CNPJ_DIGITS] if ligada else [])


def _falha_http(status):
    req = httpx.Request("GET", f"https://interno.exemplo/{CNPJ_DIGITS}")
    return httpx.HTTPStatusError(f"erro em {req.url}", request=req, response=httpx.Response(status, request=req))


@pytest.mark.parametrize("erro,status", [
    (_falha_http(404), 404), (_falha_http(429), 502), (_falha_http(500), 502),
    (httpx.ConnectTimeout("interno.exemplo"), 502), (ValueError("interno.exemplo"), 502),
])
def test_falha_da_consulta_nao_vaza_detalhe(client, monkeypatch, caplog, erro, status):
    def boom(doc):
        raise erro

    monkeypatch.setattr("src.enrich.enrich_from_cnpj", boom)
    with caplog.at_level("WARNING", logger="desenvolveto"):
        res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ_DIGITS})
    assert res.status_code == status
    assert "manualmente" in res.json()["detail"]
    for segredo in ("interno.exemplo", CNPJ_DIGITS):
        assert segredo not in res.text
        assert segredo not in caplog.text


def test_limite_de_consultas_por_ip(client, consultas):
    for _ in range(api._ENRICH_RATE_LIMIT):
        assert client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ}).status_code == 200
    # Número errado continua explicado e não gasta o limite.
    assert client.post("/projects/enrich", json={"cnpj_ou_cpf": "123"}).status_code == 422
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ})
    assert res.status_code == 429
    assert "manualmente" in res.json()["detail"]
    assert len(consultas) == api._ENRICH_RATE_LIMIT


@pytest.mark.parametrize("conexao,cabecalhos,esperado", [
    # Produção: Traefik (rede interna) ← Cloudflare ← visitante
    ("172.18.0.5", {"x-real-ip": "104.16.0.9", "cf-connecting-ip": "198.51.100.7"}, "198.51.100.7"),
    ("172.18.0.5", {"x-real-ip": "104.16.0.9", "cf-connecting-ip": "2001:db8:1:2:3::4"}, "2001:db8:1:2::/64"),
    # Direto na origem, com cabeçalho forjado: vale o IP real
    ("172.18.0.5", {"x-real-ip": "203.0.113.4", "cf-connecting-ip": "198.51.100.7"}, "203.0.113.4"),
    ("8.8.4.4", {"x-real-ip": "198.51.100.7", "cf-connecting-ip": "198.51.100.7"}, "8.8.4.4"),
    # Sem proxy ou cabeçalho inválido
    ("172.18.0.5", {}, "172.18.0.5"),
    ("172.18.0.5", {"x-real-ip": "lixo"}, "172.18.0.5"),
])
def test_ip_do_cliente_atras_do_proxy(conexao, cabecalhos, esperado):
    req = Request({
        "type": "http", "client": (conexao, 1234),
        "headers": [(k.encode(), v.encode()) for k, v in cabecalhos.items()],
    })
    assert api._ip_do_cliente(req) == esperado


def test_sem_cnae_nao_inventa_setor():
    payload = {k: v for k, v in FAKE_CNPJ_PAYLOAD.items() if not k.startswith("cnae")}
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client(payload=payload))
    assert "setor" not in res["resolved"]
    assert "cnae_principal" not in res["resolved"]


def test_resposta_que_nao_e_objeto_vira_erro():
    with pytest.raises(ValueError):
        enrich.enrich_from_cnpj(CNPJ, client=_mock_client(payload=["x"]))
