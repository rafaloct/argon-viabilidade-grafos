"""Testes da ingestão live de oportunidades (Milestone M85).

Cobre:
- fetchers robustos a falha (rede, HTTP, payload inválido) -> None;
- extração de lista em payload nu ou envelope ({"dados"/"conteúdo"/...});
- Portal da Transparência sem chave -> status "sem_chave" (nunca quebra);
- DOE-TO sem URL configurada -> status "nao_configurado";
- normalização honesta: municipios_elegiveis vazio quando a fonte não traz
  município (nunca inventar abrangência estadual);
- merge com dedup por id e base estática como piso garantido;
- cache ~24h e reset; shape do get_feed_status.
"""

import pytest

from src import opportunities_feed as feed
from src.opportunities import OPPORTUNITIES_DATABASE as STATIC


@pytest.fixture(autouse=True)
def _limpa_cache_feed(monkeypatch):
    monkeypatch.delenv("PORTAL_TRANSPARENCIA_API_KEY", raising=False)
    monkeypatch.delenv("DOE_TO_FEED_URL", raising=False)
    feed.reset_oportunidades_cache()
    yield
    feed.reset_oportunidades_cache()


def _todas_fontes_falham(monkeypatch):
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)


# ---------------------------------------------------------------------------
# _extrair_lista — payload nu ou envelope
# ---------------------------------------------------------------------------

def test_extrair_lista_payload_nu():
    assert feed._extrair_lista([{"a": 1}]) == [{"a": 1}]


def test_extrair_lista_envelope_dados():
    payload = {"dados": [{"a": 1}, {"a": 2}], "pagina": 1}
    assert feed._extrair_lista(payload) == [{"a": 1}, {"a": 2}]


def test_extrair_lista_envelope_aninhado():
    payload = {"resultado": {"conteudo": [{"x": "y"}]}}
    assert feed._extrair_lista(payload) == [{"x": "y"}]


def test_extrair_lista_invalida():
    assert feed._extrair_lista({"erro": "boom"}) is None
    assert feed._extrair_lista("nao e json util") is None
    assert feed._extrair_lista([1, 2, 3]) is None


# ---------------------------------------------------------------------------
# Fallback — base estática é o piso garantido
# ---------------------------------------------------------------------------

def test_sem_rede_retorna_base_estatica(monkeypatch):
    _todas_fontes_falham(monkeypatch)
    base = feed.get_opportunities(STATIC)
    assert len(base) == len(STATIC)
    assert {o["id"] for o in base} == {o["id"] for o in STATIC}


def test_sem_rede_status_reportado(monkeypatch):
    _todas_fontes_falham(monkeypatch)
    feed.get_opportunities(STATIC)
    st = feed.get_feed_status()
    assert st["fonte"] == "snapshot"
    assert st["live"] == 0
    assert st["fontes"]["transferegov"]["status"] == "falha"
    assert st["fontes"]["portal_transparencia"]["status"] == "sem_chave"
    assert st["fontes"]["doe_to"]["status"] == "nao_configurado"


def test_pt_sem_chave_nem_tenta_http(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("não deveria fazer HTTP sem chave")

    monkeypatch.setattr(feed, "_request_json", _boom)
    assert feed.fetch_emendas_portal_transparencia() is None


def test_doe_sem_url_nem_tenta_http(monkeypatch):
    def _boom(*a, **k):
        raise AssertionError("não deveria fazer HTTP sem DOE_TO_FEED_URL")

    monkeypatch.setattr(feed, "_request_json", _boom)
    assert feed.fetch_doe_to() is None


# ---------------------------------------------------------------------------
# Normalização e merge
# ---------------------------------------------------------------------------

def test_merge_live_adiciona_item_normalizado(monkeypatch):
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: [
        {
            "id_plano_acao": 999,
            "nome_objeto": "Pavimentação de vias urbanas",
            "detalhamento_objeto": "Pavimentação de vias urbanas",
            "valor_investimento_plano_acao": 1000000.0,
            "valor_custeio_plano_acao": 234567.89,
            "situacao_plano_acao": "CIENTE",
            "ano_plano_acao": 2026,
            "nome_parlamentar_emenda_plano_acao": "Dep. Exemplo",
            "_beneficiario_nome": "MUNICIPIO DE PALMAS",
        }
    ])
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)

    base = feed.get_opportunities(STATIC)
    assert len(base) == len(STATIC) + 1
    live = [o for o in base if o["id"].startswith("OPP-TGOV-PA-")]
    assert len(live) == 1
    item = live[0]
    assert item["id"] == "OPP-TGOV-PA-999"
    assert item["cobertura"] == "live"
    assert item["fonte"].startswith("API Transferegov")
    assert item["municipios_elegiveis"] == ["Palmas"]
    assert item["valor_global"] == 1234567.89  # investimento + custeio
    assert item["prazo_submissao"] == "Exercício 2026"
    assert item["status"] == "CIENTE"
    assert item["dados_parciais"] is False

    st = feed.get_feed_status()
    assert st["fonte"] == "live+snapshot"
    assert st["live"] == 1
    assert st["fontes"]["transferegov"]["status"] == "ok"
    assert st["fontes"]["transferegov"]["itens"] == 1


def test_live_sem_municipio_nao_inventa_abrangencia(monkeypatch):
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: [
        {"titulo": "Programa sem localidade", "valor": 100.0}
    ])
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)

    base = feed.get_opportunities(STATIC)
    live = [o for o in base if o["cobertura"] == "live"]
    assert len(live) == 1
    assert live[0]["municipios_elegiveis"] == []
    assert live[0]["dados_parciais"] is True  # falta descricao


# ---------------------------------------------------------------------------
# Transferegov — API pública nova (api-publica) em 2 passos
# ---------------------------------------------------------------------------

def _payload_paginado(data, total_pages=1):
    return {
        "data": data,
        "total_pages": total_pages,
        "total_items": len(data),
        "page_number": 1,
        "page_size": 200,
    }


def test_fetch_transferegov_api_publica_dois_passos(monkeypatch):
    """beneficiarios TO -> planos por id_beneficiario (api-publica migrada)."""
    chamadas = []

    def fake(url, **k):
        chamadas.append(url)
        if "beneficiarios-especiais" in url:
            return _payload_paginado([
                {"id_beneficiario": 1, "nome_beneficiario": "MUNICIPIO DE PALMAS"},
                {"id_beneficiario": 2, "nome_beneficiario": "MUNICIPIO DE TALISMA"},
                {"id_beneficiario": 3, "nome_beneficiario": "GOVERNO DO ESTADO DO TOCANTINS"},
            ])
        if "id_beneficiario=1" in url:
            return _payload_paginado([{"id_plano_acao": 11, "valor_investimento_plano_acao": 10.0}])
        if "id_beneficiario=2" in url:
            return _payload_paginado([{"id_plano_acao": 22, "valor_investimento_plano_acao": 20.0}])
        if "id_beneficiario=3" in url:
            return _payload_paginado([])
        return None

    monkeypatch.setattr(feed, "_request_json", fake)
    itens = feed.fetch_transferegov()
    assert len(itens) == 2
    nomes = {i["_beneficiario_nome"] for i in itens}
    assert nomes == {"MUNICIPIO DE PALMAS", "MUNICIPIO DE TALISMA"}
    assert any("beneficiarios-especiais" in u for u in chamadas)
    assert any("planos-acao-especiais" in u and "id_beneficiario=1" in u for u in chamadas)


def test_fetch_transferegov_falha_beneficiarios_retorna_none(monkeypatch):
    monkeypatch.setattr(feed, "_request_json", lambda url, **k: None)
    assert feed.fetch_transferegov() is None


def test_fetch_transferegov_todos_planos_falham_retorna_none(monkeypatch):
    def fake(url, **k):
        if "beneficiarios-especiais" in url:
            return _payload_paginado([
                {"id_beneficiario": 1, "nome_beneficiario": "MUNICIPIO DE PALMAS"},
            ])
        return None

    monkeypatch.setattr(feed, "_request_json", fake)
    assert feed.fetch_transferegov() is None


def test_normalizar_transferegov_municipio_canonico():
    """'MUNICIPIO DE TALISMA' vira o nome canônico 'Talismã' (com acento)."""
    rec = feed._normalizar_transferegov({
        "id_plano_acao": 5,
        "nome_objeto": "Equipamentos",
        "detalhamento_objeto": "Aquisição",
        "valor_investimento_plano_acao": 10.0,
        "_beneficiario_nome": "MUNICIPIO DE TALISMA",
    })
    assert rec["municipios_elegiveis"] == ["Talismã"]


def test_normalizar_transferegov_beneficiario_nao_municipal_sem_abrangencia():
    """Entes não municipais (governo estadual etc.) não viram município."""
    rec = feed._normalizar_transferegov({
        "id_plano_acao": 6,
        "nome_objeto": "Programa estadual",
        "detalhamento_objeto": "x",
        "valor_investimento_plano_acao": 10.0,
        "_beneficiario_nome": "GOVERNO DO ESTADO DO TOCANTINS",
    })
    assert rec["municipios_elegiveis"] == []


def test_normalizar_transferegov_link_portal_funcional():
    """Link oficial não pode ser o domínio morto www.transferegov.sistema.gov.br."""
    rec = feed._normalizar_transferegov({
        "id_plano_acao": 7,
        "nome_objeto": "Equipamentos",
        "valor_investimento_plano_acao": 10.0,
    })
    assert "transferegov" in rec["link_oficial"]
    assert "www.transferegov.sistema.gov.br" not in rec["link_oficial"]
    assert "plano-acao" in rec["link_oficial"]


def test_normalizar_transferegov_detalhes_com_datas():
    """Bloco detalhes carrega datas e identificadores do plano de ação."""
    rec = feed._normalizar_transferegov({
        "id_plano_acao": 8,
        "codigo_plano_acao": "0903-000008",
        "nome_objeto": "Reforma de escola",
        "detalhamento_objeto": "Reforma da escola municipal",
        "valor_investimento_plano_acao": 80000.0,
        "valor_custeio_plano_acao": 30000.0,
        "situacao_plano_acao": "CIENTE",
        "ano_plano_acao": 2025,
        "data_aceite_plano_acao": "2025-03-10",
        "nome_parlamentar_emenda_plano_acao": "Dep. Exemplo",
        "numero_emenda_parlamentar_plano_acao": 202527070006,
        "categoria_despesa_plano_acao": "CUSTEIO E INVESTIMENTO",
        "codigo_descricao_areas_politicas_publicas_plano_acao": "06-Educação",
        "nome_banco_plano_acao": "Banco do Brasil",
        "motivo_impedimento_plano_acao": None,
        "_beneficiario_nome": "MUNICIPIO DE PALMAS",
    })
    det = rec["detalhes"]
    assert det["codigo_plano_acao"] == "0903-000008"
    assert det["exercicio"] == 2025
    assert det["data_aceite"] == "2025-03-10"
    assert det["parlamentar"] == "Dep. Exemplo"
    assert det["numero_emenda"] == 202527070006
    assert det["categoria_despesa"] == "CUSTEIO E INVESTIMENTO"
    assert det["areas_politicas"] == "06-Educação"
    assert det["valor_investimento"] == 80000.0
    assert det["valor_custeio"] == 30000.0
    assert det["banco"] == "Banco do Brasil"
    assert det["beneficiario"] == "Palmas"
    assert "motivo_impedimento" not in det


def test_normalizar_transferegov_detalhes_omite_campos_vazios():
    """Detalhes nunca carrega chaves com valor None/vazio."""
    rec = feed._normalizar_transferegov({
        "id_plano_acao": 9,
        "valor_investimento_plano_acao": 10.0,
        "data_aceite_plano_acao": None,
        "nome_banco_plano_acao": "",
    })
    det = rec.get("detalhes", {})
    assert det == {"valor_investimento": 10.0}
    assert all(v not in (None, "", [], {}) for v in det.values())


def test_emenda_portal_transparencia_normalizada(monkeypatch):
    monkeypatch.setenv("PORTAL_TRANSPARENCIA_API_KEY", "k-teste")
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: [
        {
            "codigoEmenda": "2026 1234 5678",
            "autor": "Sen. Fulano",
            "localidadeDoGasto": "Gurupi",
            "valorEmpenhado": 2500000.0,
            "funcao": "Agricultura",
        }
    ])

    base = feed.get_opportunities(STATIC)
    live = [o for o in base if o["id"].startswith("OPP-EMENDA-")]
    assert len(live) == 1
    e = live[0]
    assert "Fulano" in e["titulo"]
    assert e["valor_global"] == 2500000.0
    assert e["municipios_elegiveis"] == ["Gurupi"]
    assert e["categoria"] == "Emenda Parlamentar Federal"


def test_merge_dedup_por_id():
    static = [{"id": "OPP-X", "titulo": "rico", "descricao": "completo"}]
    live = [
        {"id": "OPP-X", "titulo": "rascunho", "dados_parciais": True},
        {"id": "OPP-Y", "titulo": "novo", "dados_parciais": True},
    ]
    merged = feed._merge_opportunities(static, live)
    ids = [o["id"] for o in merged]
    assert ids.count("OPP-X") == 1
    x = next(o for o in merged if o["id"] == "OPP-X")
    assert x["titulo"] == "rico"  # estático (mais rico) prevalece
    assert "OPP-Y" in ids


def test_merge_nao_muta_base_estatica():
    static = [{"id": "OPP-X", "titulo": "a"}]
    feed._merge_opportunities(static, [{"id": "OPP-Y", "titulo": "b"}])
    assert static == [{"id": "OPP-X", "titulo": "a"}]


def test_cache_reusa_fetch_e_reset_forca_novo(monkeypatch):
    chamadas = {"n": 0}

    def _fetch(**k):
        chamadas["n"] += 1
        return [{"titulo": "t", "descricao": "d", "valor": 1.0}]

    monkeypatch.setattr(feed, "fetch_transferegov", _fetch)
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)

    feed.get_opportunities(STATIC)
    feed.get_opportunities(STATIC)
    assert chamadas["n"] == 1
    feed.reset_oportunidades_cache()
    feed.get_opportunities(STATIC)
    assert chamadas["n"] == 2


def test_get_feed_status_shape(monkeypatch):
    _todas_fontes_falham(monkeypatch)
    st = feed.get_feed_status()
    assert set(st["fontes"]) == {"transferegov", "portal_transparencia", "doe_to"}
    for fonte in st["fontes"].values():
        assert "status" in fonte and "itens" in fonte
    assert "fonte" in st and "live" in st


# ---------------------------------------------------------------------------
# Endpoints — status, refresh e piso estático offline
# ---------------------------------------------------------------------------

from fastapi.testclient import TestClient  # noqa: E402

from src.api import app  # noqa: E402
from src import opportunities  # noqa: E402


def test_endpoint_opportunities_offline_retorna_snapshot(monkeypatch):
    _todas_fontes_falham(monkeypatch)
    client = TestClient(app)
    resp = client.get("/territorial/opportunities")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == len(STATIC)
    assert data["feed"]["fonte"] == "snapshot"
    assert data["feed"]["fontes"]["transferegov"]["status"] == "falha"


def test_endpoint_opportunities_status(monkeypatch):
    _todas_fontes_falham(monkeypatch)
    client = TestClient(app)
    resp = client.get("/territorial/opportunities/status")
    assert resp.status_code == 200
    data = resp.json()
    assert set(data["fontes"]) == {"transferegov", "portal_transparencia", "doe_to"}
    assert data["fonte"] == "snapshot"


def test_endpoint_opportunities_refresh(monkeypatch):
    _todas_fontes_falham(monkeypatch)
    client = TestClient(app)
    resp = client.post("/territorial/opportunities/refresh")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == len(STATIC)
    assert "fontes" in data
    chamadas = {"n": 0}

    def _fetch(**k):
        chamadas["n"] += 1
        return [{"titulo": "live", "descricao": "d", "valor": 1.0}]

    monkeypatch.setattr(feed, "fetch_transferegov", _fetch)
    resp = client.post("/territorial/opportunities/refresh")
    assert resp.status_code == 200
    assert chamadas["n"] == 1
    assert resp.json()["feed"]["fonte"] == "live+snapshot"


def test_perfil_municipio_nao_casa_live_sem_municipio(monkeypatch):
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: [
        {"titulo": "Programa sem localidade", "descricao": "x", "valor": 1.0}
    ])
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)

    opps = opportunities.get_opportunities_for_municipality("Palmas")
    assert all(o.get("cobertura") != "live" for o in opps)


def test_perfil_municipio_casa_live_com_municipio(monkeypatch):
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: [
        {"titulo": "Obra Gurupi", "descricao": "d", "valor": 2.0, "municipio": "Gurupi"}
    ])
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)

    opps = opportunities.get_opportunities_for_municipality("Gurupi")
    assert any(o.get("cobertura") == "live" for o in opps)
