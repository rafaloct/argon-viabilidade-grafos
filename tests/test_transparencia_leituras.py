"""Retrato dos portais na ficha: sem portal na abertura, com a última leitura boa e sem número inventado."""

import asyncio
import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.transparencia import CONFIRMADA, leituras, registro
from src.transparencia.cliente import Cliente

cliente = TestClient(app)
MIRACEMA, HOJE = "1713205", date(2026, 12, 29)


@pytest.fixture(autouse=True)
def ligada(monkeypatch, tmp_path):
    monkeypatch.setenv("TRANSPARENCIA_MUNICIPAL", "true")
    monkeypatch.setenv("TRANSPARENCIA_COPIA_PATH", str(tmp_path / "copia.json"))
    monkeypatch.delenv("TRANSPARENCIA_ATUALIZAR", raising=False)
    return tmp_path / "copia.json"


def ficha(nome):
    r = cliente.get(f"/territorial/municipalities/{nome}/transparencia")
    assert r.status_code == 200
    return r.json()


def ler(responde, antes=None):
    async def corre():
        async with Cliente(httpx.MockTransport(responde), espera_s=0) as c:
            return await leituras.ler_municipio(c, MIRACEMA, ["licitacoes", "estrutura", "ouvidoria"], antes or {}, HOJE)
    return asyncio.run(corre())


def portal(p):
    if p.url.path.endswith("licitacoes_mg"):
        abertas = p.url.params.get("abertas")
        linhas = [{"numero": n, "data_abertura": a, "data_julgamento": j, "descricao": "  OBRA \n NOVA ", "modalidade": "PREGÃO"} for n, a, j in (
            ("3", "", "10/02/2027"), ("1", "20/12/2026", "29/12/2026"), ("2", "01/12/2026", "02/12/2026"), ("4", None, None))]
        return httpx.Response(200, json={"total": 24 if abertas else 47, "dados": linhas if abertas else linhas[:1]})
    if p.url.path.endswith("ouvidoria"):
        return httpx.Response(200, json={"total": 0})
    return httpx.Response(200, json=[{"unidade_nome": "Gabinete"}] * 3)


def test_retrato_do_projeto_cobre_todos_os_confirmados():
    d = json.loads(leituras.ARQUIVO.read_text(encoding="utf-8"))["municipios"]
    assert set(d) == {i for i, m in registro()["municipios"].items() if m["situacao"] == CONFIRMADA}
    texto = leituras.ARQUIVO.read_text(encoding="utf-8")
    assert "@" not in texto and "cpf" not in texto.lower()
    for m in d.values():
        for r in m.values():
            assert r.get("total") != 0 and (r["erro"] or r["lido_em"])


def test_desligada_por_padrao_e_municipio_desconhecido(monkeypatch):
    assert cliente.get("/territorial/municipalities/Inexistente/transparencia").status_code == 404
    monkeypatch.delenv("TRANSPARENCIA_MUNICIPAL")
    assert ficha("Palmas") == {"municipio": "Palmas", "ativa": False}


def test_abrir_a_ficha_nunca_consulta_portal(monkeypatch):
    monkeypatch.setattr(httpx.AsyncClient, "request", lambda *a, **k: pytest.fail("saiu pedido"))
    for m in registro()["municipios"].values():
        d = ficha(m["nome"])
        assert d["situacao"] == m["situacao"] and (d["recursos"] if d["situacao"] == CONFIRMADA else d["motivo"] and not d["recursos"])


def test_le_o_ano_as_abertas_e_so_as_datas_que_ainda_vem():
    r = ler(portal)
    assert (r["licitacoes"]["total"], r["licitacoes"]["ano"], r["licitacoes"]["abertas"]) == (47, 2026, 24)
    assert [(s["numero"], s["data"], s["objeto"]) for s in r["licitacoes"]["sessoes"]] == [("1", "2026-12-29", "OBRA NOVA"), ("3", "2027-02-10", "OBRA NOVA")]
    assert r["estrutura"]["total"] == 3 and r["ouvidoria"]["situacao"] == "vazia" and r["ouvidoria"]["total"] is None


def test_portal_fora_mantem_a_ultima_boa_com_a_hora_dela():
    boa = ler(portal)
    r = ler(lambda _: httpx.Response(500), boa)
    assert r["licitacoes"]["total"] == 47 and r["licitacoes"]["lido_em"] == boa["licitacoes"]["lido_em"] and "500" in r["licitacoes"]["erro"]
    nunca = ler(lambda _: httpx.Response(500))
    assert nunca["licitacoes"]["situacao"] == "falha" and "total" not in nunca["licitacoes"]


def test_sessao_vencida_some_e_leitura_velha_avisa(ligada):
    lido = datetime(2026, 12, 29, 12, tzinfo=timezone.utc)
    dado = {"licitacoes": {"situacao": "lida", "total": 2, "ano": 2026, "erro": "", "lido_em": lido.isoformat(), "abertas": 2,
                           "sessoes": [{"data": "2026-12-30"}, {"data": "2027-02-10"}]}}
    ligada.write_text(json.dumps({"lido_em": (datetime.now(timezone.utc) + timedelta(days=900)).isoformat(), "municipios": {MIRACEMA: dado}}), encoding="utf-8")
    r = leituras.consultar(MIRACEMA, lido)["recursos"][0]
    assert len(r["sessoes"]) == 2 and r["antiga"] is False
    r = leituras.consultar(MIRACEMA, lido + timedelta(days=8))["recursos"][0]
    assert [s["data"] for s in r["sessoes"]] == ["2027-02-10"] and r["antiga"] is True


def test_copia_quebrada_ou_mais_velha_nao_vale(ligada):
    projeto = json.loads(leituras.ARQUIVO.read_text(encoding="utf-8"))["lido_em"]
    for corpo in ("{quebrado", json.dumps({"lido_em": "2020-01-01T00:00:00+00:00", "municipios": {}})):
        ligada.write_text(corpo, encoding="utf-8")
        assert leituras.atual()["lido_em"] == projeto


def test_atualizar_grava_no_volume_e_so_roda_ligado(ligada, monkeypatch):
    async def novo(antes):
        return {"lido_em": "2099-01-01T00:00:00+00:00", "municipios": antes["municipios"]}
    monkeypatch.setattr(leituras, "ler_todos", novo)
    assert leituras.iniciar() is False and leituras.atualiza_sozinha() is False
    # Nunca leu neste servidor: lê já. Depois, só quando fizer um dia.
    assert leituras.na_hora() is True
    assert leituras.atualizar() and leituras.atual()["lido_em"].startswith("2099")
    assert leituras.na_hora() is False
    d = json.loads(ligada.read_text(encoding="utf-8"))
    d["lido_em"] = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
    ligada.write_text(json.dumps(d), encoding="utf-8")
    monkeypatch.setattr(leituras, "ARQUIVO", ligada)
    leituras._abrir.cache_clear()
    assert leituras.na_hora() is True
    monkeypatch.setenv("TRANSPARENCIA_ATUALIZAR", "true")
    assert leituras.atualiza_sozinha() is True
    # Sem volume não há onde guardar: não liga.
    monkeypatch.setattr(leituras, "_copia", lambda: None)
    assert leituras.atualiza_sozinha() is False and leituras.na_hora() is False


@pytest.mark.parametrize("no_ano,esperado", [(0, (47, 2026, 24)), (2, (2, 2027, 2))])
def test_virada_do_ano_nao_apaga_as_licitacoes_do_ano_que_acabou(no_ano, esperado):
    def janeiro(p):
        if not p.url.path.endswith("licitacoes_mg"):
            return portal(p)
        if p.url.params["ano"] == "2026":
            return portal(p)
        linhas = [{"numero": "9", "data_julgamento": "20/01/2027", "descricao": "NOVA"}] if no_ano else []
        return httpx.Response(200, json={"total": no_ano, "dados": linhas})

    async def corre():
        async with Cliente(httpx.MockTransport(janeiro), espera_s=0) as c:
            return (await leituras.ler_municipio(c, MIRACEMA, ["licitacoes"], {}, date(2027, 1, 1)))["licitacoes"]
    r = asyncio.run(corre())
    assert (r["total"], r["ano"], r["abertas"]) == esperado
    # A sessão de fevereiro é de licitação de 2026 e continua aparecendo nos dois casos.
    assert [s["numero"] for s in r["sessoes"]] == (["9", "3"] if no_ano else ["3"])
