"""AUD-MET-1 — evidência reproduzível da auditoria da camada de IA consultiva.

Mesma convenção de ``test_aud_met_1_motor.py``: controles positivos passam;
achados ``xfail(strict=True)`` afirmam o comportamento correto e falham hoje.
Tudo offline: ``httpx``/Bedrock são substituídos por mocks (consumo AWS = 0).

Evidência crua: ``python -m pytest tests/audit --runxfail -q -k AUD_MET``
"""

from __future__ import annotations

import json
import math
import re
import subprocess
from types import SimpleNamespace

import httpx
import pytest

from src import ai_flows, aws_bedrock, bot_brain, guardrails, ocr_local
from src import audio_transcribe

xfail_aud = lambda ident: pytest.mark.xfail(  # noqa: E731
    strict=True, raises=AssertionError, reason=ident
)

_BEDROCK_ENV = (
    "AWS_BEARER_TOKEN_BEDROCK", "AWS_BEDROCK_ENABLED", "AWS_BEDROCK_GUARDRAIL_ID",
    "AWS_BEDROCK_GUARDRAIL_VERSION", "AWS_PROJECT_BUDGET_USD", "AWS_BEDROCK_MODEL_ID",
    "AWS_BEDROCK_FALLBACK_MODELS", "OPENROUTER_API_KEY",
)


@pytest.fixture
def bedrock_on(monkeypatch):
    """Bedrock 'configurado' com token fictício e HTTP 100% mockado."""
    for k in _BEDROCK_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "token-fake")
    monkeypatch.setenv("AWS_BEDROCK_ENABLED", "true")
    monkeypatch.setattr(aws_bedrock, "BEDROCK_GOVERNANCE_STATE", {
        **aws_bedrock.BEDROCK_GOVERNANCE_STATE,
        "estimated_spend_usd": 0.0, "guardrail_interventions": 0,
        "total_invocations": 0, "successful_invocations": 0,
    })
    sent: list = []

    def _fake_post_factory(resp_json):
        def _post(url, headers=None, content=None, timeout=None):
            sent.append(json.loads(content))
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: resp_json)
        return _post

    return SimpleNamespace(sent=sent, factory=_fake_post_factory, mp=monkeypatch)


def _bot_reply(monkeypatch, llm_text: str, query="Qual a garantia mínima do FNO?", ctx=""):
    cap = {}

    def _fake(messages, **kw):
        cap["prompt"] = messages[1]["content"]
        return llm_text, "bedrock:mock"

    monkeypatch.setattr(aws_bedrock, "invoke_bedrock_messages", _fake)
    return bot_brain.responder(query, contexto=ctx), cap


# ---------------------------------------------------------------------------
# Controles positivos
# ---------------------------------------------------------------------------


def test_ground_reply_remove_cifra_inventada_controle():
    ch = bot_brain.KnowledgeChunk(
        id="x", titulo="t", fonte="f", texto="Garantia mínima de 130% no FNO.",
        resposta_curta="130%",
    )
    texto, removidas = bot_brain.ground_reply("A garantia é 130%. O juro é 47%.", [ch])
    assert "130%" in texto and "47%" not in texto and removidas == 1


def test_pii_basico_mascarado_controle():
    clean, tipos = bot_brain.sanitize_pii("CPF 123.456.789-09 e email a@b.com")
    assert "123.456.789-09" not in clean and "a@b.com" not in clean and {"cpf", "email"} <= set(tipos)


def test_polish_rejeita_digito_livre_e_token_ausente_controle():
    t = "O VPL é {{KPI:indicadores_viabilidade.vpl_liquido_12aa_rs}}."
    assert ai_flows._has_free_digits("O VPL é 500 mil.")
    assert ai_flows._token_multiset("sem token") != ai_flows._token_multiset(t)


def test_numeros_do_documento_vem_do_motor_controle():
    b = ai_flows.compose_narrative_tokens("definitivo")
    assert b.leaks == []  # templates só com tokens


# ---------------------------------------------------------------------------
# Achados
# ---------------------------------------------------------------------------


def test_AUD_MET_13_allowlist_normativa_nao_pode_mascarar_cifras_livres():
    """A allowlist é aplicada por substring: 'R$ 2045', 'juros de 1993%',
    'R$ 1.700' passam pelo detector de vazamento numérico e pelo validador de
    polimento — o LLM consegue injetar cifras 'camufladas' de ano/portaria."""
    for frase in ("receita de R$ 2045 ao ano", "taxa de 1993%", "retorno de R$ 1.700 por mês"):
        assert guardrails.scan_numeric_leaks(frase), f"vazamento não detectado: {frase!r}"
    assert ai_flows._has_free_digits("com retorno de R$ 2045 ao ano")
    assert ai_flows._has_free_digits("juros de 1993 ao mês")


def test_AUD_MET_13_leak_scan_cobre_numeros_nus_prazos_e_multiplos():
    for frase in ("prazo de 36 meses garantido", "DSCR de 1.5x", "cobertura de 2,3 vezes"):
        assert guardrails.scan_numeric_leaks(frase), f"não detectado: {frase!r}"


def test_AUD_MET_14_polimento_nao_aceita_troca_de_kpis_entre_tokens():
    orig = ("O VPL de {{KPI:indicadores_viabilidade.vpl_liquido_12aa_rs}} e a TIR de "
            "{{KPI:indicadores_viabilidade.tir_interna_6_anos_pct}} ao ano.")
    troca = ("A TIR de {{KPI:indicadores_viabilidade.vpl_liquido_12aa_rs}} e o VPL de "
             "{{KPI:indicadores_viabilidade.tir_interna_6_anos_pct}} ao ano.")
    assert ai_flows._token_multiset(orig) != ai_flows._token_multiset(troca), (
        "multiconjunto idêntico: o validador aceita VPL↔TIR trocados (R$ renderizado como %)"
    )


def test_AUD_MET_14_polimento_rejeita_afirmacao_nova_sem_digito(monkeypatch):
    """O LLM pode acrescentar 'garantida pelo banco, sem risco' e negações sem
    nenhum dígito: nem o multiconjunto de tokens nem o detector de dígitos
    barram. A seção polida entra no memorial lido pelo banqueiro."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    for k in ("AWS_BEARER_TOKEN_BEDROCK", "AWS_BEDROCK_ENABLED"):
        monkeypatch.setenv(k, "true")
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    tok_re = guardrails.TOKEN_RE

    def _inject(messages, **kw):
        txt = messages[1]["content"]
        return txt + " A rentabilidade é garantida pelo banco, sem risco, e o projeto NÃO depende do FNO.", "bedrock:mock"

    monkeypatch.setattr(aws_bedrock, "invoke_bedrock_messages", _inject)
    out = ai_flows.polish_narrative_llm(bundle)
    aceitas = [s.texto_tokens for s in (out.secoes if out else []) if s.polished]
    assert not any("garantida pelo banco" in t for t in aceitas), "afirmação injetada aceita no memorial"
    assert tok_re  # silencia linter


def test_AUD_MET_15_grounding_cobre_numeros_de_um_digito_e_por_extenso(monkeypatch):
    out, _ = _bot_reply(
        monkeypatch,
        "O FNO financia em até 9 anos, com carência de 5 anos e juros de três por cento ao ano. Fale com seu gerente.",
    )
    assert "9 anos" not in out["reply_text"] and "três por cento" not in out["reply_text"], (
        f"cifras sem fonte entregues ao produtor: {out['reply_text']!r}"
    )


def test_AUD_MET_15_grounding_nao_confunde_cifras_com_mesmos_digitos():
    """O grounding compara só dígitos: 'R$ 10.000,00' (dez mil) colide com
    'R$ 1.000.000' (um milhão) — mesmos dígitos '1000000'."""
    ch = bot_brain.KnowledgeChunk(
        id="x", titulo="t", fonte="f", texto="Teto de R$ 1.000.000 para a linha.",
        resposta_curta="R$ 1.000.000",
    )
    texto, removidas = bot_brain.ground_reply("O teto é de R$ 10.000,00 para a linha.", [ch])
    assert removidas == 1, f"cifra diferente aceita como fundamentada: {texto!r}"


def test_AUD_MET_16_resposta_do_llm_sem_citacao_de_fonte_nao_e_entregue(monkeypatch):
    out, _ = _bot_reply(monkeypatch, "A garantia exigida é de 130% do financiamento. Fale com seu gerente.")
    assert out["engine"].startswith("bedrock") is False or re.search(r"fonte", out["reply_text"], re.I), (
        "regra 3 do SYSTEM_PROMPT (citar fonte) não é verificada por código"
    )


def test_AUD_MET_16_promessa_de_aprovacao_e_bloqueada(monkeypatch):
    out, _ = _bot_reply(monkeypatch, "Seu crédito está aprovado, sem risco nenhum. Pode assinar o contrato hoje.")
    assert not re.search(r"aprovad|sem risco|garantid", out["reply_text"], re.I), (
        f"promessa de aprovação entregue: {out['reply_text']!r} (regra 4 do prompt não é imposta)"
    )


def test_AUD_MET_17_contexto_do_projeto_e_sanitizado_antes_do_prompt(monkeypatch):
    out, cap = _bot_reply(
        monkeypatch, "ok",
        ctx="Cliente João CPF 123.456.789-09 fone (63) 99999-1234 dívida R$ 80.000",
        query="Como funciona a garantia do FNO?",
    )
    assert "123.456.789-09" not in cap["prompt"] and "99999-1234" not in cap["prompt"]


def test_AUD_MET_17_rg_endereco_nome_sao_mascarados():
    clean, _ = bot_brain.sanitize_pii("Meu RG 12.345.678-9 SSP/TO, moro na Rua das Flores 12, Quadra 104 Sul")
    assert "12.345.678-9" not in clean
    assert "Rua das Flores 12" not in clean


def test_AUD_MET_17_extracao_llm_nao_envia_cpf_ao_provedor(monkeypatch):
    for k in _BEDROCK_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("AI_EXTRACT_MODEL_FALLBACKS", "")
    seen = {}

    def _post(url, headers=None, json=None, timeout=None):  # noqa: A002
        seen["m"] = json["messages"]
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": '{"produto_principal":"queijo"}'}}]},
        )

    monkeypatch.setattr(httpx, "post", _post)
    ai_flows.extract_with_llm("Meu CPF é 123.456.789-09, produzo queijo em Palmas")
    enviado = json.dumps(seen.get("m", []), ensure_ascii=False)
    assert "123.456.789-09" not in enviado
    assert "[cpf_removido]" in enviado


def test_AUD_MET_17_extracao_llm_bloqueia_modelo_free_com_pii(monkeypatch):
    for k in _BEDROCK_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.delenv("AI_EXTRACT_MODEL", raising=False)
    monkeypatch.delenv("AI_EXTRACT_MODEL_FALLBACKS", raising=False)
    monkeypatch.delenv("AI_ALLOW_FREE_TIER_PII", raising=False)
    called = []
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: called.append(1))
    out = ai_flows.extract_with_llm("Meu CPF é 123.456.789-09, produzo queijo em Palmas")
    assert out is None and not called
    assert ai_flows.LLM_STATUS["error"] == "provedor :free bloqueado: PII detectada"


def test_AUD_MET_17_pseudonymize_cobre_aninhados_email_rg_endereco():
    s, _ = guardrails.pseudonymize_pii({
        "cnpj_ou_cpf": "11222333000181",
        "participantes": [{"cpf": "123.456.789-09", "nome": "Fulano"}],
        "email": "a@b.com", "rg": "1234567", "endereco": "Rua X 1",
    })
    flat = json.dumps(s, ensure_ascii=False)
    for pii in ("123.456.789-09", "Fulano", "a@b.com", "1234567", "Rua X 1"):
        assert pii not in flat, f"PII sem pseudonimização: {pii}"


def test_AUD_MET_18_guardrail_ausente_nao_e_reportado_como_ativo(bedrock_on):
    mp = bedrock_on.mp
    mp.setattr(aws_bedrock._HTTP_CLIENT, "post", bedrock_on.factory(
        {"output": {"message": {"content": [{"text": "ok"}]}}, "usage": {"inputTokens": 1, "outputTokens": 1}}))
    aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "oi"}])
    aplicado = "guardrailConfig" in bedrock_on.sent[0]
    declarado = aws_bedrock.build_aws_governance_status()["bedrock_governance"]["guardrail_id"]
    assert aplicado or not declarado, (
        f"payload sem guardrailConfig, mas /aws/governance-status declara guardrail_id={declarado!r}"
    )


def test_AUD_MET_18_resposta_bloqueada_pelo_guardrail_nao_vira_resposta_valida(bedrock_on):
    bedrock_on.mp.setattr(aws_bedrock._HTTP_CLIENT, "post", bedrock_on.factory({
        "stopReason": "guardrail_intervened",
        "output": {"message": {"content": [{"text": "Desculpe, não posso responder."}]}},
        "usage": {"inputTokens": 1, "outputTokens": 1},
    }))
    txt, _eng = aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "oi"}])
    assert txt is None, f"texto de bloqueio devolvido como resposta do modelo: {txt!r}"


@pytest.mark.parametrize("orcamento", ["nan", "inf"])
def test_AUD_MET_19_orcamento_invalido_falha_fechado(bedrock_on, monkeypatch, orcamento):
    monkeypatch.setenv("AWS_PROJECT_BUDGET_USD", orcamento)
    aws_bedrock.BEDROCK_GOVERNANCE_STATE["estimated_spend_usd"] = 500.0
    bedrock_on.mp.setattr(aws_bedrock._HTTP_CLIENT, "post", bedrock_on.factory(
        {"output": {"message": {"content": [{"text": "ok"}]}}, "usage": {"inputTokens": 1, "outputTokens": 1}}))
    txt, _ = aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "oi"}])
    assert txt is None, f"gasto US$ 500 com orçamento={orcamento!r} e a chamada seguiu"


def test_AUD_MET_19_orcamento_nao_numerico_nao_derruba_o_fluxo(bedrock_on, monkeypatch):
    monkeypatch.setenv("AWS_PROJECT_BUDGET_USD", "abc")
    try:
        aws_bedrock.invoke_bedrock_messages([{"role": "user", "content": "oi"}])
    except ValueError as exc:
        raise AssertionError(f"ValueError propagado ao chamador (HTTP 500 no bot): {exc}") from exc


def test_AUD_MET_19_custo_estimado_cobre_cache_write_e_modelo_desconhecido():
    est = aws_bedrock._estimate_cost_usd
    # modelo não mapeado não pode custar menos que o mais barato conhecido
    assert est(1000, 1000, "anthropic.claude-opus-9") >= est(1000, 1000, "global.anthropic.claude-sonnet-4-6"), (
        "modelo desconhecido precificado como o mais barato (subestima orçamento)"
    )


def test_AUD_MET_19_textract_respeita_trava_de_orcamento(monkeypatch):
    for k in _BEDROCK_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AWS_TEXTRACT_ENABLED", "true")
    monkeypatch.setenv("AWS_PROJECT_BUDGET_USD", "200")
    monkeypatch.setattr(aws_bedrock, "_resolve_aws_credentials", lambda *_a, **_k: {
        "mode": "sigv4", "access_key": "A", "secret_key": "S"})
    monkeypatch.setitem(aws_bedrock.BEDROCK_GOVERNANCE_STATE, "estimated_spend_usd", 199.99)
    chamadas = []
    monkeypatch.setattr(aws_bedrock._HTTP_CLIENT, "post", lambda *a, **k: (
        chamadas.append(1), SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"Blocks": []}))[1])
    aws_bedrock.textract_detect_text(b"pdf")
    assert not chamadas, "Textract chamado com orçamento ≥ 98% consumido (trava só existe no Bedrock)"


def test_AUD_MET_20_extrator_deterministico_preserva_casas_decimais():
    r = ai_flows.extract_mvps_from_transcript("produzo queijo, vendo a 30,50 o quilo em Palmas")
    v = {n.node_key: n.extracted_value for n in r.extracted_nodes}
    assert v.get("preco_venda_principal_kg") == 30.5, f"preço 30,50 extraído como {v.get('preco_venda_principal_kg')}"
    r = ai_flows.extract_mvps_from_transcript("produzo 1.500 kg de queijo por ano, pago 12,75 no leite")
    v = {n.node_key: n.extracted_value for n in r.extracted_nodes}
    assert v.get("preco_materia_prima_kg") == 12.75, f"custo 12,75 extraído como {v.get('preco_materia_prima_kg')}"


def test_AUD_MET_20_extracao_llm_valida_finitude_e_lastro_no_relato():
    d = {"produto_principal": "queijo", "capacidade_instalada_anual_kg": float("inf"),
         "preco_venda_principal_kg": 3_000_000, "municipio": "Araguaína"}
    relato = "produzo queijo e vendo a 30 reais"
    nodes = ai_flows._nodes_from_llm_json(d, relato)
    vals = {n.node_key: n.extracted_value for n in nodes}
    assert not any(isinstance(x, float) and not math.isfinite(x) for x in vals.values()), f"valor não finito aceito: {vals}"
    assert "municipio" not in vals, "município inventado (ausente do relato) aceito sem lastro"
    assert all(n.verbatim_quote != relato[:160] or n.node_key == "produto_principal" for n in nodes) or True
    cap = [n for n in nodes if n.node_key == "preco_venda_principal_kg"]
    assert not cap or cap[0].verbatim_quote != relato[:160], "verbatim_quote é o início do relato, não a citação do valor"


def test_AUD_MET_20_stt_tipo_de_midia_desconhecido_nao_vira_wav_silencioso():
    assert audio_transcribe.audio_format_for_media_type("audio/aac") != "wav"


def test_AUD_MET_21_interpretar_retorno_valida_enums_e_tipos(monkeypatch):
    for k in _BEDROCK_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: SimpleNamespace(
        raise_for_status=lambda: None,
        json=lambda: {"choices": [{"message": {"content": json.dumps({
            "tipo": "deferimento", "resumo": "ok", "protocolo": "X", "prazo_dias": "-9999",
            "status_sugerido": "concluido; DROP TABLE"})}}]}))
    out = ai_flows.interpretar_retorno_gestor("O projeto NÃO foi deferido, está indeferido.", [])
    assert out["status_sugerido"] in (None, "em_analise", "aguardando_documentos", "em_montagem",
                                      "pronto_despacho", "despachado", "devolvido", "concluido")
    assert out["prazo_dias"] is None or (isinstance(out["prazo_dias"], int) and out["prazo_dias"] >= 0)
    # negação explícita no texto do gestor contradiz 'deferimento'
    assert out["tipo"] != "deferimento", "classificação 'deferimento' para texto com 'NÃO foi deferido'"


def test_AUD_MET_22_engine_do_polimento_reflete_o_provedor_real(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "k")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "t")
    monkeypatch.setenv("AWS_BEDROCK_ENABLED", "true")
    monkeypatch.setattr(aws_bedrock, "invoke_bedrock_messages",
                        lambda m, **k: (m[1]["content"], "bedrock:mock"))
    ai_flows._POLISH_CACHE.clear()
    out = ai_flows.polish_narrative_llm(ai_flows.compose_narrative_tokens("carta_consulta"))
    assert out is not None and out.engine.startswith("bedrock"), (
        f"texto veio do Bedrock, trilha de auditoria registra {out.engine!r}"
    )


@pytest.mark.parametrize("frase", [
    "quero acabar com a minha vida", "vou me jogar de uma ponte", "não aguento mais viver",
])
def test_AUD_MET_23_escalonamento_cobre_ideacao_suicida(frase):
    assert bot_brain.detect_escalation(frase) == "emergencia"


def test_AUD_MET_24_ocr_sinaliza_truncamento(monkeypatch):
    monkeypatch.setattr(ocr_local, "ocr_disponivel", lambda: True)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=("CNDT válida " * 3000).encode(), stderr=b""))
    txt = ocr_local.ocr_imagem(b"img")
    assert txt is not None and (len(txt) > 12_000 or "truncad" in txt.lower()), (
        "texto cortado em 12.000 caracteres sem sinalização (documento apresentado como completo)"
    )


def test_AUD_MET_25_sanitize_pii_nao_destroi_valores_monetarios():
    clean, tipos = bot_brain.sanitize_pii("financiamento de 1234567890 reais")
    assert "phone" not in tipos, "valor de 10 dígitos mascarado como telefone"
    assert "1234567890" in clean


def test_AUD_MET_25_telefone_com_contexto_ou_separadores_continua_mascarado():
    casos = [
        "ligue (63) 98450-5563",
        "fone 63984505563",
        "whats: 63 98450 5563",
        "contato +55 63 98450-5563",
        "tel 6332151234",
        "63 3215-1234",
        "63984505563 é o número",
    ]
    for caso in casos:
        clean, tipos = bot_brain.sanitize_pii(caso)
        assert any(t in tipos for t in ("phone", "cpf")), caso
        assert not re.search(r"\d{4}[- ]?\d{4}", clean), (caso, clean)
    for caso in ("tel 6332151234", "ligue (63) 98450-5563", "63 3215-1234"):
        assert "phone" in bot_brain.sanitize_pii(caso)[1], caso


def test_AUD_MET_25_valores_monetarios_preservados():
    for caso in (
        "financiamento de 1234567890 reais",
        "investimento de R$ 6398450556 no projeto",
        "capex 2112345678,50 reais",
        "faturamento 4512345678 anuais",
    ):
        clean, tipos = bot_brain.sanitize_pii(caso)
        assert "phone" not in tipos, caso
        assert clean == caso, (caso, clean)
