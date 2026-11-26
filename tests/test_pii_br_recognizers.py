"""FILA-PII-01 — Reconhecedores de PII brasileiro com dígito verificador.

Cobre os 11 casos do benchmark Presidio de fábrica (docs/AGENDA-PESQUISA
-2026-11-26.md): CPF/CNPJ com e sem pontuação, placa Mercosul, telefone,
e-mail, CEP, RG, cartão e nome — todos detectados, classificados no tipo
correto (sem reclassificação RG→PERSON / cartão→LOCATION como no Presidio)
e sem falsos negativos. Inclui CNH e PIS/PASEP, cofre efêmero de tokens
(``PiiTokenVault``) com re-hidratação local e a fronteira ``:free``.
"""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

import httpx
import pytest

from src import ai_flows, aws_bedrock, guardrails, pii_recognizers

detect_pii = pii_recognizers.detect_pii
PiiTokenVault = pii_recognizers.PiiTokenVault


@pytest.fixture(autouse=True)
def _no_free_tier_pii(monkeypatch):
    monkeypatch.delenv("AI_ALLOW_FREE_TIER_PII", raising=False)


# ---- Os 11 casos do benchmark (com e sem pontuação) -------------------------

# (texto portador, tipo esperado, trecho esperado)
BENCHMARK_CASES = [
    ("Informei meu CPF 529.982.247-25 no atendimento", "cpf", "529.982.247-25"),
    ("Informei meu CPF 52998224725 no atendimento", "cpf", "52998224725"),
    ("A empresa tem CNPJ 11.222.333/0001-81", "cnpj", "11.222.333/0001-81"),
    ("A empresa tem CNPJ 11222333000181", "cnpj", "11222333000181"),
    ("A caminhonete de placa BRA2E19 chegou", "placa", "BRA2E19"),
    ("Pode ligar para (54) 99251-3223", "phone", "(54) 99251-3223"),
    ("Escreve para joao.silva@fazenda.com.br", "email", "joao.silva@fazenda.com.br"),
    ("O CEP da fazenda é 95020-000", "cep", "95020-000"),
    ("Apresentou o RG 12.345.678-9", "rg", "12.345.678-9"),
    ("Pagou no cartão 4111 1111 1111 1111", "cartao", "4111 1111 1111 1111"),
]


@pytest.mark.parametrize("texto,tipo,trecho", BENCHMARK_CASES,
                         ids=[c[1] for c in BENCHMARK_CASES])
def test_benchmark_11_detecta_tipo_e_mascara(texto, tipo, trecho):
    """11/11 casos BR: detecta, classifica no tipo certo e mascara o trecho."""
    hits = detect_pii(texto)
    assert len(hits) == 1, f"hits: {[(h.tipo, h.trecho) for h in hits]}"
    assert hits[0].tipo == tipo and trecho in hits[0].trecho
    clean, tipos = guardrails.sanitize_pii(texto)
    assert trecho not in clean and tipos == [tipo]


def test_benchmark_nome_via_known_names():
    clean, tipos = guardrails.sanitize_pii(
        "José Ferreira pediu avaliação", known_names=["José Ferreira"])
    assert "José Ferreira" not in clean and "{{PII:nome}}" in clean
    assert tipos == ["nome"]


# ---- CNH e PIS/PASEP (extensão do benchmark) --------------------------------


@pytest.mark.parametrize("texto,tipo,trecho", [
    ("Minha CNH é 04397322870", "cnh", "04397322870"),
    ("documento 04335306432 anexado", "cnh", "04335306432"),
    ("PIS 170.33259.50-4 do funcionário", "pis", "170.33259.50-4"),
    ("PIS 107.57995.75-3 do funcionário", "pis", "107.57995.75-3"),
    ("NIT 17033259504", "pis", "17033259504"),
])
def test_cnh_e_pis_com_e_sem_pontuacao(texto, tipo, trecho):
    hits = detect_pii(texto)
    assert len(hits) == 1 and hits[0].tipo == tipo and hits[0].trecho == trecho
    clean, tipos = guardrails.sanitize_pii(texto)
    assert trecho not in clean and tipos == [tipo]


# ---- Sem falso negativo nem reclassificação ---------------------------------


def test_corrida_11_digitos_invalida_nao_e_documento():
    """11 dígitos sem DV válido em nenhum esquema não é documento."""
    assert detect_pii("protocolo 12345678901 registrado") == []


def test_corrida_11_digitos_classifica_pelo_dv_nao_pela_ordem():
    """52998224726 não é CPF (DV errado) mas É PIS válido — o dígito
    verificador, não a ordem dos regexes, decide o tipo (anti-reclassificação)."""
    hits = detect_pii("matrícula 52998224726 no sistema")
    assert [h.tipo for h in hits] == ["pis"]


def test_corrida_14_digitos_invalida_nao_e_cnpj():
    assert detect_pii("pedido 11222333000182 emitido") == []


def test_documento_pontuado_com_dv_invalido_ainda_mascara():
    """Formato pontuado é evidência suficiente (typo de doc real é sensível)."""
    hits = detect_pii("CPF 529.982.247-26 informado")
    assert len(hits) == 1 and hits[0].tipo == "cpf"


def test_cartao_16_digitos_nus_sem_luhn_nao_detecta():
    assert detect_pii("código 4111111111111112 aqui") == []


def test_cartao_agrupado_sem_luhn_ainda_mascara():
    """Sequência 4×4 pontuada é evidência suficiente — typo de cartão real
    ainda é dado sensível (lado seguro da LGPD)."""
    hits = detect_pii("código 4111 1111 1111 1112 aqui")
    assert [h.tipo for h in hits] == ["cartao"]


def test_telefone_nao_reclassifica_como_cep_ou_pis():
    hits = detect_pii("ligar (54) 99251-3223 depois")
    assert [h.tipo for h in hits] == ["phone"]


def test_ambiguidade_cnh_pis_resolve_por_contexto():
    """02650306461 valida como CNH e PIS: contexto desempata, sem contexto a
    prioridade determinística do registro decide (PIS > CNH)."""
    hits = detect_pii("anexei 02650306461 no dossiê")
    assert len(hits) == 1 and hits[0].tipo == "pis"
    hits_ctx = detect_pii("minha CNH é 02650306461")
    assert len(hits_ctx) == 1 and hits_ctx[0].tipo == "cnh"


def test_fno_2026_nao_e_placa():
    """Marcos normativos 'FNO 2026'/'LC 214/2025' não são placa antiga."""
    assert detect_pii("Programação FNO 2026 e LC 214/2025") == []


def test_protocolo_hifenizado_nao_e_placa_antiga():
    """'FNO-2026-777' colide com o formato LLL-NNNN — sem contexto não é placa
    (regressão: bloqueava :free no fluxo interpretar_retorno_gestor)."""
    assert detect_pii("Protocolo FNO-2026-777 despachado") == []


def test_placa_antiga_detecta_com_contexto():
    hits = detect_pii("a placa do carro é ABC-1234")
    assert len(hits) == 1 and hits[0].tipo == "placa" and "ABC-1234" in hits[0].trecho


def test_valores_monetarios_e_protocolos_preservados():
    for texto in (
        "financiamento de 1234567890 reais",
        "dívida de R$ 80.000 e garantia de 130%",
        "A Rodovia BR-235 liga Palmas a Araguaína.",
    ):
        clean, tipos = guardrails.sanitize_pii(texto)
        assert clean == texto and tipos == []


def test_multiplas_piis_no_mesmo_texto_tipos_corretos():
    clean, tipos = guardrails.sanitize_pii(
        "Sócio CPF 529.982.247-25, empresa 11.222.333/0001-81, "
        "fone (63) 98450-5563")
    assert set(tipos) == {"cpf", "cnpj", "phone"}
    for segredo in ("529.982.247-25", "11.222.333/0001-81", "(63) 98450-5563"):
        assert segredo not in clean


# ---- PiiTokenVault — cofre efêmero + re-hidratação local ---------------------


def test_vault_mascara_com_tokens_nao_adivinhaveis_e_reidrata():
    v = PiiTokenVault()
    masked, tipos = v.mask_text("CPF 529.982.247-25 do titular")
    assert tipos == ["cpf"]
    assert "529.982.247-25" not in masked
    tokens = re.findall(r"\{\{PII:[a-z_]+\.[0-9a-f]{8}\}\}", masked)
    assert len(tokens) == 1
    assert v.rehydrate(masked) == "CPF 529.982.247-25 do titular"


def test_vault_tokens_unicos_por_registro_e_descarte():
    v = PiiTokenVault()
    t1 = v.register("cpf", "529.982.247-25")
    t2 = v.register("cpf", "529.982.247-25")
    assert t1 != t2 and v.size == 2
    v.discard()
    assert v.size == 0
    assert v.rehydrate(f"doc {t1}") == f"doc {t1}"  # fail-visible, não inventa


def test_sanitize_pii_com_vault_preserva_tipos():
    v = PiiTokenVault()
    clean, tipos = guardrails.sanitize_pii(
        "CNPJ 11222333000181 e CEP 95020-000", vault=v)
    assert tipos == ["cnpj", "cep"] and v.size == 2
    assert "11222333000181" not in clean and "95020-000" not in clean
    assert "{{PII:cnpj." in clean and "{{PII:cep." in clean


def test_vault_tokens_compativeis_com_token_re():
    """Tokens do cofre seguem a gramática {{PII:…}} do bind/scan — não viram
    leak numérico nem quebram a validação de tokens do polish."""
    v = PiiTokenVault()
    masked, _ = v.mask_text("cartão 4111 1111 1111 1111 usado")
    assert guardrails.scan_numeric_leaks(masked) == []
    m = guardrails.TOKEN_RE.search(masked)
    assert m and m.group(1) == "PII"


# ---- Fronteira :free e re-hidratação no pipeline ----------------------------


def test_interpretar_gestor_novo_tipo_pii_bloqueia_free(monkeypatch):
    """CNH/placa/cartão também disparam o bloqueio :free com PII."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.delenv("AI_EXTRACT_MODEL", raising=False)
    monkeypatch.delenv("AI_EXTRACT_MODEL_FALLBACKS", raising=False)
    monkeypatch.setattr(aws_bedrock, "bedrock_configured", lambda: False)
    called = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: called.append(1))
    out = ai_flows.interpretar_retorno_gestor(
        "Gestor informou a CNH 04397322870 e a placa BRA2E19.", [])
    assert out is None and not called
    assert ai_flows.LLM_STATUS["error"] == "provedor :free bloqueado: PII detectada"


def test_interpretar_gestor_reidrata_resumo_local(monkeypatch):
    """O LLM só vê tokens; o resumo devolvido ao operador sai reidratado."""
    monkeypatch.setattr(aws_bedrock, "bedrock_configured", lambda: True)
    sent = []

    def _fake(messages, **kw):
        sent.append(messages)
        user = messages[-1]["content"]
        token = re.search(r"\{\{PII:cpf\.[0-9a-f]{8}\}\}", user)
        assert token, f"LLM viu texto sem token de cofre: {user!r}"
        return json.dumps({
            "tipo": "informacao",
            "resumo": f"Recebido do titular {token.group(0)} o protocolo.",
        }), "bedrock:mock"

    monkeypatch.setattr(aws_bedrock, "invoke_bedrock_messages", _fake)
    out = ai_flows.interpretar_retorno_gestor(
        "Gestor João, CPF 529.982.247-25, informou recebimento.", [])
    assert out is not None and out["tipo"] == "informacao"
    assert "529.982.247-25" in out["resumo"]
    assert "529.982.247-25" not in json.dumps(sent, ensure_ascii=False)


def test_extract_llm_mascara_novos_tipos_pii_no_prompt(monkeypatch):
    """CNH/placa/cartão (tipos novos) também são mascarados na fronteira
    irreversível do extrator — o provider nunca vê o valor."""
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_REGION",
              "AWS_BEDROCK_ENABLED", "AWS_BEDROCK_GUARDRAIL_ID",
              "AWS_BEDROCK_GUARDRAIL_VERSION"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("AI_EXTRACT_MODEL_FALLBACKS", "")
    monkeypatch.setattr(aws_bedrock, "bedrock_configured", lambda: False)
    sent = {}

    def _post(url, headers=None, json=None, timeout=None):  # noqa: A002
        sent["m"] = json["messages"]
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {
                "content": '{"produto_principal":"queijo"}'}}]},
        )

    monkeypatch.setattr(httpx, "post", _post)
    ai_flows.extract_with_llm(
        "CNH 04397322870, placa BRA2E19, produzo queijo em Palmas")
    enviado = json.dumps(sent.get("m", []), ensure_ascii=False)
    assert "04397322870" not in enviado and "BRA2E19" not in enviado
    assert "[cnh_removida]" in enviado and "[placa_removida]" in enviado
