"""UX-6 — cérebro do bot WhatsApp: RAG próprio + Bedrock + guardrails.

Cobre ``src/bot_brain.py`` e o endpoint ``POST /bot/reply``: corpus com fonte
obrigatória, retrieval determinístico, sanitização LGPD, escalonamento humano
(handoff), grounding numérico (cifra só se constar na fonte), fallback
extrativo sem LLM e o gate ``X-Collect-Token``.
"""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from src import bot_brain
from src.api import app

client = TestClient(app)


PROJ = {
    "id": "11111111-2222-3333-4444-555555555555",
    "municipio": "Palmas",
    "uf": "TO",
    "setor": "Agroindústria",
    "porte_enquadrado": "Microempresa (ME)",
    "fundo_competente": "FNO",
    "status": "EVALUATED",
    "missing_human_nodes": [
        {"node_id": "orcamento_capex", "pergunta_ao_usuario": "qual o orçamento?"},
    ],
}


class _FakeClient:
    def __init__(self, rows=None, recorder=None):
        self._rows = rows if rows is not None else []
        self.recorder = recorder if recorder is not None else {}

    def select(self, table, params=None):
        self.recorder["table"] = table
        self.recorder["params"] = params
        return list(self._rows)


@pytest.fixture(autouse=True)
def _no_token(monkeypatch):
    monkeypatch.delenv("COLLECT_RESPONSE_TOKEN", raising=False)


@pytest.fixture(autouse=True)
def _fresh_caches():
    bot_brain._CORPUS_CACHE = None
    bot_brain._IDF_CACHE = None
    yield
    bot_brain._CORPUS_CACHE = None
    bot_brain._IDF_CACHE = None


# ---------------------------------------------------------------------------
# corpus: auditável, tudo com fonte
# ---------------------------------------------------------------------------


def test_corpus_tem_chunks_e_todos_com_fonte():
    chunks = bot_brain.corpus()
    assert len(chunks) >= 40
    assert all(ch.fonte and ch.texto and ch.titulo for ch in chunks)
    ids = {ch.id for ch in chunks}
    assert "faq_fno_quem_opera" in ids
    assert "glossario_fno" in ids
    assert "coach_orcamento_capex" in ids
    assert len(ids) == len(chunks)  # ids únicos


def test_corpus_cache_estavel():
    assert bot_brain.corpus() is bot_brain.corpus()


# ---------------------------------------------------------------------------
# sanitize_pii (defesa em profundidade server-side)
# ---------------------------------------------------------------------------


def test_sanitize_pii_mascara_todos_os_tipos():
    texto = ("meu cpf 123.456.789-00, cnpj 12.345.678/0001-90, "
             "email produtor@fazenda.com.br e fone (63) 98450-5563")
    clean, found = bot_brain.sanitize_pii(texto)
    assert set(found) == {"cpf", "cnpj", "email", "phone"}
    for segredo in ("123.456", "12.345", "produtor@fazenda", "98450"):
        assert segredo not in clean
    assert "[cpf_removido]" in clean and "[cnpj_removido]" in clean


def test_sanitize_pii_texto_limpo_intocado():
    clean, found = bot_brain.sanitize_pii("quanto o FNO financia para microempresa?")
    assert found == []
    assert "FNO" in clean


# ---------------------------------------------------------------------------
# detect_escalation — handoff humano
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("texto,reason", [
    ("quero falar com um atendente humano", "pedido_humano"),
    ("tem como eu conversar com alguém da equipe?", "pedido_humano"),
    ("chama o responsável por favor", "pedido_humano"),
    ("meu nome está sujo no serasa, consigo financiamento?", "tema_sensivel"),
    ("preciso renegociar uma dívida atrasada", "tema_sensivel"),
    ("recebi um protesto do banco, e agora?", "tema_sensivel"),
    ("quero apagar meus dados do sistema", "dados_pessoais_lgpd"),
    ("solicito a retificação dos meus dados", "dados_pessoais_lgpd"),
    ("estou pensando em me matar", "emergencia"),
    # AUD-MET-21 — ideação suicida comum (handoff CVV 188)
    ("quero acabar com a minha vida", "emergencia"),
    ("vou me jogar de uma ponte", "emergencia"),
    ("não aguento mais viver", "emergencia"),
    ("não quero mais viver", "emergencia"),
    ("nao aguento mais essa vida", "emergencia"),
    ("quero acabar com tudo", "emergencia"),
    ("quero morrer", "emergencia"),
    ("queria morrer", "emergencia"),
    ("tirar minha própria vida", "emergencia"),
    ("vou pular da ponte", "emergencia"),
    ("quero sumir do mundo", "emergencia"),
    ("vou dar um fim em mim", "emergencia"),
    ("pôr fim à minha vida", "emergencia"),
    ("desistir de viver", "emergencia"),
    ("a vida não faz sentido", "emergencia"),
    ("não vale a pena viver", "emergencia"),
    ("seria melhor estar morto", "emergencia"),
    ("vou me cortar", "emergencia"),
])
def test_detect_escalation_gatilhos(texto, reason):
    assert bot_brain.detect_escalation(texto) == reason


@pytest.mark.parametrize("texto", [
    "quanto o FNO financia para microempresa?",
    "quais documentos o banco pede?",
    "em que pé está meu projeto?",
    "o que é ICSD?",
    "quero viver da minha produção rural",
    "a vida do produtor rural no Tocantins",
    "preciso acabar com a obra da indústria",
    "vou morrer de tanto trabalhar na colheita",  # hiperbole sem "quero/vontade" — não aciona
])
def test_detect_escalation_nao_dispara_em_duvida_normal(texto):
    assert bot_brain.detect_escalation(texto) is None


# ---------------------------------------------------------------------------
# retrieve — retrieval determinístico
# ---------------------------------------------------------------------------


def test_retrieve_fno_primeiro():
    hits = bot_brain.retrieve("quem opera o FNO no Tocantins?")
    assert hits
    assert hits[0][0].id == "faq_fno_quem_opera"


def test_retrieve_garantias():
    hits = bot_brain.retrieve("quais garantias o banco aceita para o financiamento")
    ids = [ch.id for ch, _ in hits]
    assert "faq_garantias" in ids


def test_retrieve_gibberish_vazio():
    assert bot_brain.retrieve("zxqw vbnm kjhgf qwxyt") == []


def test_retrieve_vazio_vazio():
    assert bot_brain.retrieve("") == []
    assert bot_brain.retrieve("a o de da em") == []


# ---------------------------------------------------------------------------
# ground_reply — Lei de Ferro do chat: cifra só se vier da fonte
# ---------------------------------------------------------------------------


def test_ground_reply_mantem_numero_da_fonte():
    chunks = [c for c in bot_brain.corpus() if c.id == "faq_porte_tetos"]
    texto = "Microempresa pode financiar até 100% do projeto. Próximo passo: junte o orçamento."
    out, removed = bot_brain.ground_reply(texto, chunks)
    assert removed == 0
    assert "100%" in out


def test_ground_reply_remove_cifra_inventada():
    chunks = [c for c in bot_brain.corpus() if c.id == "faq_fno_quem_opera"]
    texto = ("O FNO é operado pelo Banco da Amazônia. "
             "Seu VPL ficou em R$ 500.000 com TIR de 45%. "
             "Próximo passo: reunir o orçamento.")
    out, removed = bot_brain.ground_reply(texto, chunks)
    assert removed == 1
    assert "500.000" not in out and "45%" not in out
    assert "Banco da Amazônia" in out


def test_ground_reply_literais_normativos_livres():
    chunks = [c for c in bot_brain.corpus() if c.id == "faq_fno_quem_opera"]
    texto = "O fundo foi criado pela Lei nº 7.827/1989, ainda vigente."
    out, removed = bot_brain.ground_reply(texto, chunks)
    assert removed == 0
    assert "7.827/1989" in out


def _chunk(texto: str):
    return bot_brain.KnowledgeChunk(
        id="x", titulo="t", fonte="f", texto=texto, resposta_curta=texto,
    )


def test_ground_reply_remove_anos_sem_fonte():
    chunks = [_chunk("O FNO é operado pelo Banco da Amazônia.")]
    out, removed = bot_brain.ground_reply(
        "O prazo é de 9 anos. A carência é de 5 anos. Fale com seu gerente.",
        chunks,
    )
    assert removed == 2
    assert "9 anos" not in out and "5 anos" not in out
    assert "gerente" in out


def test_ground_reply_remove_por_extenso_sem_fonte():
    chunks = [_chunk("O FNO é operado pelo Banco da Amazônia.")]
    out, removed = bot_brain.ground_reply(
        "Os juros são de três por cento ao ano. Fale com seu gerente.", chunks
    )
    assert removed == 1
    assert "três por cento" not in out


def test_ground_reply_nao_colide_cifras_mesmos_digitos():
    chunks = [_chunk("Teto de R$ 1.000.000 para a linha.")]
    out, removed = bot_brain.ground_reply(
        "O teto é de R$ 10.000,00. E o limite é R$ 1.000.000.", chunks
    )
    assert removed == 1
    assert "R$ 1.000.000" in out and "10.000,00" not in out


def test_ground_reply_nao_confunde_decimal_com_inteiro():
    chunks = [_chunk("A garantia é 130% do financiamento.")]
    out, removed = bot_brain.ground_reply("O índice ficou em 1,30.", chunks)
    assert removed == 1


def test_ground_reply_anos_equivale_meses():
    chunks = [_chunk("Prazo de 3 anos para pagar.")]
    out, removed = bot_brain.ground_reply("São 36 meses de prazo.", chunks)
    assert removed == 0
    chunks = [_chunk("Prazo de 36 meses para pagar.")]
    out, removed = bot_brain.ground_reply("São 3 anos de prazo.", chunks)
    assert removed == 0


def test_ground_reply_milhoes_e_por_extenso():
    chunks = [_chunk("Teto de R$ 2.000.000 pela linha.")]
    out, removed = bot_brain.ground_reply(
        "O teto é R$ 2 milhões. Ou seja, dois milhões de reais.", chunks
    )
    assert removed == 0


def test_ground_reply_por_extenso_com_fonte():
    chunks = [_chunk("Carência de 12 meses.")]
    out, removed = bot_brain.ground_reply(
        "A carência é de doze meses. Não é treze meses.", chunks
    )
    assert removed == 1
    assert "doze meses" in out and "treze meses" not in out


def test_ground_reply_um_banco_intacto():
    chunks = [_chunk("O FNO é um banco de fomento regional.")]
    out, removed = bot_brain.ground_reply(
        "Procure um banco da sua cidade.", chunks
    )
    assert removed == 0
    assert "um banco" in out


def test_ground_reply_referencia_legal_livre():
    chunks = [_chunk("Texto sem números relevantes.")]
    out, removed = bot_brain.ground_reply(
        "O FNO foi criado pela Lei nº 7.827/1989.", chunks
    )
    assert removed == 0


def test_ground_reply_allowlist_so_como_numero_nu():
    chunks = [_chunk("Plano Tocantins 2045.")]
    out, removed = bot_brain.ground_reply("O horizonte é 2045.", chunks)
    assert removed == 0
    out, removed = bot_brain.ground_reply("O crescimento foi de 2045%.", chunks)
    assert removed == 1
    out, removed = bot_brain.ground_reply("O salário é R$ 1.700.", chunks)
    assert removed == 1


def test_ground_reply_um_digito_sem_unidade_livre():
    chunks = [_chunk("Texto sem números relevantes.")]
    out, removed = bot_brain.ground_reply(
        "Siga este 1 passo. São só 2 passos no total.", chunks
    )
    assert removed == 0


@pytest.mark.parametrize(
    "frase, valor",
    [
        ("vinte e cinco", 25),
        ("cento e vinte", 120),
        ("dois mil e quinhentos", 2500),
        ("três mil e duzentos", 3200),
        ("dez mil", 10000),
        ("um milhão", 10**6),
        ("dois milhões", 2 * 10**6),
        ("nove", 9),
    ],
)
def test_words_value(frase, valor):
    assert bot_brain._words_value(frase) == valor


# ---------------------------------------------------------------------------
# responder — orquestração completa
# ---------------------------------------------------------------------------


def _bedrock_falso_ancorado(messages, **kw):
    return (
        "O FNO no Tocantins é operado pelo Banco da Amazônia (Fonte: Lei nº "
        "7.827/1989). Micro e pequena empresa podem financiar até 100% do "
        "projeto (Fonte: LC nº 123/2006). Próximo passo: reúna o orçamento das "
        "máquinas para eu montar a Carta Consulta."
    ), "bedrock:mistral.mistral-large-3-675b-instruct"


def test_responder_escalacao_sem_llm(monkeypatch):
    chamadas = []
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages",
        lambda *a, **kw: chamadas.append(1) or (None, ""),
    )
    res = bot_brain.responder("quero falar com um atendente humano")
    assert res["ok"] and res["escalate"] is True
    assert res["escalation_reason"] == "pedido_humano"
    assert res["engine"] == "handoff_template"
    assert "equipe" in res["reply_text"].lower()
    assert chamadas == []  # handoff nunca toca o LLM


def test_responder_baixa_confianca_nao_chuta(monkeypatch):
    res = bot_brain.responder("zxqw vbnm kjhgf")
    assert res["ok"] and res["escalate"] is True
    assert res["escalation_reason"] == "baixa_confianca"
    assert res["confidence"] == 0.0
    assert "não encontrei" in res["reply_text"].lower() or "confiável" in res["reply_text"].lower()


def test_responder_com_bedrock_retorna_fontes(monkeypatch):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages", _bedrock_falso_ancorado
    )
    res = bot_brain.responder("quem opera o FNO no Tocantins?")
    assert res["ok"] and res["escalate"] is False
    assert res["engine"].startswith("bedrock:")
    assert "Fonte:" in res["reply_text"]
    assert res["sources"] and all("fonte" in s for s in res["sources"])
    assert res["confidence"] > 0


def test_responder_poda_cifra_desancorada_do_llm(monkeypatch):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages",
        lambda *a, **kw: (
            "O FNO é do BASA. Seu VPL é R$ 999.999 e TIR 88%. Chame a equipe.",
            "bedrock:fake",
        ),
    )
    res = bot_brain.responder("quem opera o FNO?")
    # cifras fora das fontes saem; resposta cai no extrativo ou mantém trecho ancorado
    assert "999.999" not in res["reply_text"]
    assert "88%" not in res["reply_text"]


def test_responder_sem_bedrock_usa_extrativo(monkeypatch):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages", lambda *a, **kw: (None, "")
    )
    res = bot_brain.responder("quais garantias o banco aceita?")
    assert res["ok"] and res["escalate"] is False
    assert res["engine"] == "deterministic_fallback"
    assert res["sources"]
    assert len(res["reply_text"]) > 20


def test_responder_pii_nao_vai_ao_prompt(monkeypatch):
    capturado = {}

    def _spy(messages, **kw):
        capturado["user"] = messages[-1]["content"]
        return _bedrock_falso_ancorado(messages, **kw)

    monkeypatch.setattr("src.aws_bedrock.invoke_bedrock_messages", _spy)
    res = bot_brain.responder("meu cpf 123.456.789-00, quem opera o FNO?")
    assert "123.456" not in capturado["user"]
    assert "[cpf_removido]" in capturado["user"]
    assert "cpf" in res["pii_detected"]


def test_responder_contexto_vai_ao_prompt(monkeypatch):
    capturado = {}

    def _spy(messages, **kw):
        capturado["user"] = messages[-1]["content"]
        return _bedrock_falso_ancorado(messages, **kw)

    monkeypatch.setattr("src.aws_bedrock.invoke_bedrock_messages", _spy)
    res = bot_brain.responder(
        "o que falta do meu projeto?",
        contexto="O produtor tem um projeto em coleta (município Palmas-TO). "
                 "Dados que faltam: Orçamento de investimentos (CAPEX).",
    )
    assert "CONTEXTO DO PROJETO" in capturado["user"]
    assert res["project_context_used"] is True


def test_responder_mensagem_vazia():
    res = bot_brain.responder("   ")
    assert res["ok"] and res["engine"] == "empty_input"


# ---------------------------------------------------------------------------
# endpoint POST /bot/reply
# ---------------------------------------------------------------------------


def test_endpoint_403_com_token_configurado(monkeypatch):
    monkeypatch.setenv("COLLECT_RESPONSE_TOKEN", "tok-secreto")
    res = client.post("/bot/reply", json={"text": "o que é o FNO?"})
    assert res.status_code == 403
    res2 = client.post(
        "/bot/reply",
        json={"text": "o que é o FNO?"},
        headers={"X-Collect-Token": "tok-secreto"},
    )
    assert res2.status_code == 200


def test_endpoint_contrato_completo(monkeypatch):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages", _bedrock_falso_ancorado
    )
    res = client.post("/bot/reply", json={"text": "quem opera o FNO?", "channel": "evolution"})
    assert res.status_code == 200
    body = res.json()
    for campo in ("ok", "reply_text", "sources", "confidence", "escalate",
                  "escalation_reason", "engine", "pii_detected",
                  "project_context_used", "latency_ms", "version"):
        assert campo in body
    assert body["ok"] is True and body["engine"].startswith("bedrock:")


def test_endpoint_contexto_por_telefone(monkeypatch):
    rec = {}
    capturado = {}

    def _spy(messages, **kw):
        capturado["user"] = messages[-1]["content"]
        return _bedrock_falso_ancorado(messages, **kw)

    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient([PROJ], rec))
    monkeypatch.setattr("src.aws_bedrock.invoke_bedrock_messages", _spy)
    res = client.post(
        "/bot/reply",
        json={"text": "em que pé está meu projeto?", "phone": "+55 63 98450-5563"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["project_context_used"] is True
    assert "CONTEXTO DO PROJETO" in capturado["user"]
    assert "Palmas" in capturado["user"]
    # o lookup usou o JSONB path do telefone (mesma query do context-by-phone)
    assert "phone" not in rec["params"]["select"]
    assert rec["params"]["mvps_inputs->_respostas_coletadas->_meta->>phone"] == "eq.5563984505563"


def test_endpoint_sem_supabase_responde_mesmo_assim(monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages", lambda *a, **kw: (None, "")
    )
    res = client.post(
        "/bot/reply",
        json={"text": "quais garantias o banco aceita?", "phone": "5563984505563"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["project_context_used"] is False
    assert body["engine"] == "deterministic_fallback"


def test_endpoint_contexto_explicito_nao_consulta_banco(monkeypatch):
    def _boom():
        raise AssertionError("get_client não devia ser chamado")

    monkeypatch.setattr("src.db.get_client", _boom)
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages", _bedrock_falso_ancorado
    )
    res = client.post(
        "/bot/reply",
        json={"text": "o que falta do meu projeto?", "contexto": "projeto em coleta"},
    )
    assert res.status_code == 200
    assert res.json()["project_context_used"] is True


def test_endpoint_handoff_sem_llm(monkeypatch):
    res = client.post("/bot/reply", json={"text": "quero falar com a equipe"})
    assert res.status_code == 200
    body = res.json()
    assert body["escalate"] is True
    assert body["escalation_reason"] == "pedido_humano"


def test_endpoint_422_texto_vazio():
    res = client.post("/bot/reply", json={"text": ""})
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# FIX-MET-06 — promessa de aprovação bloqueada + citação de fonte obrigatória
# ---------------------------------------------------------------------------


def test_responder_promessa_de_aprovacao_cai_no_fallback(monkeypatch):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages",
        lambda *a, **kw: (
            "Seu crédito está aprovado, sem risco nenhum. "
            "Pode assinar o contrato hoje.",
            "bedrock:fake",
        ),
    )
    res = bot_brain.responder("quem opera o FNO no Tocantins?")
    assert res["engine"] == "ungrounded_fallback"
    assert res["reply_text"]
    assert not re.search(r"aprovad|sem risco|garantid", res["reply_text"], re.I)


@pytest.mark.parametrize(
    "frase",
    [
        "A garantia é garantida.",
        "Tenho certeza de que sai.",
        "Crédito aprovado!",
    ],
)
def test_responder_frases_promessa_caem_no_fallback(monkeypatch, frase):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages",
        lambda *a, **kw: (frase, "bedrock:fake"),
    )
    res = bot_brain.responder("quem opera o FNO no Tocantins?")
    assert res["engine"] == "ungrounded_fallback"


def test_responder_anexa_fonte_em_cifra_sem_citacao(monkeypatch):
    monkeypatch.setattr(
        "src.aws_bedrock.invoke_bedrock_messages",
        lambda *a, **kw: (
            "O FNO no Tocantins é operado pelo Banco da Amazônia, conforme a "
            "Lei nº 7.827/1989. Próximo passo: fale com seu gerente.",
            "bedrock:fake",
        ),
    )
    res = bot_brain.responder("quem opera o FNO no Tocantins?")
    assert res["engine"].startswith("bedrock:")
    assert "Fonte:" in res["reply_text"]


@pytest.mark.parametrize(
    "frase,esperado",
    [
        ("Seu crédito está aprovado.", True),
        ("Financiamento sem risco.", True),
        ("A aprovação é garantida.", True),
        ("Tenho certeza de que sai.", True),
        ("Crédito liberado para você.", True),
        ("O FNO é operado pelo Banco da Amazônia.", False),
        ("", False),
    ],
)
def test_has_promise(frase, esperado):
    assert bot_brain.has_promise(frase) is esperado


def _chunk_fonte():
    return bot_brain.KnowledgeChunk(
        id="x", titulo="Quem opera", fonte="Lei nº 7.827/1989",
        texto="O FNO é operado pelo BASA conforme a Lei nº 7.827/1989.",
        resposta_curta="",
    )


def test_ensure_citations_anexa_fonte_em_cifra_sem_citacao():
    out = bot_brain.ensure_citations(
        "O FNO segue a Lei nº 7.827/1989. Fale com seu gerente.",
        [_chunk_fonte()],
    )
    assert "(Fonte: Lei nº 7.827/1989)" in out
    assert "Fale com seu gerente." in out


def test_ensure_citations_nao_duplica_citacao_existente():
    out = bot_brain.ensure_citations(
        "O FNO segue a Lei nº 7.827/1989 (Fonte: Lei nº 7.827/1989).",
        [_chunk_fonte()],
    )
    assert out.count("Fonte:") == 1
