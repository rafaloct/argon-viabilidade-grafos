"""Cópia em disco das oportunidades: prazo de 30 dias e apagamento sozinho. Dados sintéticos."""

import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from src import api, opportunities_feed as feed, oportunidades_copia as copia


def _ts(dias=0.0):
    return (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat(timespec="seconds")


def _item(nome="EMPRESA SINTÉTICA"):
    return {"id": f"SINT-{nome}", "titulo": nome, "detalhes": {"cnpj": "00.000.000/0000-00"}}


@pytest.fixture
def arq(tmp_path, monkeypatch):
    p = tmp_path / "oportunidades.json"
    monkeypatch.setenv("OPORTUNIDADES_COPIA_PATH", str(p))
    monkeypatch.delenv("OPORTUNIDADES_COPIA_RETENCAO_DIAS", raising=False)
    monkeypatch.delenv("OPORTUNIDADES_COPIA_ATIVA", raising=False)
    return p


def _planta(arq, **partes):
    """Escreve direto no disco, como uma cópia antiga que ficou lá."""
    arq.write_text(json.dumps({"versao": 1, "partes": {
        o: {"status": "ok", "itens": i, "lido_em": ts} for o, (i, ts) in partes.items()}}), encoding="utf-8")


def test_prazo_e_30_dias_e_so_encurta(monkeypatch):
    assert copia.RETENCAO_DIAS == 30
    for pedido, dias in (("", 30), ("7", 7), ("90", 30), ("0", 1), ("-5", 1), ("abc", 30)):
        monkeypatch.setenv("OPORTUNIDADES_COPIA_RETENCAO_DIAS", pedido)
        assert copia.retencao().days == dias


def test_grava_so_para_o_dono_e_le_igual(arq):
    partes = {"transferegov": ("ok", [_item()], _ts()), "doe_to": ("nao_configurado", [], _ts())}
    copia.gravar(partes)
    assert copia.ler() == partes
    assert oct(os.stat(arq).st_mode & 0o777) == "0o600"
    assert json.loads(arq.read_text(encoding="utf-8"))["retencao_dias"] == 30


def test_vencida_some_do_disco_e_a_que_esta_no_prazo_fica(arq):
    _planta(arq, transferegov=([_item("VENCIDA")], _ts(30.01)), portal_transparencia=([_item("NOVA")], _ts(29.9)))
    assert copia.apagar_vencidas() == 1
    texto = arq.read_text(encoding="utf-8")
    assert "VENCIDA" not in texto and "NOVA" in texto
    assert copia.apagar_vencidas() == 0


def test_tudo_vencido_apaga_o_arquivo(arq):
    _planta(arq, transferegov=([_item()], _ts(31)))
    assert copia.apagar_vencidas() == 1 and not arq.exists()


@pytest.mark.parametrize("conteudo", ["{", "[]", '{"versao": 99, "partes": {}}',
                                      '{"versao": 1, "partes": {"x": {"status": "ok", "itens": [1], "lido_em": "ontem"}}}'])
def test_sem_data_legivel_apaga(arq, conteudo):
    arq.write_text(conteudo, encoding="utf-8")
    copia.apagar_vencidas()
    assert not arq.exists()


def test_data_no_futuro_nao_escapa_do_prazo(arq):
    _planta(arq, transferegov=([_item()], _ts(-40)))
    copia.apagar_vencidas()
    assert not arq.exists()


def test_sobra_de_gravacao_interrompida_tambem_sai(arq):
    sobra = arq.with_name(arq.name + ".novo")
    sobra.write_text("NOME", encoding="utf-8")
    copia.apagar_vencidas()
    assert not sobra.exists()


def test_desligar_apaga_o_que_ja_estava_la(arq, monkeypatch):
    copia.gravar({"transferegov": ("ok", [_item()], _ts())})
    monkeypatch.setenv("OPORTUNIDADES_COPIA_ATIVA", "0")
    copia.apagar_vencidas()
    assert not arq.exists()
    copia.gravar({"transferegov": ("ok", [_item()], _ts())})
    assert not arq.exists()


def test_fonte_fora_do_ar_nao_renova_o_prazo(arq):
    """A leitura antiga repetida pela lista mantém a data em que foi lida."""
    copia.gravar({"transferegov": ("falha", [_item("ANTIGA")], _ts(31)), "doe_to": ("ok", [_item("NOVA")], _ts())})
    assert "ANTIGA" not in arq.read_text(encoding="utf-8")


def test_disco_com_defeito_nao_derruba_a_lista(monkeypatch, tmp_path):
    monkeypatch.setenv("OPORTUNIDADES_COPIA_PATH", str(tmp_path / "nao-existe" / "x.json"))
    copia.gravar({"transferegov": ("ok", [_item()], _ts())})
    assert copia.apagar_vencidas() == 0 and copia.ler() == {}


def test_sem_volume_nao_ha_copia(monkeypatch, tmp_path):
    monkeypatch.delenv("OPORTUNIDADES_COPIA_PATH", raising=False)
    monkeypatch.setattr(copia, "PASTA_PADRAO", tmp_path / "ausente")
    assert copia.caminho() is None and not copia.ativa() and copia.ler() == {}
    monkeypatch.setattr(copia, "PASTA_PADRAO", tmp_path)
    assert copia.ativa()


@pytest.fixture
def servidor_novo(monkeypatch):
    """Processo recém-publicado: memória vazia e nenhuma leitura feita."""
    chamadas = []

    def coletar(origem):
        chamadas.append(origem)
        return "ok", [_item("DA FONTE")], _ts()
    feed.reset_oportunidades_cache()
    monkeypatch.setattr(feed, "_copia_pendente", True)
    monkeypatch.setattr(feed, "_coletar_fonte", coletar)
    yield chamadas
    feed.reset_oportunidades_cache()


def test_volta_da_publicacao_com_a_lista_sem_ir_as_fontes(arq, servidor_novo):
    _planta(arq, **{o: ([_item(o)], _ts(0.1)) for o in feed._FONTES})
    assert {o["titulo"] for o in feed.get_opportunities([])} == set(feed._FONTES)
    assert servidor_novo == []
    s = feed.get_feed_status()["copia_em_disco"]
    assert s["ativa"] and s["retencao_dias"] == 30 and s["leituras"] == 4 and s["proximo_apagamento"]
    assert "SINT" not in json.dumps(s) and "cnpj" not in json.dumps(s)


def test_copia_vencida_nao_aparece_e_a_lista_vem_da_fonte(arq, servidor_novo):
    _planta(arq, transferegov=([_item("VENCIDA")], _ts(31)))
    assert [o["titulo"] for o in feed.get_opportunities([])] == ["DA FONTE"]
    assert "VENCIDA" not in arq.read_text(encoding="utf-8") and "DA FONTE" in arq.read_text(encoding="utf-8")


def test_atualizacao_pedida_vai_a_fonte(arq, servidor_novo):
    _planta(arq, transferegov=([_item("GUARDADA")], _ts(1)))
    feed.reset_oportunidades_cache()
    assert [o["titulo"] for o in feed.get_opportunities([])] == ["DA FONTE"]


def test_rotina_de_hora_em_hora_apaga_mesmo_com_as_fontes_fora(arq, monkeypatch):
    class Fim(Exception):
        pass

    voltas = []

    def dorme(_):
        voltas.append(1)
        if len(voltas) == 2:
            raise Fim
        _planta(arq, transferegov=([_item()], _ts(31)))   # venceu com o servidor no ar

    def fora():
        raise RuntimeError("fontes fora do ar")
    monkeypatch.setattr(api.time, "sleep", dorme)
    monkeypatch.setattr(api.opportunities, "list_opportunities", fora)
    with pytest.raises(Fim):
        api._manter_opportunities_feed()
    assert not arq.exists()
