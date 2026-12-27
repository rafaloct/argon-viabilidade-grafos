"""Fronteira de PII nas saídas para LLM (FIX-MET-09 / AUD-MET-17).

Cobre ``guardrails.sanitize_pii`` (RG/CEP/endereço/nomes conhecidos),
``pseudonymize_pii`` recursivo + ``rehydrate_pii``, o bloqueio de provedores
``:free`` em extração/interpretação e a recusa de áudio a STT ``:free``
(áudio é PII presumida; ``AI_ALLOW_FREE_TIER_PII`` é a única exceção).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest

from src import ai_flows, anexo_analise, audio_transcribe, aws_bedrock, capex_extract, guardrails


@pytest.fixture(autouse=True)
def _no_free_tier_pii(monkeypatch):
    monkeypatch.delenv("AI_ALLOW_FREE_TIER_PII", raising=False)


# ---- sanitize_pii -----------------------------------------------------------


def test_sanitize_pii_rg_pontuado_e_com_prefixo():
    clean, tipos = guardrails.sanitize_pii("RG 12.345.678-9 e RG 12345678-X")
    assert "12.345.678-9" not in clean and "12345678-X" not in clean
    assert "rg" in tipos and "[rg_removido]" in clean


def test_sanitize_pii_cep():
    clean, tipos = guardrails.sanitize_pii("CEP 77001-090 em Palmas")
    assert "77001-090" not in clean and "cep" in tipos


def test_sanitize_pii_email_e_endereco():
    clean, tipos = guardrails.sanitize_pii(
        "moro na Rua das Flores 12 e meu email é a@b.com")
    assert "Rua das Flores 12" not in clean and "a@b.com" not in clean
    assert {"endereco", "email"} <= set(tipos)


def test_sanitize_pii_endereco_exige_numero():
    clean, tipos = guardrails.sanitize_pii(
        "A Rodovia BR-235 liga Palmas a Araguaína.")
    assert "BR-235" in clean and "endereco" not in tipos


def test_sanitize_pii_known_names_token():
    clean, tipos = guardrails.sanitize_pii(
        "João da Silva quer financiamento", known_names=["João da Silva", "ab"])
    assert "João da Silva" not in clean and "{{PII:nome}}" in clean
    assert "nome" in tipos


def test_sanitize_pii_preserva_valores_monetarios_e_percentuais():
    clean, tipos = guardrails.sanitize_pii(
        "dívida de R$ 80.000 e garantia de 130%")
    assert "R$ 80.000" in clean and "130%" in clean and tipos == []


# ---- pseudonymize_pii / rehydrate_pii ---------------------------------------


def test_pseudonymize_recursivo_e_round_trip():
    orig = {
        "cnpj_ou_cpf": "11.222.333/0001-81",
        "participantes": [{"cpf": "123.456.789-09", "nome": "Fulano",
                           "funcao": "sócio"}],
        "municipio": "Palmas",
    }
    sanitized, mapping = guardrails.pseudonymize_pii(orig)
    assert sanitized["cnpj_ou_cpf"] == "{{PII:cnpj_ou_cpf}}"
    assert sanitized["participantes"][0]["cpf"] == "{{PII:participantes[0].cpf}}"
    assert sanitized["participantes"][0]["nome"] == "{{PII:participantes[0].nome}}"
    assert sanitized["participantes"][0]["funcao"] == "sócio"
    assert mapping["participantes[0].cpf"] == "123.456.789-09"

    texto = "Sócio {{PII:participantes[0].nome}}, doc {{PII:participantes[0].cpf}}."
    assert guardrails.rehydrate_pii(texto, mapping) == (
        "Sócio Fulano, doc 123.456.789-09.")


def test_pseudonymize_nao_muta_input():
    orig = {"email": "a@b.com", "participantes": [{"telefone": "63999991234"}]}
    guardrails.pseudonymize_pii(orig)
    assert orig["email"] == "a@b.com"
    assert orig["participantes"][0]["telefone"] == "63999991234"


# ---- fronteira :free ---------------------------------------------------------


def test_is_free_model_e_env():
    assert guardrails.is_free_model("vendor/x:free")
    assert guardrails.is_free_model("Vendor/X:FREE")
    assert not guardrails.is_free_model("openai/gpt-4o-mini")


def test_free_tier_pii_allowed_apenas_explicito(monkeypatch):
    assert not guardrails.free_tier_pii_allowed()
    monkeypatch.setenv("AI_ALLOW_FREE_TIER_PII", "sim")
    assert guardrails.free_tier_pii_allowed()


def test_interpretar_retorno_gestor_nao_envia_cpf_ao_bedrock(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    sent = []
    monkeypatch.setattr(aws_bedrock, "bedrock_configured", lambda: True)

    def _fake(messages, **kw):
        sent.append(messages)
        return json.dumps({"tipo": "informacao", "resumo": "ok"}), "bedrock:mock"

    monkeypatch.setattr(aws_bedrock, "invoke_bedrock_messages", _fake)
    out = ai_flows.interpretar_retorno_gestor(
        "Gestor João, CPF 123.456.789-09, informou recebimento do protocolo.", [])
    assert out is not None and out["tipo"] == "informacao"
    payload = json.dumps(sent, ensure_ascii=False)
    assert "123.456.789-09" not in payload


def test_interpretar_retorno_gestor_free_com_pii_nao_chama_httpx(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.delenv("AI_EXTRACT_MODEL", raising=False)
    monkeypatch.setattr(aws_bedrock, "bedrock_configured", lambda: False)
    called = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: called.append(1))
    out = ai_flows.interpretar_retorno_gestor("Retorno do CPF 123.456.789-09.", [])
    assert out is None and not called
    assert ai_flows.LLM_STATUS["error"] == "provedor :free bloqueado: PII detectada"


# ---- transcribe_audio ---------------------------------------------------------


def test_transcribe_audio_free_bloqueado_sem_httpx(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.delenv("AI_STT_MODEL", raising=False)  # default é :free
    called = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: called.append(1))
    assert audio_transcribe.transcribe_audio(b"RIFF....", "audio/wav") is None
    assert not called


def test_transcribe_audio_free_permitido_via_env(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.delenv("AI_STT_MODEL", raising=False)
    monkeypatch.setenv("AI_ALLOW_FREE_TIER_PII", "true")
    called = []

    def _post(url, **kw):
        called.append(kw.get("json"))
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": "ok"}}]},
        )

    monkeypatch.setattr(httpx, "post", _post)
    assert audio_transcribe.transcribe_audio(b"RIFF....", "audio/wav") == "ok"
    assert len(called) == 1


def test_transcribe_audio_modelo_pago_nao_bloqueia(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("AI_STT_MODEL", "vendor/omni-paid")
    called = []

    def _post(url, **kw):
        called.append(kw.get("json"))
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": "ok"}}]},
        )

    monkeypatch.setattr(httpx, "post", _post)
    assert audio_transcribe.transcribe_audio(b"RIFF....", "audio/wav") == "ok"
    assert len(called) == 1


# ---- Gemini direto e documento anexado ----------------------------------------

GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
_DOCS = [{"doc_id": "cnd", "nome": "Certidão", "orgao": "Receita"}]


@pytest.fixture
def ia(monkeypatch):
    """Provedor falso: guarda cada pedido e devolve um JSON vazio."""
    for nome in ("AI_GEMINI_PAGO", "OPENROUTER_BASE_URL", "AI_EXTRACT_MODEL", "AI_EXTRACT_MODEL_FALLBACKS",
                 "AI_STT_MODEL"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setattr(aws_bedrock, "bedrock_configured", lambda: False)
    monkeypatch.setitem(ai_flows.LLM_STATUS, "error", None)
    pedidos = []

    def _post(url, **kw):
        pedidos.append((url, kw))
        return SimpleNamespace(raise_for_status=lambda: None,
                               json=lambda: {"choices": [{"message": {"content": "{}"}}]})

    monkeypatch.setattr(httpx, "post", _post)
    return pedidos


def _gemini(monkeypatch, pago=None):
    monkeypatch.setenv("OPENROUTER_BASE_URL", GEMINI + "/")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "gemini-teste")
    monkeypatch.setenv("AI_EXTRACT_MODEL_FALLBACKS", "gemini-teste-2")
    if pago is not None:
        monkeypatch.setenv("AI_GEMINI_PAGO", pago)


@pytest.mark.parametrize("pago,gratuito", [(None, True), ("", True), ("nao", True), ("true", False), ("sim", False)])
def test_gemini_direto_e_gratuito_ate_declarar(monkeypatch, pago, gratuito):
    monkeypatch.delenv("AI_GEMINI_PAGO", raising=False)
    if pago is not None:
        monkeypatch.setenv("AI_GEMINI_PAGO", pago)
    assert guardrails.is_free_model("gemini-teste", GEMINI + "/chat/completions") is gratuito
    assert guardrails.is_free_model("gemini-teste", "https://GenerativeLanguage.googleapis.com:443/x") is gratuito


def test_outro_endereco_segue_a_regra_do_nome(monkeypatch):
    monkeypatch.setenv("AI_GEMINI_PAGO", "true")
    assert not guardrails.is_free_model("google/gemini-x", "https://openrouter.ai/api/v1/chat/completions")
    assert not guardrails.is_free_model("x", "https://generativelanguage.googleapis.com.exemplo.br/v1")
    assert guardrails.is_free_model("x:free", GEMINI)


def test_gemini_gratuito_nao_recebe_relato_com_cpf(monkeypatch, ia):
    _gemini(monkeypatch)
    assert ai_flows.interpretar_retorno_gestor("Retorno do CPF 123.456.789-09.", []) is None
    assert ai_flows.extract_with_llm("Meu CPF é 123.456.789-09 e faço queijo.") is None
    assert ia == []


def test_gemini_recebe_relato_sem_dado_pessoal(monkeypatch, ia):
    _gemini(monkeypatch)
    ai_flows.interpretar_retorno_gestor("O banco pediu a certidão.", [])
    url, kw = ia[0]
    assert url == GEMINI + "/chat/completions"
    assert kw["headers"]["Authorization"] == "Bearer k" and kw["json"]["model"] == "gemini-teste"


def test_gemini_gratuito_nao_recebe_audio(monkeypatch, ia):
    _gemini(monkeypatch)
    monkeypatch.setenv("AI_STT_MODEL", "gemini-teste")
    assert audio_transcribe.transcribe_audio(b"RIFF....", "audio/wav") is None
    assert ia == []


@pytest.mark.parametrize("gemini", [False, True])
def test_documento_nao_vai_a_provedor_gratuito(monkeypatch, ia, gemini):
    if gemini:
        _gemini(monkeypatch)   # sem Gemini vale o padrão do projeto, que é ":free"
    assert anexo_analise._classificar_texto("texto", _DOCS, "a.pdf") == (None, "")
    assert anexo_analise._classificar_imagem(b"x", "image/png", _DOCS, "a.png") == (None, "")
    assert capex_extract._extrair_via_texto("texto", "a.pdf") == (None, "")
    assert ia == [] and ai_flows.LLM_STATUS["error"] == anexo_analise.ERRO_GRATUITO


def test_documento_vai_a_provedor_pago_ou_liberado(monkeypatch, ia):
    _gemini(monkeypatch, pago="true")
    assert anexo_analise._classificar_texto("texto", _DOCS, "a.pdf") == ({}, "openrouter:gemini-teste")
    monkeypatch.delenv("AI_GEMINI_PAGO")
    monkeypatch.setenv("AI_ALLOW_FREE_TIER_PII", "true")
    assert anexo_analise._classificar_texto("texto", _DOCS, "a.pdf")[1] == "openrouter:gemini-teste"
    assert len(ia) == 2


def test_orcamento_recusado_nao_manda_tentar_de_novo(monkeypatch, ia):
    monkeypatch.setattr(anexo_analise, "_extrair_texto", lambda c, m: ("orçamento", "texto"))
    out = capex_extract.extrair_itens_capex(b"x", "application/pdf", "a.pdf")
    assert out["disponivel"] is False and ia == []
    assert "manualmente" in out["avisos"][0] and "tente novamente" not in out["avisos"][0]
