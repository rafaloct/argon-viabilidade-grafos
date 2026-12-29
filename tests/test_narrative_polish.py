"""Testes do polimento LLM do memorial técnico (polish_narrative_llm).

Invariante inviolável: nenhuma cifra impressa pode ter origem LLM — o polimento
só reescreve conectivos e o conjunto de tokens {{NODE:}}/{{KPI:}} é preservado.
Fallback é por seção: seção reprovada mantém a prosa determinística.
"""

import dataclasses
import re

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


_BENIGN_PREFIX = "Do ponto de vista da análise, "


def _polish_ok(*a, **kw):
    """Polimento bem comportado: prefixa conectivo bancário, preserva tokens."""
    original = kw["json"]["messages"][1]["content"]
    return _fake_response(_BENIGN_PREFIX + original)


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
        assert _BENIGN_PREFIX in s.texto_tokens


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


def test_polish_rejects_kpi_label_swap(monkeypatch):
    """AUD-MET-14: trocar o substantivo que precede cada token (VPL↔TIR)
    mantém o multiconjunto de (kind,key) — deve ser rejeitado pelo rótulo."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _swap_labels(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        if "capacidade" in original or "ICSD" in original:
            cand = original.replace("O VPL a", "A TIR a").replace(
                "com TIR de", "com VPL de"
            )
            return _fake_response(cand)
        return _fake_response(_BENIGN_PREFIX + original)

    monkeypatch.setattr("httpx.post", _swap_labels)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    out = ai_flows.polish_narrative_llm(bundle)

    assert out is not None
    by_id = {s.secao_id: s for s in out.secoes}
    orig = {s.secao_id: s.texto_tokens for s in bundle.secoes}
    assert by_id["capacidade_pagamento"].polished is False
    assert by_id["capacidade_pagamento"].texto_tokens == orig["capacidade_pagamento"]


def test_polish_rejects_garantia_sem_risco_injection(monkeypatch):
    """Afirmação nova sem dígito ('garantida pelo banco, sem risco') → rejeitada."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(
        "httpx.post",
        lambda *a, **kw: _fake_response(
            kw["json"]["messages"][1]["content"]
            + " A rentabilidade é garantida pelo banco, sem risco."
        ),
    )
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    out = ai_flows.polish_narrative_llm(bundle)
    assert out is None or all(
        "garantida pelo banco" not in s.texto_tokens for s in out.secoes
    )


def test_polish_rejects_token_reorder(monkeypatch):
    """Mesma sequência de tokens exigida: reordenar tokens → rejeita."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _reorder(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        if "ICSD" in original:
            toks = list(guardrails.TOKEN_RE.finditer(original))
            assert len(toks) >= 2
            t1, t2 = toks[-2], toks[-1]
            cand = (
                original[: t1.start()] + t2.group(0) + " "
                + original[t1.end(): t2.start()] + t1.group(0)
                + original[t2.end():]
            )
            return _fake_response(cand)
        return _fake_response(_BENIGN_PREFIX + original)

    monkeypatch.setattr("httpx.post", _reorder)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    out = ai_flows.polish_narrative_llm(bundle)

    assert out is not None
    by_id = {s.secao_id: s for s in out.secoes}
    assert by_id["capacidade_pagamento"].polished is False


def test_polish_rejects_growth_over_15pct(monkeypatch):
    """Frase longa neutra (sem modal, sem dígito) estourando +15% → rejeita."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _grow(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        # repete vocabulário já presente: só estoura a regra de comprimento
        extra = " " + " ".join(["desenvolvimento regional produtivo"] * 4)
        return _fake_response(original + extra)

    monkeypatch.setattr("httpx.post", _grow)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


def test_polish_rejects_shrink_over_15pct(monkeypatch):
    """Candidato < 85% do comprimento original → rejeita."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _shrink(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        toks = list(guardrails.TOKEN_RE.finditer(original))
        if not toks:
            return _fake_response("Curto.")
        # mantém só o essencial até o último token (prosa intermediária cortada)
        cand = "Texto " + " ".join(t.group(0) for t in toks) + " final."
        return _fake_response(cand)

    monkeypatch.setattr("httpx.post", _shrink)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


def test_polish_rejects_massive_vocab_swap(monkeypatch):
    """Mesmo tamanho e mesmos tokens, mas vocabulário de conteúdo trocado → rejeita."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _swap_vocab(*a, **kw):
        original = kw["json"]["messages"][1]["content"]
        # substitui toda palavra de conteúdo fora de tokens por um radical novo
        toks = list(guardrails.TOKEN_RE.finditer(original))
        out_parts, prev = [], 0
        for t in toks:
            out_parts.append(
                re.sub(r"[A-Za-zÀ-ÿ]{3,}", "xyzzyx", original[prev:t.start()])
            )
            out_parts.append(t.group(0))
            prev = t.end()
        out_parts.append(re.sub(r"[A-Za-zÀ-ÿ]{3,}", "xyzzyx", original[prev:]))
        return _fake_response("".join(out_parts))

    monkeypatch.setattr("httpx.post", _swap_vocab)
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


def test_polish_benign_connective_accepted_via_reason():
    """O conectivo benigno do _polish_ok continua sem motivo de rejeição."""
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    for s in bundle.secoes:
        cand = _BENIGN_PREFIX + s.texto_tokens
        assert ai_flows._polish_rejection_reason(s.texto_tokens, cand) is None


# ---- _polish_rejection_reason (unitário, por motivo) -------------------------

_ORIG = ("O VPL de {{KPI:k.vpl}} e a TIR de {{KPI:k.tir}} ao ano, com payback "
         "descontado de {{KPI:k.payback}} anos para o empreendimento.")


def test_reason_none_on_identical_or_benign():
    assert ai_flows._polish_rejection_reason(_ORIG, _ORIG) is None
    assert ai_flows._polish_rejection_reason(_ORIG, "Sob análise, " + _ORIG) is None


def test_reason_token_label_swap():
    cand = _ORIG.replace("O VPL de", "A TIR de").replace("a TIR de", "o VPL de")
    assert ai_flows._polish_rejection_reason(_ORIG, cand) is not None


def test_reason_token_reorder():
    toks = list(guardrails.TOKEN_RE.finditer(_ORIG))
    t1, t2 = toks[0], toks[1]
    cand = _ORIG[:t1.start()] + t2.group(0) + _ORIG[t1.end():t2.start()] \
        + t1.group(0) + _ORIG[t2.end():]
    assert ai_flows._polish_rejection_reason(_ORIG, cand) is not None


def test_reason_blacklist_delta():
    for inj in (" garantida pelo banco", " sem risco algum",
                " e o projeto nunca falha", " que deve prosperar",
                " e não depende de fomento", " provavelmente lucrativo"):
        assert ai_flows._polish_rejection_reason(_ORIG, _ORIG + inj) is not None, inj


def test_reason_blacklist_delta_allows_existing():
    """Modal já presente no original não conta no delta: mesma contagem, ok;
    uma ocorrência a mais já rejeita."""
    orig = _ORIG + " O empreendimento sempre opera."
    reordenado = "O empreendimento sempre opera. " + _ORIG
    assert ai_flows._polish_rejection_reason(orig, reordenado) is None
    assert ai_flows._polish_rejection_reason(orig, orig + " Sempre.") is not None


def test_reason_growth_and_shrink():
    assert ai_flows._polish_rejection_reason(_ORIG, _ORIG + " palavra" * 20) is not None
    toks = " ".join(m.group(0) for m in guardrails.TOKEN_RE.finditer(_ORIG))
    assert ai_flows._polish_rejection_reason(_ORIG, toks) is not None


def test_reason_vocab_new_and_omitted():
    novo = _ORIG + " abacaxi morango pitanga carambola jabuticaba manga uva pera"
    assert ai_flows._polish_rejection_reason(_ORIG, novo) is not None
    # omissão: reescreve toda a prosa fora dos tokens
    toks = list(guardrails.TOKEN_RE.finditer(_ORIG))
    parts, prev = [], 0
    for t in toks:
        parts.append(" xyzzyx ")
        parts.append(t.group(0))
        prev = t.end()
    parts.append(" xyzzyx ")
    assert ai_flows._polish_rejection_reason(_ORIG, "".join(parts)) is not None


def test_reason_vocab_isolated_from_other_rules():
    """Troca de vocábulos só no trecho final (após o último token, tamanho
    similar) isola a regra de diff de conteúdo das demais camadas."""
    orig = ("O VPL de {{KPI:k.vpl}} para o empreendimento rural produtivo "
            "sustentavel comunitario familiar cooperativo.")
    cand = orig.replace(
        "empreendimento rural produtivo sustentavel comunitario familiar cooperativo",
        "negocio urbano industrial moderno privado corporativo externo",
    )
    assert ai_flows._polish_rejection_reason(orig, cand) == (
        "vocabulário novo acima de 30%"
    )


def test_polish_all_rejected_returns_none(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(
        "httpx.post", lambda *a, **kw: _fake_response("Sem nenhum token aqui.")
    )
    bundle = ai_flows.compose_narrative_tokens("carta_consulta")
    assert ai_flows.polish_narrative_llm(bundle) is None


# ---- narrativa determinística sem LLM (aceite R32) ---------------------------

def test_narrative_without_llm_is_deterministic_byte_identical():
    """Aceite FILA-NARR-01: sem provider, compose+render é determinístico —
    duas execuções independentes produzem texto, bindings e pendentes
    idênticos (byte a byte por seção)."""
    result, inp = _result_and_inputs()
    inputs = dataclasses.asdict(inp)
    for kind in ("carta_consulta", "definitivo"):
        b1 = ai_flows.compose_narrative_tokens(kind)
        b2 = ai_flows.compose_narrative_tokens(kind)
        assert b1.model_dump() == b2.model_dump()
        r1 = ai_flows.render_narrative(b1, result, inputs)
        r2 = ai_flows.render_narrative(b2, result, inputs)
        assert r1 == r2
        textos = [s["texto"] for s in r1["secoes_renderizadas"]]
        assert textos == [s["texto"] for s in r2["secoes_renderizadas"]]
        # e nenhum provider foi consultado no caminho
        assert ai_flows.polish_narrative_llm(b1) is None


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


# ---- verificador numérico pós-geração (verify_rendered_number_lineage) -------

def test_verify_lineage_marks_unbound_number_with_position():
    """Aceite R32: número na narrativa deve existir no DAG ou ser marcado —
    o verificador devolve secao_id+trecho+pos de cada cifra sem linhagem."""
    rendered = {
        "secoes_renderizadas": [
            {"secao_id": "cap", "titulo": "t",
             "texto": "VPL de R$ 10,00 com folga de 42 meses e 7 dias"},
            {"secao_id": "ok", "titulo": "t2", "texto": "Sem cifras livres."},
        ],
        "bindings": [
            {"secao_id": "cap", "token": "{{KPI:a.b}}", "kind": "KPI",
             "key": "a.b", "valor": 10.0, "rendered": "R$ 10,00"}
        ],
    }
    marks = documents.verify_rendered_number_lineage(rendered)
    assert [(m["secao_id"], m["trecho"]) for m in marks] == [
        ("cap", "42"), ("cap", "7"),
    ]
    assert all(m["pos"] >= 0 for m in marks)


def test_verify_lineage_empty_when_every_number_is_dag_bound():
    result, inp = _result_and_inputs()
    for kind in ("carta_consulta", "definitivo"):
        bundle = ai_flows.compose_narrative_tokens(kind)
        rendered = ai_flows.render_narrative(bundle, result, dataclasses.asdict(inp))
        assert documents.verify_rendered_number_lineage(rendered) == []


def _forged_polished_bundle(original):
    """Bundle 'polido' corrompido que passou a camada 1: injeta cifra livre
    fora de token numa única seção — o que a segunda barreira existe para
    bloquear."""
    secoes = []
    for s in original.secoes:
        texto = s.texto_tokens
        if "ICSD" in texto or "VPL" in texto:
            texto = texto + " Avaliação independente estima VPL de R$ 999.999,00."
        secoes.append(ai_flows.NarrativeSection(
            secao_id=s.secao_id, titulo=s.titulo,
            texto_tokens=texto, polished=True,
        ))
    return ai_flows.NarrativeBundle(kind=original.kind, secoes=secoes,
                                    engine="openrouter:forged")


def test_memorial_reverts_and_marks_polished_render_with_unbound_digit(monkeypatch):
    """E2E da 2ª barreira: render polido com número inventado → memorial
    reverte ao determinístico e marca o bloqueio na trilha de auditoria;
    a cifra inventada jamais aparece no documento."""
    monkeypatch.setattr(
        ai_flows, "polish_narrative_llm",
        lambda bundle: _forged_polished_bundle(bundle),
    )
    result, inp = _result_and_inputs()
    html = documents._memorial_ia_html(result, inp)
    assert "prosa polida" not in html
    assert "999.999" not in html
    assert "polimento revertido" in html
    assert "1 cifra(s) fora do grafo bloqueada(s)" in html
    assert "cifras ligadas ao cálculo real" in html


def test_pdf_lines_reverts_and_marks_polished_render_with_unbound_digit(monkeypatch):
    monkeypatch.setattr(
        ai_flows, "polish_narrative_llm",
        lambda bundle: _forged_polished_bundle(bundle),
    )
    result, inp = _result_and_inputs()
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "MEMORIAL TÉCNICO (IA)" in corpo
    assert "prosa polida" not in corpo
    assert "999.999" not in corpo
    assert "polimento revertido" in corpo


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
    assert "354.310,08" in html


def test_pdf_lines_memorial_polished_and_fallback(monkeypatch):
    result, inp = _result_and_inputs()
    # Sem chave → memorial determinístico presente
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "MEMORIAL TÉCNICO (IA)" in corpo
    assert "prosa polida" not in corpo
    # Com chave + mock → rodapé indica polimento
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr("httpx.post", _polish_ok)
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "MEMORIAL TÉCNICO (IA)" in corpo
    assert "prosa polida pelo assistente de análise" in corpo
    assert "openrouter" not in corpo


def test_memorial_html_full_render_still_ok():
    """Regressão leve: a Carta Consulta completa segue renderizando."""
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert "Memorial Técnico — Narrativa Auditável (IA)" in html
    assert "Carta Consulta" in html
