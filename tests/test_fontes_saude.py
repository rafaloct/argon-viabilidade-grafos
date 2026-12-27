"""Saúde das fontes: só lê o que está guardado, e o alerta sai uma vez por mudança."""

import logging
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from src import copia_local, fontes_saude, opportunities_feed
from src.api import app

cliente = TestClient(app)
ROTA = "/territorial/fontes/saude"


@pytest.fixture
def fonte(monkeypatch, tmp_path):
    monkeypatch.setenv("FONTES_SAUDE_ATIVO", "true")
    monkeypatch.setenv("SINT_ATIVA", "true")
    monkeypatch.setenv("SINT_CAMINHO", str(tmp_path / "c.json"))
    monkeypatch.setattr(fontes_saude, "_avisadas", {})
    monkeypatch.setitem(opportunities_feed._oportunidades_cache, "fontes", None)
    copias = []
    monkeypatch.setattr(copia_local, "COPIAS", copias)
    monkeypatch.setattr(fontes_saude, "COPIAS", copias)

    def coletar():
        raise httpx.ConnectError("fora")

    return copia_local.CopiaLocal(nome="sintética", var_ativa="SINT_ATIVA", var_caminho="SINT_CAMINHO", arquivo="x",
                                  validade_s=3600, espera_s=60, versao=1, coletar=coletar)


def guardar(c, horas):
    c.gravar({"versao": 1, "coletado_em": (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat()})


def situacao():
    return cliente.get(ROTA).json()["fontes"][0]["situacao"]


def test_desligada_por_padrao(monkeypatch):
    monkeypatch.delenv("FONTES_SAUDE_ATIVO", raising=False)
    r = cliente.get(ROTA + "?exigir=true")
    assert r.status_code == 200 and r.json() == {"ativa": False}


def test_as_situacoes_e_o_codigo_para_o_monitor(fonte, monkeypatch):
    monkeypatch.setattr(fonte, "disparar", lambda: pytest.fail("a consulta não pode ir à fonte"))
    assert situacao() == "sem_leitura"
    guardar(fonte, 0.5)
    assert situacao() == "em_dia" and cliente.get(ROTA + "?exigir=true").status_code == 200
    guardar(fonte, 2)
    assert situacao() == "vencida"
    assert cliente.get(ROTA).status_code == 200 and cliente.get(ROTA + "?exigir=true").status_code == 503
    fonte.atualizar()
    r = cliente.get(ROTA).json()["fontes"][0]
    assert r == {"fonte": "sintética", "situacao": "falhando", "tem_copia": True, "idade_horas": 2.0, "validade_horas": 1.0}
    monkeypatch.setenv("SINT_ATIVA", "")
    assert situacao() == "desligada" and cliente.get(ROTA + "?exigir=true").status_code == 200


def test_alerta_uma_vez_por_mudanca_e_avisa_a_volta(fonte, caplog):
    guardar(fonte, 2)
    with caplog.at_level(logging.WARNING, logger="src.fontes_saude"):
        for _ in range(3):
            fontes_saude.saude()
        guardar(fonte, 0)
        fontes_saude.saude()
    assert [r.levelname for r in caplog.records] == ["ERROR", "WARNING"]
    assert "ALERTA fonte sintética: vencida" in caplog.text


def test_fontes_do_radar_entram_com_a_mesma_regra(fonte, monkeypatch):
    monkeypatch.setitem(opportunities_feed._oportunidades_cache, "live_items", [])
    agora = datetime.now(timezone.utc)
    novo, velho = agora.isoformat(), (agora - timedelta(days=3)).isoformat()
    monkeypatch.setitem(opportunities_feed._oportunidades_cache, "fontes", {
        "a": {"status": "ok", "itens": 3, "atualizado_em": novo}, "b": {"status": "falha", "itens": 0, "atualizado_em": novo},
        "c": {"status": "ok", "itens": 3, "atualizado_em": velho}, "d": {"status": "sem_chave", "itens": 0, "atualizado_em": novo}})
    assert {f["fonte"]: f["situacao"] for f in fontes_saude._radar()} == {
        "radar a": "em_dia", "radar b": "falhando", "radar c": "vencida", "radar d": "desligada"}


def test_fontes_reais_se_registram_sozinhas():
    assert {"obras CODEVASF"} <= {c.nome for c in copia_local.COPIAS}
