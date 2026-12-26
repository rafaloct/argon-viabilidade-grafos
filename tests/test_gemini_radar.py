"""F12/F13 — dedup semântico de emendas e filtros/busca do Radar.

F12: ``_merge_opportunities`` funde a mesma emenda vinda de fontes
distintas pela chave (ano, numero_emenda, autor) normalizada, mantendo o
registro mais rico; id de emenda carrega codigoEmenda (ou hash
autor+localidade) p/ não colidir; status por fonte conta pós-dedup;
contrapartida ausente é ``None``, não 0.0 fabricado.

F13: busca/categoria sem acento (NFD+casefold); estadual ("Todos os 139")
casa busca por município; município por igualdade canonicalizada
(Almas != Palmas, vazio = []); região por igualdade exata normalizada
(Norte != Meio Norte), derivada do município quando o item não declara.
"""

import pytest

from src import opportunities, opportunities_feed as feed


@pytest.fixture(autouse=True)
def _limpa_cache_feed(monkeypatch):
    monkeypatch.delenv("PORTAL_TRANSPARENCIA_API_KEY", raising=False)
    monkeypatch.delenv("chave-api-dados", raising=False)
    monkeypatch.delenv("DOE_TO_FEED_URL", raising=False)
    feed.reset_oportunidades_cache()
    yield
    feed.reset_oportunidades_cache()


def _emenda_raw(**kw):
    base = {
        "codigoEmenda": "20268100010",
        "ano": 2026,
        "tipoEmenda": "Emenda de Bancada",
        "autor": "BANCADA DO TOCANTINS",
        "numeroEmenda": "0010",
        "localidadeDoGasto": "GURUPI - TO",
        "funcao": "Urbanismo",
        "valorEmpenhado": "3.000.000,00",
        "valorLiquidado": "1.000.000,00",
        "valorPago": "500.000,00",
    }
    base.update(kw)
    return base


# ---------------------------------------------------------------------------
# F12 — dedup semântico
# ---------------------------------------------------------------------------

def test_merge_dedup_semantico_entre_fontes_mantem_mais_rico():
    portal = feed._normalizar_emenda(_emenda_raw())
    tgov = feed._normalizar_transferegov({
        "id_plano_acao": 42,
        "ano_plano_acao": 2026,
        "numero_emenda_parlamentar_plano_acao": "10",  # sem zeros à esquerda
        "nome_parlamentar_emenda_plano_acao": "Bancada do Tocantins",
        "nome_objeto": "Plano de ação",
    })
    assert portal["id"] != tgov["id"]
    merged = feed._merge_opportunities([], [tgov, portal])
    assert len(merged) == 1
    # Portal é mais rico (detalhes de valores/localidade) e prevalece.
    assert merged[0]["id"] == portal["id"]
    assert merged[0]["valor_global"] == 3000000.0


def test_merge_semantico_autor_diferente_nao_funde():
    a = feed._normalizar_emenda(_emenda_raw())
    b = feed._normalizar_emenda(_emenda_raw(
        codigoEmenda="20261230010", autor="OUTRO AUTOR"))
    assert len(feed._merge_opportunities([], [a, b])) == 2


def test_merge_sem_chave_semantica_completa_nao_funde():
    # Sem autor em detalhes não há chave: mesmo número/ano não funde.
    a = {"id": "OPP-A", "titulo": "a",
         "detalhes": {"numero_emenda": "0010", "exercicio": 2026}}
    b = {"id": "OPP-B", "titulo": "b",
         "detalhes": {"numero_emenda": "10", "exercicio": 2026}}
    assert len(feed._merge_opportunities([], [a, b])) == 2


def test_merge_colisao_id_fica_mais_rico():
    static = [{"id": "OPP-X", "titulo": "rascunho"}]
    live = [{"id": "OPP-X", "titulo": "completo", "descricao": "d",
             "valor_global": 10.0, "fonte": "f"}]
    merged = feed._merge_opportunities(static, live)
    assert len(merged) == 1
    assert merged[0]["titulo"] == "completo"


def test_id_emenda_inclui_codigo_e_nao_colide():
    a = feed._normalizar_emenda(_emenda_raw())
    b = feed._normalizar_emenda(_emenda_raw(
        codigoEmenda="20269990010", autor="OUTRO AUTOR",
        localidadeDoGasto="PALMAS - TO"))
    assert "20268100010" in a["id"]
    assert a["id"] != b["id"]


def test_id_emenda_sem_codigo_usa_hash_autor_localidade():
    a = feed._normalizar_emenda(_emenda_raw(codigoEmenda=""))
    b = feed._normalizar_emenda(_emenda_raw(
        codigoEmenda="", autor="OUTRO AUTOR"))
    c = feed._normalizar_emenda(_emenda_raw(
        codigoEmenda="", localidadeDoGasto="PALMAS - TO"))
    assert len({a["id"], b["id"], c["id"]}) == 3


def test_status_fonte_conta_pos_dedup_e_pos_recorte(monkeypatch):
    monkeypatch.setenv("PORTAL_TRANSPARENCIA_API_KEY", "k-teste")
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: [
        _emenda_raw(),
        _emenda_raw(codigoEmenda="20268100011"),       # mesma chave semântica
        _emenda_raw(codigoEmenda="20268100012",
                    localidadeDoGasto="SÃO PAULO (UF)"),  # fora do recorte
    ])
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: [{
        "id_plano_acao": 42,
        "ano_plano_acao": 2026,
        "numero_emenda_parlamentar_plano_acao": "0010",
        "nome_parlamentar_emenda_plano_acao": "BANCADA DO TOCANTINS",
        "nome_objeto": "Plano de ação",
    }])
    monkeypatch.setattr(feed, "fetch_transferegov_programas", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)

    base = feed.get_opportunities([])
    st = feed.get_feed_status()
    # 3 brutos no portal + 1 no tgov -> 1 sobrevivente (o mais rico).
    assert len(base) == 1
    assert st["live"] == 1
    assert st["fontes"]["portal_transparencia"]["itens"] == 1
    assert st["fontes"]["transferegov"]["itens"] == 0
    assert "_fonte_origem" not in base[0]


def test_contrapartida_ausente_null_explicita_preservada():
    assert feed._normalizar_emenda(_emenda_raw())["contrapartida_minima_pct"] is None
    com = feed._normalizar_transferegov(
        {"id_plano_acao": 1, "contrapartida": 5})
    assert com["contrapartida_minima_pct"] == 5.0
    zero = feed._normalizar_transferegov(
        {"id_plano_acao": 2, "contrapartida": 0})
    assert zero["contrapartida_minima_pct"] == 0.0


# ---------------------------------------------------------------------------
# F13 — filtro/busca
# ---------------------------------------------------------------------------

def _opp(id_, **kw):
    base = {
        "id": id_, "categoria": "Transferência Especial (Transferegov)",
        "fonte": "Fonte", "orgao_concessor": "Órgão",
        "titulo": f"Oportunidade {id_}", "descricao": "Descrição",
        "municipios_elegiveis": [], "regioes": [],
        "valor_global": 1.0, "contrapartida_minima_pct": None,
        "prazo_submissao": "2026", "status": "Aberto",
        "link_oficial": "https://exemplo.invalid", "vocacao_tags": [],
    }
    base.update(kw)
    return base


@pytest.fixture()
def base_sintetica(monkeypatch):
    base = [
        _opp("PALMAS", municipios_elegiveis=["Palmas"], regioes=["Central"],
             titulo="Agroindústria na capital"),
        _opp("ALMAS", municipios_elegiveis=["Almas"], regioes=["Sudeste"]),
        _opp("ESTADUAL", municipios_elegiveis=["Todos os 139 municípios do Tocantins"],
             regioes=["Central", "Sul"]),
        _opp("MEIO-NORTE", municipios_elegiveis=["Colinas do Tocantins"],
             regioes=["Meio Norte"]),
        _opp("GURUPI-LIVE", municipios_elegiveis=["Gurupi"], regioes=[]),
        _opp("EMENDA-ESTADUAL", municipios_elegiveis=[], regioes=[],
             detalhes={"escopo": "estadual"}),
    ]
    monkeypatch.setattr(opportunities, "_base_efetiva", lambda: list(base))
    return base


def _ids(items):
    return {o["id"] for o in items}


def test_categoria_e_busca_sem_acento(base_sintetica):
    assert len(opportunities.list_opportunities(
        categoria="transferencia especial")) == 6
    assert _ids(opportunities.list_opportunities(search="agroindustria")) == {"PALMAS"}
    assert _ids(opportunities.list_opportunities(search="AGROINDÚSTRIA")) == {"PALMAS"}


def test_busca_por_municipio_casa_estadual_e_nao_confunde_almas(base_sintetica):
    achados = _ids(opportunities.list_opportunities(search="almas"))
    assert "ALMAS" in achados
    assert "ESTADUAL" in achados and "EMENDA-ESTADUAL" in achados
    assert "PALMAS" not in achados  # "almas" não é substring de município


def test_get_for_municipality_igualdade_canonicalizada(base_sintetica):
    almas = _ids(opportunities.get_opportunities_for_municipality("ALMAS"))
    assert almas == {"ALMAS", "ESTADUAL", "EMENDA-ESTADUAL"}
    palmas = _ids(opportunities.get_opportunities_for_municipality("palmas"))
    assert "PALMAS" in palmas and "ALMAS" not in palmas
    # Parcial não casa município específico (só estaduais).
    parcial = _ids(opportunities.get_opportunities_for_municipality("Palma"))
    assert parcial == {"ESTADUAL", "EMENDA-ESTADUAL"}


def test_get_for_municipality_vazio_retorna_vazio(base_sintetica):
    assert opportunities.get_opportunities_for_municipality("") == []
    assert opportunities.get_opportunities_for_municipality("   ") == []


def test_regiao_exata_norte_nao_casa_meio_norte(base_sintetica):
    norte = _ids(opportunities.list_opportunities(regiao="Norte"))
    assert "MEIO-NORTE" not in norte
    assert {"ESTADUAL", "EMENDA-ESTADUAL"} <= norte  # estadual vale p/ região
    meio = _ids(opportunities.list_opportunities(regiao="meio norte"))
    assert "MEIO-NORTE" in meio


def test_regiao_derivada_do_municipio_quando_item_live(base_sintetica):
    # Gurupi (Sul) sem regioes declaradas: deriva do mapa territorial.
    sul = _ids(opportunities.list_opportunities(regiao="Sul"))
    assert "GURUPI-LIVE" in sul
    # Região desconhecida não casa nem estadual.
    assert opportunities.list_opportunities(regiao="Região Inexistente") == []
