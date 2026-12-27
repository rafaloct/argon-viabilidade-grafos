"""Contrato das fontes oficiais por município. Dados sintéticos; nenhuma ida à rede."""

import json
from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.fontes import comum
from src import api, fontes_oficiais as F

AGORA = datetime(2026, 12, 27, tzinfo=timezone.utc)


def fonte(**extra):
    return {
        "id": "teste", "nome": "Fonte sintética", "titulo": "Dado sintético", "pagina": "https://exemplo.invalid",
        "licenca": "Aberta", "definicao": "O que é.", "limite": "O que não prova.", "vazio": "Sem registro na base.",
        "situacao": "lida", "base": "Até novembro de 2026", "lido_em": "2026-12-20T00:00:00+00:00",
        "validade_dias": 30, "municipios": {"1721000": [{"rotulo": "Total", "valor": 1.5, "unidade": "rs"}]}, **extra,
    }


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "PASTA", tmp_path)
    F._ler.cache_clear()
    yield tmp_path
    F._ler.cache_clear()


def gravar(pasta, d):
    (pasta / f"{d['id']}.json").write_text(json.dumps(d), encoding="utf-8")


def test_desligada_por_padrao(pasta, monkeypatch):
    monkeypatch.delenv("FONTES_OFICIAIS", raising=False)
    gravar(pasta, fonte())
    assert F.consultar() == {"ativa": False, "fontes": []}


@pytest.mark.parametrize("pedido,esperado", [("teste", ["teste"]), ("outra", []), (" Outra , TESTE ", ["teste"]), ("todas", ["teste"])])
def test_liga_so_a_fonte_pedida(pasta, monkeypatch, pedido, esperado):
    monkeypatch.setenv("FONTES_OFICIAIS", pedido)
    gravar(pasta, fonte())
    assert [f["id"] for f in F.consultar()["fontes"]] == esperado


def test_municipio_com_e_sem_registro(pasta, monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    gravar(pasta, fonte())
    c = TestClient(api.app)
    com = c.get("/territorial/fontes-oficiais/1721000").json()["fontes"][0]
    sem = c.get("/territorial/fontes-oficiais/1700251").json()["fontes"][0]
    assert com["linhas"][0]["valor"] == 1.5
    assert sem["linhas"] == [] and sem["vazio"] == "Sem registro na base."
    geral = c.get("/territorial/fontes-oficiais").json()
    assert geral["ativa"] and geral["fontes"][0]["municipios_com_registro"] == 1
    assert "municipios" not in geral["fontes"][0]


def test_copia_velha_avisa(pasta, monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    gravar(pasta, fonte(validade_dias=5))
    assert F.consultar(agora=AGORA)["fontes"][0]["pode_haver_mais_nova"] is True


def test_base_antiga_avisa_mesmo_lida_hoje(pasta, monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    gravar(pasta, fonte())
    assert F.consultar(agora=AGORA)["fontes"][0]["pode_haver_mais_nova"] is False
    F._ler.cache_clear()
    gravar(pasta, fonte(base_antiga=True))
    assert F.consultar(agora=AGORA)["fontes"][0]["pode_haver_mais_nova"] is True


def test_sem_leitura_traz_motivo_e_nenhum_numero(pasta, monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    gravar(pasta, fonte(situacao="sem_leitura", motivo="O serviço recusou a consulta.", municipios={}))
    f = F.consultar("1721000")["fontes"][0]
    assert f["motivo"] and f["linhas"] == [] and f["municipios_com_registro"] == 0


@pytest.mark.parametrize("estrago", [
    {"licenca": ""}, {"situacao": "ok"}, {"base": ""}, {"validade_dias": 0}, {"municipios": {}},
    {"lido_em": "ontem"}, {"municipios": {"3550308": []}},
    {"situacao": "sem_leitura", "motivo": ""}, {"situacao": "sem_leitura", "motivo": "Caiu."},
    {"municipios": {"1721000": [{"rotulo": "x", "valor": None, "unidade": "rs"}]}},
    {"municipios": {"1721000": [{"rotulo": "x", "valor": "1", "unidade": "n"}]}},
    {"municipios": {"1721000": [{"rotulo": "x", "valor": 1, "unidade": "rs", "cpf": "1"}]}},
])
def test_contrato_recusa(estrago):
    with pytest.raises(ValueError):
        F.conferir(fonte(**estrago))


def test_arquivo_estragado_nao_derruba_as_outras(pasta, monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    (pasta / "ruim.json").write_text("{", encoding="utf-8")
    gravar(pasta, fonte())
    assert [f["id"] for f in F.consultar()["fontes"]] == ["teste"]


def test_arquivos_do_repositorio_cumprem_o_contrato():
    for c in F.PASTA.glob("*.json"):
        d = F.conferir(json.loads(c.read_text(encoding="utf-8")))
        assert d["id"] == c.stem
        proibidos = ("cpf", "nome_embargado", "autuado", "socio")
        assert not any(p in c.read_text(encoding="utf-8").lower() for p in proibidos), c.name


def test_municipio_pelo_nome():
    t = comum.municipios()
    assert len(t) == 139
    assert comum.codigo("COUTO DE MAGALHÃES", t) == comum.codigo("Couto Magalhães", t)
    with pytest.raises(ValueError):
        comum.codigo("Cidade Inventada", t)


def test_erro_dentro_de_resposta_200(monkeypatch):
    monkeypatch.setattr(comum.time, "sleep", lambda s: None)
    monkeypatch.setattr(comum.httpx, "get", lambda *a, **k: httpx.Response(
        200, json={"error": {"code": 500}}, request=httpx.Request("GET", "https://exemplo.invalid")))
    with pytest.raises(ValueError):
        comum.pedir("https://exemplo.invalid")


def test_gravar_nao_troca_arquivo_bom_por_ruim(pasta):
    comum.gravar(fonte())
    with pytest.raises(ValueError):
        comum.gravar(fonte(municipios={}))
    assert json.loads((pasta / "teste.json").read_text(encoding="utf-8"))["municipios"]
