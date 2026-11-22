"""Testes da Fase 1 IA: guardrails (Token Binding, Numeric Leak Detector) e
flows mock determinísticos (voiceToMvps / narrativeComposer)."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src import ai_flows, guardrails
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


# ---- guardrails.scan_numeric_leaks -----------------------------------------

def test_leak_detector_flag_money_and_pct():
    text = "O projeto gera R$ 417.339,34 de VPL com TIR de 42,42% ao ano."
    leaks = guardrails.scan_numeric_leaks(text)
    tipos = {l["tipo"] for l in leaks}
    assert "moeda" in tipos and "percentual" in tipos


def test_leak_detector_allows_tokens_and_normative_literals():
    text = (
        "O VPL de {{KPI:indicadores_viabilidade.vpl_liquido_12aa_rs}} "
        "enquadra-se na Lei nº 7.827/1989 e no horizonte 2045 da LC nº 214/2025."
    )
    assert guardrails.scan_numeric_leaks(text) == []


def test_leak_detector_controles_positivos_normativos_e_tokens():
    text = ("Conforme Lei nº 7.827/1989, LC nº 214/2025, Res. CMN nº 4.889/2021, "
            "IN RFB 1.700/2017 e horizonte 2010 a 2045.")
    assert guardrails.scan_numeric_leaks(text) == []
    assert ai_flows._has_free_digits(text) is False


def test_leak_detector_controles_positivos_cifras_livres():
    for frase in ("receita de R$ 1.700/mês", "retorno de R$ 2045 ao ano",
                  "taxa de 1993%", "horizonte de 2045 anos"):
        assert guardrails.scan_numeric_leaks(frase), f"não detectado: {frase!r}"


def test_leak_detector_controles_positivos_apenas_tokens():
    text = "Prazo de {{NODE:prazo_meses}} e VPL de {{KPI:a[0].b}} no período."
    assert guardrails.scan_numeric_leaks(text) == []


# ---- guardrails.bind_tokens -------------------------------------------------

def test_bind_tokens_resolves_kpi_and_node():
    result = {"a": {"b": [{"c": 417339.34}]}}
    inputs = {"produto_principal": "Charque (kg)"}
    resolver = guardrails.kpi_resolver(result, inputs)
    texto, bindings, unresolved = guardrails.bind_tokens(
        "VPL {{KPI:a.b[0].c}} do produto {{NODE:produto_principal}}.",
        resolver,
    )
    assert "R$ 417.339,34" in texto
    assert "Charque (kg)" in texto
    assert unresolved == []
    assert {b["key"] for b in bindings} == {"a.b[0].c", "produto_principal"}


def test_bind_tokens_unresolved_is_fail_visible():
    resolver = guardrails.kpi_resolver({}, {})
    texto, bindings, unresolved = guardrails.bind_tokens(
        "Valor {{KPI:nao.existe}} aqui.", resolver
    )
    assert "{{KPI:nao.existe}}" in texto
    assert unresolved == ["nao.existe"]
    assert bindings == []


def test_pii_pseudonymize_roundtrip():
    sanitized, mapping = guardrails.pseudonymize_pii({
        "cnpj_ou_cpf": "00123456000199", "municipio": "Palmas",
    })
    assert sanitized["cnpj_ou_cpf"] == "{{PII:cnpj_ou_cpf}}"
    assert sanitized["municipio"] == "Palmas"
    restored = guardrails.rehydrate_pii(
        "Empresa {{PII:cnpj_ou_cpf}} protocolada.", mapping
    )
    assert "00123456000199" in restored


# ---- ai_flows.extract_mvps_from_transcript ----------------------------------

def test_voice_extract_detects_product_sector_and_defaults():
    out = ai_flows.extract_mvps_from_transcript(
        "quero montar uma queijaria em Gurupi, produzir 500 kg por mês de queijo "
        "coalho e vender a 28 reais o quilo"
    )
    assert out.engine == "mock_deterministic"
    assert out.detected_sector in ("AGROPECUARIA", "INDUSTRIA")
    keys = {n.node_key for n in out.extracted_nodes}
    assert "produto_principal" in keys
    assert "charque" not in " ".join(out.contaminated_defaults_to_clear)
    assert "coef_materia_prima_por_kg" in out.contaminated_defaults_to_clear
    assert "SIM" in out.confirmation_message_whatsapp


def test_voice_extract_monthly_to_annual_conversion():
    out = ai_flows.extract_mvps_from_transcript("produzo 500 kg por mês")
    node = next(
        (n for n in out.extracted_nodes
         if n.node_key == "capacidade_instalada_anual_kg"),
        None,
    )
    if node is not None:
        assert node.extracted_value == 6000.0
        assert "× 12" in node.conversion_memory


# ---- ai_flows.compose/render narrative --------------------------------------

def test_narrative_tokens_have_zero_numeric_leaks():
    bundle = ai_flows.compose_narrative_tokens("definitivo")
    assert bundle.leaks == []
    assert all("{{" in s.texto_tokens for s in bundle.secoes)


def test_render_narrative_binds_real_dag_values():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    rendered = ai_flows.render_narrative(
        bundle, result, dataclasses.asdict(inp)
    )
    assert rendered["unresolved"] == []
    assert rendered["bindings"]
    texto = " ".join(s["texto"] for s in rendered["secoes_renderizadas"])
    assert "417.339,34" in texto  # VPL golden master
    assert "{{" not in texto


# ---- Fatia E — memorial contextual (tokens {{REF:}}) -------------------------

def test_secao_processo_zero_leaks_e_tokens_ref():
    sec = ai_flows.compose_secao_processo()
    assert sec.secao_id == "tramitacao_dossie"
    assert guardrails.scan_numeric_leaks(sec.texto_tokens) == []
    assert "{{REF:" in sec.texto_tokens


def test_ref_map_processo_usa_evidencias_reais():
    proc = {
        "status": "despachado", "responsavel": "Ana",
        "orgao_destino": "BASA Palmas", "despacho_protocolo": "2026-BASA-123",
        "despachado_em": "2026-03-10T12:00:00",
        "anexos": [{"nome_arquivo": "cnd_federal.pdf",
                    "created_at": "2026-03-08T09:00:00",
                    "analise": {"veredito": "verificado"}}],
        "movimentacoes": [
            {"tipo": "andamento", "descricao": "Gestor pediu matrícula",
             "created_at": "2026-03-11T10:00:00"},
            {"tipo": "nota", "descricao": "interna", "created_at": "2026-03-09"},
        ],
    }
    rm = ai_flows.ref_map_processo(proc)
    assert rm["responsavel_processo"] == "Ana"
    assert "cnd_federal.pdf" in rm["anexos_verificados"]
    assert "verificado por IA" in rm["anexos_verificados"]
    assert "2026-BASA-123" in rm["despacho_protocolo"]
    assert "BASA Palmas" in rm["despacho_protocolo"]
    assert "matrícula" in rm["andamentos"]
    assert "interna" not in rm["andamentos"]  # nota interna não vira evidência


def test_render_narrative_resolve_ref_tokens():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    bundle = ai_flows.compose_narrative_tokens("carta_consulta", com_processo=True)
    assert bundle.secoes[-1].secao_id == "tramitacao_dossie"
    rendered = ai_flows.render_narrative(
        bundle, result, dataclasses.asdict(inp),
        ref_map=ai_flows.ref_map_processo({
            "status": "em_montagem", "responsavel": "João",
            "anexos": [], "movimentacoes": [],
        }),
    )
    assert rendered["unresolved"] == []
    sec = rendered["secoes_renderizadas"][-1]
    assert "João" in sec["texto"]
    assert "ainda não foi despachado" in sec["texto"]
    assert "{{REF:" not in sec["texto"]


# ---- Endpoints /ai/* --------------------------------------------------------

def test_ai_voice_extract_endpoint(client):
    res = client.post("/ai/voice-extract", json={
        "transcript": "quero fazer queijo coalho em Palmas, 300 kg por mês",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["extraction"]["engine"] == "mock_deterministic"
    assert "missing_human_nodes" in body
    assert "template_defaults" in body


def test_ai_narrative_preview_endpoint(client):
    res = client.post("/ai/narrative-preview", json={"inputs": {}, "kind": "definitivo"})
    assert res.status_code == 200
    body = res.json()
    assert body["leaks"] == []
    assert body["unresolved"] == []
    assert len(body["secoes_renderizadas"]) == 4
    texto = " ".join(s["texto"] for s in body["secoes_renderizadas"])
    assert "417.339,34" in texto


def test_ai_narrative_preview_rejects_bad_kind(client):
    res = client.post("/ai/narrative-preview", json={"inputs": {}, "kind": "x"})
    assert res.status_code == 422


# ---- Backend LLM real (OpenRouter) -----------------------------------------

def test_extract_with_llm_returns_none_without_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert ai_flows.extract_with_llm("quero fazer queijo em Palmas") is None


def _fake_llm_response(payload_json: str):
    class _Resp:
        def raise_for_status(self):
            pass
        def json(self):
            return {"choices": [{"message": {"content": payload_json}}]}
    return _Resp()


def test_extract_with_llm_parses_structured_json(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "vendor/model:free")
    monkeypatch.setattr("httpx.post", lambda *a, **kw: _fake_llm_response(
        '{"detected_sector":"AGROPECUARIA","produto_principal":"queijo coalho",'
        '"capacidade_instalada_anual_kg":500,"capacidade_periodo":"mes",'
        '"preco_venda_principal_kg":28,"preco_materia_prima_kg":14,'
        '"municipio":"Palmas"}'
    ))
    out = ai_flows.extract_with_llm("quero fazer queijo coalho em Palmas, 500 kg por mês")
    assert out is not None
    assert out.engine == "openrouter:vendor/model:free"
    assert out.detected_sector == "AGROPECUARIA"
    got = {n.node_key: n.extracted_value for n in out.extracted_nodes}
    assert got["capacidade_instalada_anual_kg"] == 6000.0  # 500 × 12
    assert got["preco_venda_principal_kg"] == 28.0
    assert got["preco_materia_prima_kg"] == 14.0
    assert got["municipio"] == "Palmas"
    assert "preco_materia_prima_kg" in out.contaminated_defaults_to_clear


def test_extract_with_llm_falls_back_on_bad_json(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr("httpx.post", lambda *a, **kw: _fake_llm_response("não é json"))
    assert ai_flows.extract_with_llm("relato qualquer") is None


def test_extract_with_llm_falls_back_on_http_error(monkeypatch):
    import httpx
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    def _boom(*a, **kw):
        raise httpx.ConnectError("down")
    monkeypatch.setattr("httpx.post", _boom)
    assert ai_flows.extract_with_llm("relato qualquer") is None


def test_voice_extract_endpoint_uses_mock_when_no_llm_key(client, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    res = client.post("/ai/voice-extract", json={
        "transcript": "charque em Palmas, 120000 por ano, vendo a 42",
    })
    assert res.status_code == 200
    assert res.json()["extraction"]["engine"] == "mock_deterministic"
    assert res.json()["ai_status"]["configured"] is False


def test_extract_with_llm_fallback_chain(monkeypatch):
    """Primário falha → próximo modelo da cadeia responde."""
    import httpx
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.delenv("AI_EXTRACT_MODEL", raising=False)
    chamados = []

    def _post(url, headers=None, json=None, timeout=None):
        chamados.append(json["model"])
        if "nemotron" in json["model"]:
            raise httpx.HTTPStatusError("429", request=None, response=None)
        return _fake_llm_response(
            '{"detected_sector":"INDUSTRIA","produto_principal":"farinha",'
            '"capacidade_instalada_anual_kg":null,"preco_venda_principal_kg":null,'
            '"preco_materia_prima_kg":null,"municipio":null}'
        )

    monkeypatch.setattr("httpx.post", _post)
    out = ai_flows.extract_with_llm("produzo farinha de mandioca")
    assert out is not None
    assert chamados[0].startswith("nvidia/")
    assert len(chamados) >= 2
    assert out.engine == f"openrouter:{chamados[-1]}"
    assert ai_flows.LLM_STATUS["attempts"][0]["ok"] is False
    assert ai_flows.LLM_STATUS["attempts"][-1]["ok"] is True


def test_extract_llm_status_registra_falhas(monkeypatch):
    import httpx
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    def _boom(*a, **kw):
        raise httpx.ConnectError("down")
    monkeypatch.setattr("httpx.post", _boom)
    assert ai_flows.extract_with_llm("relato") is None
    assert ai_flows.LLM_STATUS["configured"] is True
    assert len(ai_flows.LLM_STATUS["attempts"]) >= 2  # primário + fallback


def test_voice_extract_mock_produto_generico():
    out = ai_flows.extract_mvps_from_transcript(
        "produzo rapadura em Palmas, 200 kg por mês")
    prod = next((n for n in out.extracted_nodes
                 if n.node_key == "produto_principal"), None)
    assert prod is not None
    assert "rapadura" in prod.extracted_value.lower()


def test_voice_extract_mock_nada_reconhecido_mensagem_honesta():
    out = ai_flows.extract_mvps_from_transcript("xyz 123 bla bla")
    assert out.extracted_nodes == []
    assert "não consegui identificar" in out.confirmation_message_whatsapp
