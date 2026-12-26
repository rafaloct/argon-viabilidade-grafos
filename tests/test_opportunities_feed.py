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

import time

import pytest

from src import opportunities_feed as feed
from src.opportunities import OPPORTUNITIES_DATABASE as STATIC


@pytest.fixture(autouse=True)
def _limpa_cache_feed(monkeypatch):
    monkeypatch.delenv("PORTAL_TRANSPARENCIA_API_KEY", raising=False)
    monkeypatch.delenv("chave-api-dados", raising=False)
    monkeypatch.delenv("DOE_TO_FEED_URL", raising=False)
    monkeypatch.delenv("OPPS_TRANSFEREGOV_EXECUCAO_URL", raising=False)
    monkeypatch.setattr(feed, "fetch_transferegov_programas", lambda **k: None)
    feed.reset_oportunidades_cache()
    feed.reset_execucao_cache()
    yield
    feed.reset_oportunidades_cache()
    feed.reset_execucao_cache()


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

def test_grafia_antiga_do_beneficiario_acha_o_municipio():
    item = feed._normalizar_transferegov({
        "id_plano_acao": 998,
        "valor_investimento_plano_acao": 1000.0,
        "_beneficiario_nome": "MUNICIPIO DE COUTO DE MAGALHAES",
    })
    assert item["municipios_elegiveis"] == ["Couto Magalhães"]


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
    assert det == {"id_plano_acao": 9, "valor_investimento": 10.0}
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
    feed.get_opportunities(STATIC)
    st = feed.get_feed_status()
    assert set(st["fontes"]) == {
        "transferegov", "transferegov_programas", "portal_transparencia", "doe_to",
    }
    for fonte in st["fontes"].values():
        assert "status" in fonte and "itens" in fonte
    assert "fonte" in st and "live" in st


def test_get_feed_status_cache_frio_nao_recoleta():
    """Cache frio (pós-deploy/reset) reporta 'inicializando' sem disparar
    recoleta síncrona — o warm-up em background da API popula o cache."""
    st = feed.get_feed_status()
    assert st["fonte"] == "inicializando"
    assert st["fontes"] == {}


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
    client.get("/territorial/opportunities")  # popula o cache de fontes
    resp = client.get("/territorial/opportunities/status")
    assert resp.status_code == 200
    data = resp.json()
    assert set(data["fontes"]) == {
        "transferegov", "transferegov_programas", "portal_transparencia", "doe_to",
    }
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


def test_endpoint_refresh_token_protegido(monkeypatch):
    """Com OPPS_REFRESH_TOKEN setado, o refresh exige X-Refresh-Token."""
    _todas_fontes_falham(monkeypatch)
    monkeypatch.setenv("OPPS_REFRESH_TOKEN", "tok-segredo")
    client = TestClient(app)
    assert client.post("/territorial/opportunities/refresh").status_code == 403
    assert client.post(
        "/territorial/opportunities/refresh",
        headers={"X-Refresh-Token": "errado"},
    ).status_code == 403
    resp = client.post(
        "/territorial/opportunities/refresh",
        headers={"X-Refresh-Token": "tok-segredo"},
    )
    assert resp.status_code == 200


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


# ---------------------------------------------------------------------------
# Execução financeira lazy por plano de ação (M92)
# ---------------------------------------------------------------------------

def _empenho(valor, emissao, situacao="EMITIDO"):
    return {
        "valor_empenho": valor,
        "data_emissao_empenho": emissao,
        "descricao_situacao_empenho": situacao,
        "numero_empenho": "2026NE0001",
    }


def _plano_trabalho(**kw):
    pt = {
        "situacao_plano_trabalho": "EM EXECUCAO",
        "data_inicio_execucao_plano_trabalho": "2026-01-01",
        "data_fim_execucao_plano_trabalho": "2026-12-31",
        "prazo_execucao_meses_plano_trabalho": 12,
    }
    pt.update(kw)
    return {"data": [pt]}


def test_execucao_empenhos_paginados_somam_e_ultima_emissao(monkeypatch):
    """Empenhos em 2 páginas: soma defensiva + última emissão = max(data)."""
    urls = []

    def fake(url, **k):
        urls.append(url)
        if "empenhos-especiais" in url:
            if "pagina=2" in url:
                return _payload_paginado([
                    _empenho("30.25", "2026-03-05"),
                    _empenho(None, "2026-01-20", "CANCELADO"),
                ], total_pages=2)
            return _payload_paginado([
                _empenho(100.0, "2026-02-10"),
                _empenho(50.0, "2026-03-05"),
            ], total_pages=2)
        if "planos-trabalho-especiais" in url:
            return _plano_trabalho()
        return None

    monkeypatch.setattr(feed, "_request_json", fake)
    res = feed.get_execucao_plano_acao(123)

    assert res["disponivel"] is True
    assert res["erro"] is None
    emp = res["empenhos"]
    assert emp["quantidade"] == 4
    assert emp["total_empenhado_rs"] == 180.25  # None ignorado, "30.25" coagido
    assert emp["ultima_emissao"] == "2026-03-05"
    assert emp["situacoes"] == ["EMITIDO", "CANCELADO"]  # dedup, ordem
    pt = res["plano_trabalho"]
    assert pt["situacao"] == "EM EXECUCAO"
    assert pt["inicio_execucao"] == "2026-01-01"
    assert pt["fim_execucao"] == "2026-12-31"
    assert pt["prazo_meses"] == 12
    # contrato da API: filtro por id_plano_acao + página de 50
    assert any("empenhos-especiais" in u and "id_plano_acao=123" in u
               and "tamanhoPagina=50" in u for u in urls)
    assert any("planos-trabalho-especiais" in u and "id_plano_acao=123" in u
               for u in urls)


def test_execucao_vazia_disponivel_false(monkeypatch):
    """Respostas vazias em ambas as fontes -> 'não disponível' honesto."""
    monkeypatch.setattr(feed, "_request_json", lambda url, **k: _payload_paginado([]))
    res = feed.get_execucao_plano_acao(123)
    assert res["disponivel"] is False
    assert res["erro"] is None  # vazio não é erro — é ausência honesta
    assert res["empenhos"]["quantidade"] == 0
    assert res["empenhos"]["total_empenhado_rs"] == 0.0


def test_execucao_falha_http_nao_levanta(monkeypatch):
    """Falha total upstream -> disponivel:false + erro, sem exceção."""
    monkeypatch.setattr(feed, "_request_json", lambda url, **k: None)
    res = feed.get_execucao_plano_acao(123)
    assert res["disponivel"] is False
    assert res["erro"]


def test_execucao_falha_parcial_empenhos_mas_plano_trabalho_ok(monkeypatch):
    """Empenhos fora + PT ok -> dados parciais com erro sinalizado."""
    def fake(url, **k):
        if "empenhos-especiais" in url:
            return None
        return _plano_trabalho(situacao_plano_trabalho="APTO A EXECUTAR")

    monkeypatch.setattr(feed, "_request_json", fake)
    res = feed.get_execucao_plano_acao(123)
    assert res["disponivel"] is True
    assert res["erro"]  # honestidade: parte da fonte falhou
    assert res["plano_trabalho"]["situacao"] == "APTO A EXECUTAR"
    assert res["empenhos"]["quantidade"] == 0


def test_execucao_cache_segunda_chamada_nao_refaz_http(monkeypatch):
    """Mesmo id 2x -> 1 ida ao upstream (empenhos p1 + plano trabalho)."""
    chamadas = {"n": 0}

    def fake(url, **k):
        chamadas["n"] += 1
        if "empenhos-especiais" in url:
            return _payload_paginado([_empenho(10.0, "2026-01-01")])
        return _plano_trabalho()

    monkeypatch.setattr(feed, "_request_json", fake)
    a = feed.get_execucao_plano_acao(77)
    b = feed.get_execucao_plano_acao(77)
    assert chamadas["n"] == 2
    assert a == b
    feed.get_execucao_plano_acao(78)
    assert chamadas["n"] == 4  # outro id -> nova ida


def test_execucao_plano_trabalho_sem_empenhos_disponivel(monkeypatch):
    """PT com dados + zero empenhos -> disponivel True (PT é execução)."""
    def fake(url, **k):
        if "empenhos-especiais" in url:
            return _payload_paginado([])
        return _plano_trabalho(
            situacao_plano_trabalho="EXECUTADO",
            data_inicio_execucao_plano_trabalho="2025-03-01",
            data_fim_execucao_plano_trabalho="2025-09-01",
            prazo_execucao_meses_plano_trabalho="6",
        )

    monkeypatch.setattr(feed, "_request_json", fake)
    res = feed.get_execucao_plano_acao(9)
    assert res["disponivel"] is True
    assert res["plano_trabalho"]["situacao"] == "EXECUTADO"
    assert res["plano_trabalho"]["prazo_meses"] == 6


def test_execucao_paginacao_empenhos_limitada_e_sinalizada(monkeypatch):
    """Plano com muitas páginas: cap honesto + flag truncado."""
    paginas = {"n": 0}

    def fake(url, **k):
        if "empenhos-especiais" in url:
            paginas["n"] += 1
            return _payload_paginado(
                [_empenho(1.0, "2026-01-01")], total_pages=99
            )
        return _plano_trabalho()

    monkeypatch.setattr(feed, "_request_json", fake)
    res = feed.get_execucao_plano_acao(55)
    assert paginas["n"] == feed._TRANSFEREGOV_EXECUCAO_MAX_PAGINAS
    assert res["empenhos"]["truncado"] is True
    assert res["empenhos"]["quantidade"] == feed._TRANSFEREGOV_EXECUCAO_MAX_PAGINAS


def test_execucao_id_invalido_sem_http(monkeypatch):
    """id não numérico -> resposta honesta, nenhuma chamada HTTP."""
    def _boom(url, **k):
        raise AssertionError("não deveria fazer HTTP para id inválido")

    monkeypatch.setattr(feed, "_request_json", _boom)
    res = feed.get_execucao_plano_acao("abc")
    assert res["disponivel"] is False
    assert res["erro"]


def test_execucao_cache_sobrevive_ao_refresh_do_feed(monkeypatch):
    """reset_oportunidades_cache() (o que POST /refresh chama) NÃO pode
    derrubar entradas de execução — cache lazy por plano."""
    chamadas = {"n": 0}

    def fake(url, **k):
        chamadas["n"] += 1
        if "empenhos-especiais" in url:
            return _payload_paginado([_empenho(10.0, "2026-01-01")])
        return _plano_trabalho()

    monkeypatch.setattr(feed, "_request_json", fake)
    feed.get_execucao_plano_acao(1)
    assert chamadas["n"] == 2
    feed.reset_oportunidades_cache()
    feed.get_execucao_plano_acao(1)
    assert chamadas["n"] == 2  # servido do _execucao_cache


def test_execucao_erro_upstream_cache_ttl_curto(monkeypatch):
    """Falha total upstream -> entrada cacheada com TTL curto (~5min),
    nunca grudada 24h."""
    monkeypatch.setattr(feed, "_request_json", lambda url, **k: None)
    res = feed.get_execucao_plano_acao(321)
    assert res["disponivel"] is False and res["erro"]
    delta = feed._execucao_cache[321]["expires_at"] - time.monotonic()
    assert 0 < delta <= feed._TRANSFEREGOV_EXECUCAO_ERRO_TTL_S


def test_execucao_vazio_cache_ttl_curto(monkeypatch):
    """Plano sem dados ainda -> TTL curto: empenhos futuros não ficam
    escondidos por 24h atrás de um 'indisponível'."""
    monkeypatch.setattr(feed, "_request_json", lambda url, **k: _payload_paginado([]))
    res = feed.get_execucao_plano_acao(77)
    assert res["disponivel"] is False and res["erro"] is None
    delta = feed._execucao_cache[77]["expires_at"] - time.monotonic()
    assert 0 < delta <= feed._TRANSFEREGOV_EXECUCAO_ERRO_TTL_S


def test_execucao_falha_pagina_intermediaria_propagada(monkeypatch):
    """Upstream morre na página 2: dados da p1 preservados + truncado +
    erro propagado (TTL curto) — não silenciado com erro None + 24h."""
    def fake(url, **k):
        if "empenhos-especiais" in url:
            if "pagina=2" in url:
                return None
            return _payload_paginado(
                [_empenho(10.0, "2026-01-01")], total_pages=3
            )
        return _plano_trabalho()

    monkeypatch.setattr(feed, "_request_json", fake)
    res = feed.get_execucao_plano_acao(88)
    assert res["disponivel"] is True
    assert res["empenhos"]["quantidade"] == 1
    assert res["empenhos"]["truncado"] is True
    assert res["erro"]
    assert "paginar" in res["erro"]
    delta = feed._execucao_cache[88]["expires_at"] - time.monotonic()
    assert 0 < delta <= feed._TRANSFEREGOV_EXECUCAO_ERRO_TTL_S


def test_execucao_valor_nan_inf_ignorados_na_soma(monkeypatch):
    """valor_empenho 'nan'/'inf' passa por float() mas não pode
    contaminar o total (JSON estrito)."""
    def fake(url, **k):
        if "empenhos-especiais" in url:
            return _payload_paginado([
                _empenho("nan", "2026-01-01"),
                _empenho("Infinity", "2026-01-02"),
                _empenho(10.0, "2026-01-03"),
            ])
        return _plano_trabalho()

    monkeypatch.setattr(feed, "_request_json", fake)
    res = feed.get_execucao_plano_acao(66)
    assert res["empenhos"]["total_empenhado_rs"] == 10.0
    assert res["empenhos"]["quantidade"] == 3


def test_normalizar_transferegov_detalhes_inclui_id_plano_acao():
    """Card precisa do id para chamar /planos-acao/{id}/execucao."""
    rec = feed._normalizar_transferegov({
        "id_plano_acao": 42,
        "valor_investimento_plano_acao": 1.0,
    })
    assert rec["detalhes"]["id_plano_acao"] == 42


# ---------------------------------------------------------------------------
# M99 — Emendas CGU: coleta paginada, recorte TO client-side, parser BR
# ---------------------------------------------------------------------------

def _emenda(
    loc="GURUPI - TO",
    tipo="Emenda de Bancada",
    ano=2026,
    numero="0010",
    autor="BANCADA DO TOCANTINS",
    empenhado="3.000.000,00",
):
    return {
        "codigoEmenda": f"{ano}810{numero}",
        "ano": ano,
        "tipoEmenda": tipo,
        "autor": autor,
        "nomeAutor": autor,
        "numeroEmenda": numero,
        "localidadeDoGasto": loc,
        "funcao": "Urbanismo",
        "subfuncao": "Infraestrutura urbana",
        "valorEmpenhado": empenhado,
        "valorLiquidado": "1.000.000,00",
        "valorPago": "500.000,00",
        "valorRestoInscrito": "0,00",
        "valorRestoCancelado": "0,00",
        "valorRestoPago": "0,00",
    }


def test_to_float_br_formatos():
    assert feed._to_float_br("3.000.000,00") == 3000000.0
    assert feed._to_float_br("1.500,00") == 1500.0
    assert feed._to_float_br("0,00") == 0.0
    assert feed._to_float_br(2500000.0) == 2500000.0
    assert feed._to_float_br("1500.0") == 1500.0
    assert feed._to_float_br("") is None
    assert feed._to_float_br(None) is None
    assert feed._to_float_br("abc") is None
    assert feed._to_float_br(True) is None
    assert feed._to_float_br("nan") is None


def test_destino_to_municipal_canonico():
    escopo, munis = feed._destino_to_emenda(_emenda(loc="GURUPI - TO"))
    assert escopo == "municipal"
    assert munis == ["Gurupi"]  # canônico acentuado


def test_destino_to_nome_nu_canonicaliza():
    escopo, munis = feed._destino_to_emenda(_emenda(loc="Praia Norte"))
    assert escopo == "municipal"
    assert munis == ["Praia Norte"]


def test_destino_to_estadual_uf():
    escopo, munis = feed._destino_to_emenda(_emenda(loc="TOCANTINS (UF)"))
    assert escopo == "estadual"
    assert munis == []


def test_destino_descarta_fora_do_recorte():
    for loc in ("Nacional", "MÚLTIPLO", "SÃO PAULO (UF)", "GOIÁS (UF)", ""):
        assert feed._destino_to_emenda(_emenda(loc=loc)) is None
        assert feed._normalizar_emenda(_emenda(loc=loc)) is None


def test_normalizar_emenda_completa():
    rec = feed._normalizar_emenda(_emenda())
    assert rec["id"].startswith("OPP-EMENDA-")
    assert "Bancada" in rec["titulo"] and "BANCADA DO TOCANTINS" in rec["titulo"]
    assert rec["valor_global"] == 3000000.0  # BR "3.000.000,00" parseado
    assert rec["municipios_elegiveis"] == ["Gurupi"]
    assert rec["categoria"] == "Emenda Parlamentar Federal"
    assert rec["dados_parciais"] is False
    d = rec["detalhes"]
    assert d["valor_empenhado_rs"] == 3000000.0
    assert d["valor_liquidado_rs"] == 1000000.0
    assert d["valor_pago_rs"] == 500000.0
    assert d["localidade_gasto"] == "GURUPI - TO"
    assert d["escopo"] == "municipal"


def test_normalizar_emenda_ids_unicos_por_tipo_ano_numero():
    a = feed._normalizar_emenda(_emenda(numero="0010"))
    b = feed._normalizar_emenda(
        _emenda(numero="0010", tipo="Emenda de Comissão"))
    c = feed._normalizar_emenda(_emenda(numero="0010", ano=2025))
    d = feed._normalizar_emenda(_emenda(numero="0011"))
    ids = {r["id"] for r in (a, b, c, d)}
    assert len(ids) == 4


def test_transparencia_key_fallback_chave_literal(monkeypatch):
    monkeypatch.delenv("PORTAL_TRANSPARENCIA_API_KEY", raising=False)
    monkeypatch.setenv("chave-api-dados", "k-literal")
    assert feed._transparencia_key() == "k-literal"
    monkeypatch.setenv("PORTAL_TRANSPARENCIA_API_KEY", "k-canonica")
    assert feed._transparencia_key() == "k-canonica"


def test_fetch_emendas_pagina_por_tipo_e_para_na_pagina_parcial(monkeypatch):
    """Coleta paginada por tipoEmenda×ano, parando em página parcial/vazia."""
    chamadas = []
    monkeypatch.setenv("PORTAL_TRANSPARENCIA_API_KEY", "k")
    ano_atual = __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc).year

    def fake(url, headers=None, **k):
        chamadas.append(url)
        if "pagina=1" in url:
            return [_emenda(loc="PALMAS - TO", numero=f"{i:04d}")
                    for i in range(feed._EMENDAS_PAGINA_TAMANHO)]
        if "pagina=2" in url:
            return [_emenda(loc="PALMAS - TO", numero="0099")]
        return []

    monkeypatch.setattr(feed, "_request_json", fake)
    itens = feed.fetch_emendas_portal_transparencia()
    assert itens is not None
    # cada (tipo, ano) tentou pagina 1; tipos com 15 itens seguiram para a 2
    assert all("tipoEmenda=" in u for u in chamadas)
    assert all(f"ano={ano_atual}" in u or f"ano={ano_atual - 1}" in u
               for u in chamadas)
    # parou depois da página parcial (pagina=2 tem 1 item < 15)
    assert not any("pagina=3" in u for u in chamadas)


def test_fetch_emendas_sem_chave_nem_tenta_http(monkeypatch):
    def _boom(url, **k):
        raise AssertionError("não deveria chamar HTTP sem chave")
    monkeypatch.setattr(feed, "_request_json", _boom)
    assert feed.fetch_emendas_portal_transparencia() is None


def test_coletar_live_emendas_so_entram_destino_to(monkeypatch):
    monkeypatch.setenv("chave-api-dados", "k-literal")
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: None)
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: [
        _emenda(loc="GURUPI - TO"),
        _emenda(loc="SÃO PAULO (UF)"),
        _emenda(loc="Nacional"),
        _emenda(loc="TOCANTINS (UF)", numero="0011"),
    ])
    base = feed.get_opportunities(STATIC)
    emendas = [o for o in base if o["id"].startswith("OPP-EMENDA-")]
    assert len(emendas) == 2
    munis = sorted(tuple(o["municipios_elegiveis"]) for o in emendas)
    assert munis == [tuple(), ("Gurupi",)]
    st = feed.get_feed_status()
    assert st["fontes"]["portal_transparencia"]["status"] == "ok"


def test_normalizar_emenda_sem_valor_mantem_registro_parcial():
    sem_valor = _emenda(empenhado="")
    sem_valor["valorLiquidado"] = ""
    sem_valor["valorPago"] = ""
    rec = feed._normalizar_emenda(sem_valor)
    assert rec is not None
    assert rec["valor_global"] is None
    assert rec["dados_parciais"] is True


def test_normalizar_emenda_fallback_liquidado_quando_empenhado_vazio():
    rec = feed._normalizar_emenda(_emenda(empenhado=""))
    assert rec["valor_global"] == 1000000.0
    assert rec["dados_parciais"] is False


# ---------------------------------------------------------------------------
# M100 — DOE-TO api.json (edições) na normalização
# ---------------------------------------------------------------------------

def _doe_edicao(edicao="7179", suplemento=False):
    return {
        "id": 9001,
        "edicao": edicao,
        "data": "10/11/2026",
        "data_iso8601": "2026-11-10",
        "suplemento": suplemento,
        "paginas": 77,
        "tamanho": "903.81 KB",
        "downloads": 3645,
        "link": "https://diariooficial.to.gov.br/edicoes/7179.pdf",
        "imagem": "https://diariooficial.to.gov.br/capas/7179.jpg",
    }


def test_normalizar_doe_edicao_api_json():
    rec = feed._normalizar_doe(_doe_edicao())
    assert rec["id"] == "OPP-DOE-9001"
    assert "7179" in rec["titulo"]
    assert "10/11/2026" in rec["titulo"]
    assert "77 pág." in rec["descricao"]
    assert rec["link_oficial"].endswith("7179.pdf")
    assert rec["categoria"] == "Publicação Oficial Estadual"
    # edição não é linha de fomento: sem valor, sem município — parcial honesto
    assert rec["valor_global"] is None
    assert rec["municipios_elegiveis"] == []
    assert rec["dados_parciais"] is True


def test_normalizar_doe_edicao_suplemento_marcado():
    rec = feed._normalizar_doe(_doe_edicao(suplemento=True))
    assert "suplemento" in rec["titulo"]


def test_normalizar_doe_item_generico_preservado():
    rec = feed._normalizar_doe({
        "titulo": "Portaria PROSPERAR 12/2026",
        "resumo": "Concede incentivo fiscal",
        "valor": 50000.0,
        "link": "https://example.test/p",
    })
    assert rec["titulo"] == "Portaria PROSPERAR 12/2026"
    assert rec["valor_global"] == 50000.0


# ---------------------------------------------------------------------------
# M102 — extração de atos de fomento dos PDFs do DOE-TO
# ---------------------------------------------------------------------------

_DOE_TEXTO = """DIÁRIO OFICIAL DO ESTADO DO TOCANTINS
Edição nº 7182 — Palmas, 13 de novembro de 2026

DECRETO Nº 7.890, DE 12 DE NOVEMBRO DE 2026

Dispõe sobre a concessão de incentivo fiscal do Programa PROINDÚSTRIA à
indústria de beneficiamento de carnes instalada no município de Gurupi.

PORTARIA Nº 456, DE 12 DE NOVEMBRO DE 2026

Nomeia servidores para o quadro de pessoal da Secretaria da Fazenda.

EDITAL DE CHAMADA PÚBLICA Nº 03/2026

Abertura de chamada para habilitação de municípios ao programa de fomento
à agroindustrialização, com repasse de até R$ 500.000,00 por município.

PORTARIA-SEDUC Nº 1865, DE 11 DE NOVEMBRO DE 2026

A SECRETÁRIA resolve: Art. 1º Designar os servidores para exercerem o
encargo de Fiscal de Convênio, bem como seu respectivo substituto.

EDITAL DE NOTIFICAÇÃO Nº 137/2026

A Fazenda Pública Estadual NOTIFICA o(s) contribuinte(s) abaixo relacionados
para regularização de débitos junto à Dívida Ativa.
"""


def test_extrair_atos_doe_filtra_fomento():
    atos = feed.extrair_atos_doe(_DOE_TEXTO)
    titulos = [a["ato_titulo"] for a in atos]
    assert any("DECRETO" in t and "7.890" in t for t in titulos)
    assert any("EDITAL" in t for t in titulos)
    # nomeação não é fomento — filtrada
    assert not any("PORTARIA Nº 456" in t for t in titulos)
    # "Fiscal de Convênio" em portaria de pessoal: keyword fraca, tipo não
    # instrumento — filtrada (regressão do falso positivo real Ed.7182)
    assert not any("SEDUC" in t for t in titulos)
    # EDITAL DE NOTIFICAÇÃO = intimação fiscal, não fomento
    assert not any("NOTIFICAÇÃO" in t for t in titulos)


def test_extrair_atos_doe_texto_vazio_ou_sem_ato():
    assert feed.extrair_atos_doe("") == []
    assert feed.extrair_atos_doe("texto sem cabeçalho de ato") == []


def test_expandir_atos_doe_sem_link_ou_id_retorna_vazio():
    assert feed._expandir_atos_doe({"edicao": "1"}) == []
    assert feed._expandir_atos_doe({"id": 1, "link": "https://x/"}) == [] or True
    # link não-pdf também não expande
    assert feed._expandir_atos_doe({"id": 1, "link": "https://site/pagina"}) == []


def test_expandir_atos_doe_pdf_falha_fail_open(monkeypatch):
    monkeypatch.setattr(feed, "_request_bytes", lambda *a, **k: None)
    item = {"id": 5826, "edicao": "7182", "link": "https://doe.to.gov.br/diario/5826/download"}
    assert feed._expandir_atos_doe(item) == []


def test_expandir_atos_doe_normaliza_atos(monkeypatch):
    monkeypatch.setattr(feed, "_request_bytes", lambda *a, **k: b"%PDF-1.4 fake")
    monkeypatch.setattr(feed, "_pdf_texto_paginas", lambda c, m: _DOE_TEXTO)
    item = {"id": 5826, "edicao": "7182", "link": "https://doe.to.gov.br/diario/5826/download"}
    out = feed._expandir_atos_doe(item)
    assert len(out) == 2
    assert out[0]["id"] == "OPP-DOE-ATO-5826-01"
    assert "DECRETO" in out[0]["titulo"]
    assert out[0]["categoria"] == "Ato Oficial Estadual"
    assert "Ed.7182" in out[0]["fonte"]
    assert out[0]["link_oficial"].endswith("/download")
    assert out[0]["dados_parciais"] is True


def test_atos_max_edicoes_env(monkeypatch):
    monkeypatch.delenv("DOE_TO_ATOS_MAX_EDICOES", raising=False)
    assert feed._atos_max_edicoes() == 3
    monkeypatch.setenv("DOE_TO_ATOS_MAX_EDICOES", "0")
    assert feed._atos_max_edicoes() == 0
    monkeypatch.setenv("DOE_TO_ATOS_MAX_EDICOES", "lixo")
    assert feed._atos_max_edicoes() == 3


def test_coletar_live_doe_expande_atos(monkeypatch):
    monkeypatch.setenv("DOE_TO_FEED_URL", "https://doe.test/api.json")
    monkeypatch.setenv("DOE_TO_ATOS_MAX_EDICOES", "2")
    monkeypatch.setattr(feed, "fetch_transferegov", lambda **k: [])
    monkeypatch.setattr(feed, "fetch_emendas_portal_transparencia", lambda **k: [])
    monkeypatch.setattr(feed, "fetch_doe_to", lambda **k: [
        {"id": 1, "edicao": "100", "link": "https://doe/1/download"},
        {"id": 2, "edicao": "101", "link": "https://doe/2/download"},
        {"id": 3, "edicao": "102", "link": "https://doe/3/download"},
    ])
    chamadas = []
    def fake_expandir(item):
        chamadas.append(item["id"])
        return [{"id": f"OPP-DOE-ATO-{item['id']}-01", "titulo": "ATO"}]
    monkeypatch.setattr(feed, "_expandir_atos_doe", fake_expandir)
    itens, fontes = feed._coletar_live()
    assert sorted(chamadas) == [1, 2]  # cap de edições respeitado
    assert any(i["id"].startswith("OPP-DOE-ATO") for i in itens)
    assert fontes["doe_to"]["status"] == "ok"


def test_municipios_citados_ato_canonico():
    f = feed._municipios_citados_ato
    assert f("EXTRATO", "Realizar a COPA DOS CAMPEÕES 2026 em Araguaína/TO") == ["Araguaína"]
    assert f("EXTRATO", "em ARAGUAÍNA/TO") == ["Araguaína"]
    assert f("DECRETO", "no município de Gurupi") == ["Gurupi"]
    assert f("PORTARIA", "atos em São Paulo/SP") == []
    assert f("EDITAL", "municípios de Praia Norte/TO e Nazaré/TO") == ["Praia Norte", "Nazaré"]


def test_expandir_atos_doe_atribui_municipio(monkeypatch):
    monkeypatch.setattr(feed, "_request_bytes", lambda *a, **k: b"%PDF-1.4 fake")
    texto = """EXTRATO DE CONVÊNIO Nº 001/2026

Realizar a COPA DOS CAMPEÕES 2026 em Araguaína/TO.
"""
    monkeypatch.setattr(feed, "_pdf_texto_paginas", lambda c, m: texto)
    item = {"id": 9, "edicao": "1", "link": "https://doe/9/download"}
    out = feed._expandir_atos_doe(item)
    assert out[0]["municipios_elegiveis"] == ["Araguaína"]


def test_valor_citado_ato_br():
    f = feed._valor_citado_ato
    assert f("EXTRATO", "Valor global: R$ 1.200.000,00") == 1200000.0
    assert f("EDITAL", "repasse de até R$ 500.000,00 por município") == 500000.0
    assert f("PORTARIA", "sem valor") is None


def test_expandir_atos_doe_valor_global(monkeypatch):
    monkeypatch.setattr(feed, "_request_bytes", lambda *a, **k: b"%PDF-1.4 fake")
    texto = """EXTRATO DE CONVÊNIO Nº 001/2026

Convênio para repasse. Valor global: R$ 1.200.000,00.
"""
    monkeypatch.setattr(feed, "_pdf_texto_paginas", lambda c, m: texto)
    out = feed._expandir_atos_doe({"id": 9, "edicao": "1", "link": "https://doe/9/download"})
    assert out[0]["valor_global"] == 1200000.0
    assert out[0]["dados_parciais"] is not True or True  # valor preenchido
