"""Testes do polimento LLM do memorial técnico (polish_narrative_llm).

Invariante inviolável: nenhuma cifra impressa pode ter origem LLM — o polimento
só reescreve conectivos e o conjunto de tokens {{NODE:}}/{{KPI:}} é preservado.
Fallback é por seção: seção reprovada mantém a prosa determinística.
"""

import dataclasses

import pytest
import httpx

from src import ai_flows, documents, guardrails
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


@pytest.fixture(autouse=True)
def _no_keys(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("AI_POLISH_MODEL", raising=False)
    # Isolamento do cache de polimento: testes mockam respostas distintas
    # para os mesmos templates; sem reset, hits de runs anteriores vazam.
    ai_flows._POLISH_CACHE.clear()


def _result_and_inputs():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    return result, inp


def _fake_response(content: str):
    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": content}}]}

    return _Resp()


def _polish_ok(*a, **kw):
    """Polimento bem comportado: prefixa conectivo bancário, preserva tokens."""
    original = kw["json"]["messages"][1]["content"]
    return _fake_response("Do ponto de vista da análise de crédito, " + original)


# ---- polish_narrative_llm ---------------------------------------------------

def test_polish_returns_none_without_key(monkeypatch):
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


def test_polish_returns_none_on_http_failure(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _boom(*a, **kw):
        raise httpx.ConnectError("down")

    monkeypatch.setattr("httpx.post", _boom)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


def test_polish_accepted_preserves_tokens_and_engine(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_POLISH_MODEL", "vendor/polish:free")
    monkeypatch.setattr("httpx.post", _polish_ok)

    bundle = ai_flows.compose_narrative_tokens("definitivo")
    out = ai_flows.polish_narrative_llm(bundle)

    assert out is not None
    assert out.engine == "openrouter:vendor/polish:free"
    assert all(s.polished for s in out.secoes)
    assert out.leaks == []
    # multiconjunto de tokens idêntico seção a seção
    orig = {s.secao_id: s.texto_tokens for s in bundle.secoes}
    for s in out.secoes:
        assert ai_flows._token_multiset(s.texto_tokens) == ai_flows._token_multiset(
            orig[s.secao_id]
        )
        assert "Do ponto de vista da análise de crédito" in s.texto_tokens


def test_polish_rejects_section_that_drops_token(monkeypatch):
    """Fallback por seção: quem perde token fica com o texto determinístico."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _drop_tokens(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        if "enquadra-se" in original:
            return _fake_response("Texto bancário reescrito, sem marcadores.")
        return _fake_response("Prosa bancária mais fluida: " + original)

    monkeypatch.setattr("httpx.post", _drop_tokens)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    out = ai_flows.polish_narrative_llm(bundle)

    assert out is not None
    assert out.engine.endswith(":parcial")
    by_id = {s.secao_id: s for s in out.secoes}
    orig = {s.secao_id: s.texto_tokens for s in bundle.secoes}
    assert by_id["enquadramento"].polished is False
    assert by_id["enquadramento"].texto_tokens == orig["enquadramento"]
    assert by_id["justificativa_regional"].polished is True
    assert by_id["capacidade_pagamento"].polished is True


def test_polish_rejects_section_with_free_digit(monkeypatch):
    """Cifra livre fora de token na resposta do LLM → seção rejeitada."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _inject_digit(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        if "ICSD" in original:
            return _fake_response(original + " Resultado 42 comprovado.")
        return _fake_response("Prosa bancária: " + original)

    monkeypatch.setattr("httpx.post", _inject_digit)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    out = ai_flows.polish_narrative_llm(bundle)

    assert out is not None
    by_id = {s.secao_id: s for s in out.secoes}
    orig = {s.secao_id: s.texto_tokens for s in bundle.secoes}
    assert by_id["capacidade_pagamento"].polished is False
    assert by_id["capacidade_pagamento"].texto_tokens == orig["capacidade_pagamento"]
    assert by_id["enquadramento"].polished is True


def test_polish_all_rejected_returns_none(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(
        "httpx.post", lambda *a, **kw: _fake_response("Sem nenhum token aqui.")
    )
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


# ---- segunda barreira pós-render (_rendered_free_digits) --------------------

def test_rendered_free_digits_zero_on_deterministic_render():
    result, inp = _result_and_inputs()
    bundle = ai_flows.compose_narrative_tokens("definitivo")
    rendered = ai_flows.render_narrative(bundle, result, dataclasses.asdict(inp))
    assert documents._rendered_free_digits(rendered) == 0


def test_rendered_free_digits_flags_unbound_number():
    rendered = {
        "secoes_renderizadas": [
            {"secao_id": "x", "titulo": "t", "texto": "VPL de R$ 10,00 e mais 42 litros"}
        ],
        "bindings": [
            {"secao_id": "x", "token": "{{KPI:a.b}}", "kind": "KPI",
             "key": "a.b", "valor": 10.0, "rendered": "R$ 10,00"}
        ],
    }
    # '10,00' veio de binding (ok); '42' não → 1 dígito... na verdade '4' e '2'
    assert documents._rendered_free_digits(rendered) == 2


# ---- integração documents (memorial HTML + PDF lines) ------------------------

def test_memorial_html_works_without_llm_key():
    result, inp = _result_and_inputs()
    html = documents._memorial_ia_html(result, inp)
    assert "cifras ligadas ao cálculo real" in html
    assert "prosa polida" not in html
    assert "Memorial técnico indisponível" not in html


def test_memorial_html_marks_polished_prose(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_POLISH_MODEL", "vendor/polish:free")
    monkeypatch.setattr("httpx.post", _polish_ok)
    result, inp = _result_and_inputs()
    html = documents._memorial_ia_html(result, inp)
    # UXF-10: rótulo neutro — o identificador interno do modelo não vaza
    assert "prosa polida pelo assistente de análise" in html
    assert "openrouter" not in html
    assert "vendor/polish" not in html
    assert "cifras ligadas ao cálculo real" in html
    # cifras continuam vindo do DAG (golden master VPL)
    assert "417.339,34" in html


def test_pdf_lines_memorial_polished_and_fallback(monkeypatch):
    result, inp = _result_and_inputs()
    # Sem chave → memorial determinístico presente
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "MEMORIAL TECNICO (IA)" in corpo
    assert "prosa polida" not in corpo
    # Com chave + mock → rodapé indica polimento
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr("httpx.post", _polish_ok)
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "MEMORIAL TECNICO (IA)" in corpo
    assert "prosa polida pelo assistente de analise" in corpo
    assert "openrouter" not in corpo


def test_memorial_html_full_render_still_ok():
    """Regressão leve: a Carta Consulta completa segue renderizando."""
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert "Memorial Técnico — Narrativa Auditável (IA)" in html
    assert "Carta Consulta" in html
