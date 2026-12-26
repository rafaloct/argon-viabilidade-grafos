"""Testes do Milestone M96 — consolidação (varredura de parked follow-ups).

Cobre: enum estrito de ``formato``, bound LRU do ``_execucao_cache``,
whitelist de MIME no capex-extract, guard defensivo de ``llm_json``
não-dict e o hardening de copy/XSS no HTML da Trilha.
"""

import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import ai_flows, anexo_analise, capex_extract, opportunities_feed
from src.api import app

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

_STATIC_HTML = (
    Path(__file__).resolve().parent.parent / "src" / "static_index.html"
).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


# ---- formato estrito ---------------------------------------------------------

@pytest.mark.parametrize("path", [
    "/projects/credit-review?formato=xml",
    "/projects/socioambiental-pre-check?formato=pdf",
])
def test_formato_invalido_422_post(client, path):
    """Valor livre de ``formato`` não pode cair silenciosamente no JSON."""
    resp = client.post(path, json={"inputs": {}})
    assert resp.status_code == 422


def test_formato_invalido_422_get(client):
    resp = client.get(
        "/projects/qualquer-id/socioambiental-pre-check?formato=html")
    assert resp.status_code == 422


# ---- LRU bound do cache de execução -------------------------------------------

def test_execucao_cache_respeita_cap_evictando_mais_antigo():
    opportunities_feed.reset_execucao_cache()
    try:
        now = time.monotonic()
        # enche o cache até o cap, todos vivos e ordenados por expires_at
        for i in range(opportunities_feed._EXECUCAO_CACHE_MAX):
            opportunities_feed._execucao_cache_put(
                i, expires_at=now + 100 + i, payload={"pid": i})
        assert len(opportunities_feed._execucao_cache) == (
            opportunities_feed._EXECUCAO_CACHE_MAX)

        # entrada nova: a de menor expires_at (pid 0, "mais velha") sai
        opportunities_feed._execucao_cache_put(
            9999, expires_at=now + 9999, payload={"pid": 9999})
        cache = opportunities_feed._execucao_cache
        assert len(cache) == opportunities_feed._EXECUCAO_CACHE_MAX
        assert 0 not in cache            # mais antigo evictado
        assert 1 in cache                # próximo na fila sobrevive
        assert 9999 in cache             # novo presente
    finally:
        opportunities_feed.reset_execucao_cache()


def test_execucao_cache_limpa_expirados_antes_do_mais_antigo():
    opportunities_feed.reset_execucao_cache()
    try:
        now = time.monotonic()
        # cache cheio, metade já expirado
        for i in range(opportunities_feed._EXECUCAO_CACHE_MAX):
            opportunities_feed._execucao_cache[i] = {
                "expires_at": now - 1 if i < 400 else now + 500,
                "payload": {},
            }
        opportunities_feed._execucao_cache_put(
            8888, expires_at=now + 500, payload={})
        cache = opportunities_feed._execucao_cache
        # expirados descartados primeiro — sobraram os 112 vivos + novo
        assert len(cache) <= 113
        assert all(not (i < 400 and i in cache)
                   for i in range(400))
    finally:
        opportunities_feed.reset_execucao_cache()


# ---- whitelist MIME no capex-extract ------------------------------------------

def _b64(conteudo=b"orcamento"):
    import base64
    return base64.b64encode(conteudo).decode()


def test_capex_mime_rejeitado_422(client):
    resp = client.post("/ai/capex-extract", json={
        "file_base64": _b64(), "media_type": "video/mp4"})
    assert resp.status_code == 422
    assert "Tipo de arquivo não aceito" in resp.json()["detail"]


def test_capex_mime_audio_rejeitado_422(client):
    resp = client.post("/ai/capex-extract", json={
        "file_base64": _b64(), "media_type": "audio/mpeg"})
    assert resp.status_code == 422


@pytest.mark.parametrize("mt", ["image/png", "application/pdf", "text/plain",
                                "application/octet-stream", ""])
def test_capex_mime_permitido_passa_da_portaria(client, monkeypatch, mt):
    """MIME permitido passa do gate e chega ao extrator (501 honesto sem
    cadeia LLM — não 422 de MIME)."""
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: [])
    monkeypatch.setattr(
        anexo_analise, "_extrair_texto",
        lambda conteudo, mime: ("texto", "texto"))
    resp = client.post("/ai/capex-extract", json={
        "file_base64": _b64(), "media_type": mt})
    assert resp.status_code == 501


# ---- llm_json não-dict ----------------------------------------------------------

def test_extrator_llm_json_nao_dict_degrada_honesto(monkeypatch):
    """Parser que devolvesse lista/str (bug upstream) deve cair no ramo
    honesto ``disponivel:false`` — nunca crash em ``llm_json.get``."""
    monkeypatch.setattr(ai_flows, "_llm_models",
                        lambda: [("https://x", "k", "m")])
    monkeypatch.setattr(
        anexo_analise, "_extrair_texto",
        lambda conteudo, mime: ("texto do orçamento", "texto"))
    monkeypatch.setattr(
        anexo_analise, "_chamar_llm",
        lambda *a, **k: (["não", "é", "dict"], "openrouter:m"))
    out = capex_extract.extrair_itens_capex(b"orc", "text/plain", "o.txt")
    assert out["disponivel"] is False
    assert out["itens"] == []
    assert any("não conseguiu processar" in a for a in out["avisos"])


# ---- hardening de copy/XSS na Trilha --------------------------------------------

def test_cards_oportunidade_escapados_e_href_allowlist():
    assert "_safeHref" in _STATIC_HTML
    assert "escapeHtml(o.titulo)" in _STATIC_HTML
    # O molde html`` escapa todo valor que não passa por rawHtml()
    cartao = _STATIC_HTML.split("function _oppCardHTML(", 1)[1].split("\n    }\n", 1)[0]
    assert "${[o.categoria, selo]" in cartao
    assert not re.search(r"rawHtml\(\s*o\.", cartao)
    assert "_safeHref(o.link_oficial)" in _STATIC_HTML


def test_retry_execucao_e_capex_presentes():
    assert "tentar novamente" in _STATIC_HTML
    assert "btnCapexRetry" in _STATIC_HTML
    assert "capexUploadRetry" in _STATIC_HTML


def test_aviso_substituicao_agregado_capex():
    assert "_CAPEX_AGGREGATE_FIELDS" in _STATIC_HTML
    assert "substituem o valor total já informado" in _STATIC_HTML


# ---- M96 follow-ups: deduplicação socioambiental + formato numérico US --------

def test_socioambiental_deduplicar_documentos_e_packet():
    from src import socioambiental

    dedup = socioambiental.deduplicar_documentos([
        {"doc_id": "lic:car", "documento": "CAR — Cadastro Ambiental Rural"},
        {"doc_id": "LIC:CAR", "documento": "CAR - Cadastro Ambiental Rural (duplicado)"},
        {"documento": "CAR - Cadastro Ambiental Rural"},
        "Licença Ambiental (LP/LI)",
        "licenca ambiental (lp/li)",
    ])
    assert len(dedup) == 2
    assert dedup[0]["doc_id"] == "lic:car"
    assert dedup[1]["documento"] == "Licença Ambiental (LP/LI)"

    packet = socioambiental.build_pre_check_socioambiental({
        "socioambiental": {
            "tipo_imovel": "rural",
            "possui_car": True,
            "documentos": [
                {"doc_id": "licenciamento:car_sicar", "documento": "CAR duplicado"},
                {"doc_id": "custom:doc_extra", "documento": "Memorial descritivo rural"},
                "Memorial descritivo rural",
            ],
        }
    })
    docs = packet["documentos_referenciados"]
    doc_ids = [d.get("doc_id") for d in docs if d.get("doc_id")]
    assert len(doc_ids) == len(set(doc_ids))
    assert any(d.get("doc_id") == "custom:doc_extra" for d in docs)
    md = socioambiental.render_socioambiental_md(packet)
    assert "## Documentos referenciados" in md


def test_export_pacote_pendentes_deduplica_por_chave_normalizada(monkeypatch):
    from src import checklist_documental, export_pacote
    from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

    inp = MinimumViableProjectInputs()
    kpis = FinancialViabilityDAG(inp).evaluate()

    fake_chk = {
        "checklist": [
            {
                "nome": "FNO",
                "documentos": [
                    {"doc": "CAR — Cadastro Ambiental Rural", "fase": "licenciamento",
                     "obrigatorio": True, "bloqueia_protocolo": False},
                ],
            },
            {
                "nome": "BNDES",
                "documentos": [
                    {"doc": "CAR - Cadastro Ambiental Rural", "fase": "licenciamento",
                     "obrigatorio": True, "bloqueia_protocolo": False},
                ],
            },
        ]
    }
    monkeypatch.setattr(checklist_documental, "aplicar_checklist", lambda *a, **k: fake_chk)
    pendentes = export_pacote._pendentes_por_fase(inp, kpis)
    assert len(pendentes["licenciamento"]) == 1


@pytest.mark.parametrize("raw,esperado", [
    ("1,234.56", 1234.56),
    ("US$ 1,234.56", 1234.56),
    ("$2,500.00", 2500.0),
    ("-1,234", -1234.0),
    ("-1,234.50", -1234.5),
    ("1.234,56", 1234.56),
    ("R$ 1.234,56", 1234.56),
])
def test_capex_num_finito_aceita_us_e_ptbr(raw, esperado):
    assert capex_extract._num_finito(raw) == pytest.approx(esperado)


def test_ai_flows_e_opportunities_aceitam_formato_numerico_us():
    val, _ = ai_flows._find_number_near("vendo a 1,234.56 por lote", ["vendo"])
    assert val == pytest.approx(1234.56)

    val2, _ = ai_flows._find_number_near("produzo 1,200 kg", ["produzo"])
    assert val2 == pytest.approx(1200.0)

    assert opportunities_feed._to_float_br("1,234.56") == pytest.approx(1234.56)
    assert opportunities_feed._to_float_br("1,234") == pytest.approx(1234.0)
    assert opportunities_feed._to_float_br("1.234.567,89") == pytest.approx(1234567.89)
