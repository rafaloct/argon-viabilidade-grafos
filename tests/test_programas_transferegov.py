"""Programas do Transferegov com dia final. Dados sintéticos, sem rede."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from types import SimpleNamespace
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


# --- Prazo vencido e releitura da fonte que falhou ---


def _ids():
    return [o["id"] for o in feed.get_opportunities([])]


@pytest.fixture
def relogio(monkeypatch):
    """Relógio controlado e releitura na mesma thread, para o teste ser exato."""
    agora = [1000.0]
    monkeypatch.setattr(feed, "time", SimpleNamespace(monotonic=lambda: agora[0]))

    class _Direto:
        def __init__(self, target, args, daemon):
            self.start = lambda: target(*args)

    monkeypatch.setattr(feed, "threading", SimpleNamespace(Thread=_Direto))
    return agora


def _fontes(monkeypatch, especiais, programas):
    """Cada chamada consome a próxima resposta; a lista guarda o que falta."""
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: especiais.pop(0))
    monkeypatch.setattr(
        feed, "fetch_transferegov_programas", lambda **k: programas.pop(0)
    )


ESPECIAL = {"titulo": "Especial sintética", "descricao": "d", "valor": 1.0}


def test_vencido_sai_na_virada_do_dia_sem_nova_leitura(monkeypatch):
    amanha = _lido(MUNICIPAL, dt_prog_fim_receb_prop="2026-12-30")
    depois = _lido(MUNICIPAL, id_programa=2)
    _fontes(monkeypatch, [[]], [[amanha, depois]])
    assert len(_ids()) == 2
    monkeypatch.setattr(feed, "_hoje_brasilia", lambda: date(2026, 12, 30))
    assert len(_ids()) == 2  # o último dia ainda vale
    monkeypatch.setattr(feed, "_hoje_brasilia", lambda: date(2026, 12, 31))
    assert _ids() == ["OPP-TGOV-PROG-2"]
    st = feed.get_feed_status()
    assert st["live"] == 1
    assert st["fontes"]["transferegov_programas"]["itens"] == 1


def test_so_a_fonte_que_falhou_e_relida_depois_do_intervalo(monkeypatch, relogio):
    especiais, programas = [[ESPECIAL]], [None, [_lido(MUNICIPAL)]]
    _fontes(monkeypatch, especiais, programas)
    assert len(_ids()) == 1
    relogio[0] += feed._RELER_FALHA_S - 1
    _ids()
    assert len(programas) == 1  # ainda cedo
    relogio[0] += 1
    assert len(_ids()) == 2
    assert (especiais, programas) == ([], [])  # a fonte boa não foi lida de novo
    st = feed.get_feed_status()["fontes"]
    assert (st["transferegov"]["itens"], st["transferegov_programas"]["itens"]) == (1, 1)
    relogio[0] += feed._RELER_FALHA_S
    _ids()  # nada falhou: não relê


def test_releitura_que_falha_espera_outro_intervalo(monkeypatch, relogio):
    programas = [None, None, [_lido(MUNICIPAL)]]
    _fontes(monkeypatch, [[ESPECIAL]], programas)
    _ids()
    relogio[0] += feed._RELER_FALHA_S
    assert len(_ids()) == 1
    assert len(_ids()) == 1 and len(programas) == 1
    relogio[0] += feed._RELER_FALHA_S
    assert len(_ids()) == 2


def test_erro_na_releitura_nao_trava_a_proxima(monkeypatch, relogio):
    _fontes(monkeypatch, [[ESPECIAL]], [None])
    _ids()

    def _quebra(**k):
        raise RuntimeError("sintético")

    monkeypatch.setattr(feed, "fetch_transferegov_programas", _quebra)
    relogio[0] += feed._RELER_FALHA_S
    with pytest.raises(RuntimeError):
        _ids()
    assert not feed._releitura_lock.locked()
    assert len(_ids()) == 1  # e não tenta de novo antes da hora


def test_releitura_atrasada_nao_sobrescreve_recoleta(monkeypatch, relogio):
    _fontes(monkeypatch, [[ESPECIAL]], [None])
    _ids()

    def _recoleta_no_meio(**k):
        novas = {
            **feed._oportunidades_cache["partes"],
            "transferegov_programas": ("ok", [], "2026-12-26T00:00:00+00:00"),
        }
        feed._guardar(novas, [], relogio[0])
        return [_lido(MUNICIPAL)]

    monkeypatch.setattr(feed, "fetch_transferegov_programas", _recoleta_no_meio)
    relogio[0] += feed._RELER_FALHA_S
    assert len(_ids()) == 1


def test_falha_total_depois_do_dia_preserva_e_rele_cada_fonte(monkeypatch, relogio):
    _fontes(
        monkeypatch,
        [[ESPECIAL], None, None],
        [[_lido(MUNICIPAL)], None, [_lido(MUNICIPAL, id_programa=2)]],
    )
    antes = _ids()
    relogio[0] += feed._CACHE_TTL_S
    assert _ids() == antes
    assert feed.get_feed_status()["fontes"]["transferegov"]["status"] == "falha"
    relogio[0] += feed._RELER_FALHA_S
    depois = _ids()
    assert "OPP-TGOV-PROG-2" in depois and "OPP-TGOV-PROG-1" not in depois
    assert len(depois) == 2  # a especial continua guardada


def test_visitas_juntas_com_cache_frio_fazem_uma_coleta(monkeypatch):
    feed.reset_oportunidades_cache()
    coletas, todos = [], threading.Barrier(8, timeout=10)

    def _lenta():
        coletas.append(1)
        threading.Event().wait(0.2)
        return {"transferegov": ("ok", [], "2026-12-26T00:00:00+00:00")}

    monkeypatch.setattr(feed, "_coletar_partes", _lenta)

    def _visita(_):
        todos.wait()
        return feed.get_opportunities([{"id": "A"}])

    with ThreadPoolExecutor(8) as pool:
        respostas = list(pool.map(_visita, range(8)))
    assert coletas == [1]
    assert all([o["id"] for o in r] == ["A"] for r in respostas)


def test_base_vencida_continua_servindo_durante_a_coleta(monkeypatch, relogio):
    _fontes(monkeypatch, [[ESPECIAL]], [[_lido(MUNICIPAL)]])
    antes = _ids()
    relogio[0] += feed._CACHE_TTL_S
    assert feed._coleta_lock.acquire(blocking=False)  # outra visita está coletando
    try:
        assert _ids() == antes
    finally:
        feed._coleta_lock.release()


def test_base_vencida_nao_faz_ninguem_esperar(monkeypatch):
    """Quem chega logo depois do vencimento recebe a base anterior na hora."""
    feed.reset_oportunidades_cache()
    liberar, coletas = threading.Event(), []

    def _coleta(itens):
        return {"transferegov": ("ok", itens, "2026-12-26T00:00:00+00:00")}

    monkeypatch.setattr(feed, "_coletar_partes", lambda: _coleta([]))
    assert [o["id"] for o in feed.get_opportunities([{"id": "A"}])] == ["A"]

    def _lenta():
        coletas.append(1)
        assert liberar.wait(10)
        return _coleta([{"id": "B", "nome": "Nova"}])

    monkeypatch.setattr(feed, "_coletar_partes", _lenta)
    feed._oportunidades_cache["expires_at"] = 0.0
    try:
        for _ in range(5):  # nenhuma visita trava, e só uma coleta corre
            assert [o["id"] for o in feed.get_opportunities([{"id": "A"}])] == ["A"]
        assert coletas == [1]
    finally:
        liberar.set()
    assert feed._coleta_lock.acquire(timeout=10)  # espera a coleta terminar
    feed._coleta_lock.release()
    assert {o["id"] for o in feed.get_opportunities([{"id": "A"}])} == {"A", "B"}
    assert coletas == [1]


def test_recoleta_que_quebra_mantem_a_base_e_tenta_mais_tarde(monkeypatch, relogio):
    _fontes(monkeypatch, [[ESPECIAL]], [[_lido(MUNICIPAL)]])
    antes = _ids()

    def _quebra():
        raise RuntimeError("sintético")

    monkeypatch.setattr(feed, "_coletar_partes", _quebra)
    relogio[0] += feed._CACHE_TTL_S
    assert _ids() == antes
    assert feed._coleta_lock.acquire(timeout=10)
    feed._coleta_lock.release()
    assert feed._oportunidades_cache["expires_at"] == relogio[0] + feed._RELER_FALHA_S
    assert _ids() == antes


def test_coleta_que_quebra_solta_a_trava(monkeypatch):
    feed.reset_oportunidades_cache()

    def _quebra():
        raise RuntimeError("sintético")

    monkeypatch.setattr(feed, "_coletar_partes", _quebra)
    with pytest.raises(RuntimeError):
        feed.get_opportunities([])
    assert not feed._coleta_lock.locked()


def test_portal_da_transparencia_fora_do_ar_nao_vira_zero_itens(monkeypatch):
    monkeypatch.setenv("PORTAL_TRANSPARENCIA_API_KEY", "sintetica")
    monkeypatch.setattr(feed, "_request_json", lambda url, **k: None)
    assert feed.fetch_emendas_portal_transparencia() is None
    assert feed._coletar_fonte("portal_transparencia")[0] == "falha"
    # Uma consulta que responde já basta para a fonte valer.
    monkeypatch.setattr(
        feed, "_request_json", lambda url, **k: [{"x": 1}] if "pagina=1" in url and "ano=2026" in url else None
    )
    assert feed.fetch_emendas_portal_transparencia()
