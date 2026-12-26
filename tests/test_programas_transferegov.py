"""Programas do Transferegov com dia final. Dados sintéticos, sem rede."""

from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from src import opportunities_feed as feed

HOJE = date(2026, 12, 26)


def _prog(**k):
    return {
        "id_programa": 1,
        "cod_programa": "9900020260001",
        "nome_programa": "Programa  sintético",
        "descricao": "Descrição\nsintética",
        "desc_orgao_sup_programa": "MINISTÉRIO SINTÉTICO",
        "sit_programa": "DISPONIBILIZADO",
        "uf_programa": "TO",
        "dt_prog_ini_receb_prop": "2026-02-01",
        "dt_prog_fim_receb_prop": "2026-12-31",
        "natureza_juridica_programa": "Administração Pública Municipal",
        "modalidade_programa": "CONVENIO",
        "criterios_de_selecao": "",
        **k,
    }


def _lido(*naturezas, **k):
    return {**_prog(**k), "_naturezas": list(naturezas)}


MUNICIPAL = "Administração Pública Municipal"


@pytest.fixture(autouse=True)
def _dia_fixo(monkeypatch):
    monkeypatch.setattr(feed, "_hoje_brasilia", lambda: HOJE)
    monkeypatch.delenv("OPPS_TRANSFEREGOV_PROGRAMAS_URL", raising=False)
    monkeypatch.delenv("PORTAL_TRANSPARENCIA_API_KEY", raising=False)
    monkeypatch.delenv("chave-api-dados", raising=False)
    monkeypatch.delenv("DOE_TO_FEED_URL", raising=False)
    feed.reset_oportunidades_cache()
    yield
    feed.reset_oportunidades_cache()


@pytest.mark.parametrize(
    ("campos", "entra"),
    [
        ({}, True),
        ({"dt_prog_fim_receb_prop": "2026-12-26"}, True),
        ({"dt_prog_fim_receb_prop": "2026-12-25"}, False),
        ({"dt_prog_ini_receb_prop": "2026-12-26"}, True),
        ({"dt_prog_ini_receb_prop": "2026-12-27"}, False),
        ({"dt_prog_fim_receb_prop": None}, False),
        ({"dt_prog_fim_receb_prop": "31/12/2026"}, False),
        ({"dt_prog_ini_receb_prop": None}, False),
        ({"sit_programa": "INATIVO"}, False),
        ({"sit_programa": "CADASTRADO"}, False),
        ({"uf_programa": "GO"}, False),
    ],
)
def test_so_entra_quem_recebe_proposta_hoje(campos, entra):
    assert feed._programa_recebe_proposta(_prog(**campos), HOJE) is entra


def test_busca_todas_as_faixas_e_paginas(monkeypatch):
    pedidos = []

    def _json(url, *a, **k):
        q = {c: v[0] for c, v in parse_qs(urlsplit(url).query).items()}
        assert (q["uf_programa"], q["sit_programa"]) == ("TO", "DISPONIBILIZADO")
        faixa, pag = q["expiracao_prog_prop_voluntaria"], int(q["pagina"])
        pedidos.append((faixa, pag))
        if faixa == "EXPIRACAO_PROG_MUITO_PROX":
            return {"data": [_prog(id_programa=pag)], "total_pages": 2}
        return {"data": [], "total_pages": 0}

    monkeypatch.setattr(feed, "_request_json", _json)
    itens = feed.fetch_transferegov_programas()
    assert [i["id_programa"] for i in itens] == [1, 2]
    assert len(pedidos) == 4
    assert {f for f, _ in pedidos} == set(feed._PROGRAMAS_NO_PRAZO)


@pytest.mark.parametrize("ruim", [None, {"detail": "erro"}, []])
def test_resposta_incompleta_e_falha_e_nao_lista_menor(monkeypatch, ruim):
    monkeypatch.setattr(
        feed,
        "_request_json",
        lambda url, *a, **k: ruim
        if "PROG_DISTANTE" in url
        else {"data": [_prog()], "total_pages": 1},
    )
    assert feed.fetch_transferegov_programas() is None


def test_paginas_alem_do_teto_e_falha(monkeypatch):
    monkeypatch.setattr(
        feed, "_request_json", lambda *a, **k: {"data": [_prog()], "total_pages": 99}
    )
    assert feed.fetch_transferegov_programas() is None


def test_linhas_repetidas_viram_um_programa_com_todos_os_proponentes(monkeypatch):
    linhas = [_prog(), _prog(), _prog(natureza_juridica_programa="Consórcio Público")]
    monkeypatch.setattr(
        feed,
        "_request_json",
        lambda url, *a, **k: {
            "data": linhas if "MUITO_PROX" in url else [],
            "total_pages": 1,
        },
    )
    [p] = feed.fetch_transferegov_programas()
    o = feed._normalizar_programa(p)
    assert o["detalhes"]["publico_alvo"] == (
        "Prefeituras e órgãos municipais; Consórcios públicos"
    )
    assert o["municipios_elegiveis"] == ["Todos os 139 municípios do Tocantins"]


def test_normaliza_sem_inventar_valor_nem_municipio():
    o = feed._normalizar_programa(_lido(MUNICIPAL))
    assert o["id"] == "OPP-TGOV-PROG-1"
    assert o["titulo"] == "Programa sintético"
    assert o["prazo_submissao"] == "Até 31/12/2026"
    assert o["valor_global"] is None and o["dados_parciais"] is True
    assert o["municipios_elegiveis"] == ["Todos os 139 municípios do Tocantins"]
    assert o["detalhes"]["publico_alvo"] == "Prefeituras e órgãos municipais"
    assert "criterios_selecao" not in o["detalhes"]
    # Estas palavras fariam a tela tratar o programa como emenda já destinada.
    assert not {"emenda", "transfer"} & set(o["categoria"].lower().split())


@pytest.mark.parametrize(
    ("natureza", "publico"),
    [
        ("Organização da Sociedade Civil", "Organizações da sociedade civil"),
        ("Consórcio Público", "Consórcios públicos"),
        ("Natureza nova", "Natureza nova"),
    ],
)
def test_outros_proponentes_ficam_sem_municipio(natureza, publico):
    o = feed._normalizar_programa(_lido(natureza))
    assert o["municipios_elegiveis"] == []
    assert o["detalhes"]["publico_alvo"] == publico


def test_feed_conta_a_fonte_e_a_falha_aparece(monkeypatch):
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_transferegov_programas", lambda **k: [_lido(MUNICIPAL)])
    assert [o["id"] for o in feed.get_opportunities([])] == ["OPP-TGOV-PROG-1"]
    st = feed.get_feed_status()["fontes"]["transferegov_programas"]
    assert (st["status"], st["itens"]) == ("ok", 1)
    feed.reset_oportunidades_cache()
    monkeypatch.setattr(feed, "fetch_transferegov_programas", lambda **k: None)
    assert feed.get_opportunities([]) == []
    st = feed.get_feed_status()["fontes"]["transferegov_programas"]
    assert (st["status"], st["itens"]) == ("falha", 0)
