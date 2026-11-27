"""FILA-EXTR-01 — Extração estruturada com confiança + confirmação por extenso.

Cobre o gap restante do R22 pós-FILA-WA-01:
- ``low_confidence_fields`` no contrato Pydantic (padrão Instructor) —
  preenchido deterministicamente a partir de ``requer_confirmacao`` /
  ``confidence < LOW_CONFIDENCE_THRESHOLD``;
- pré-reparo offline "confident-extract" (``repair_llm_json``) — comentários,
  vírgulas sobrando, literais Python/JS, aspas simples, chaves sem aspas e
  coerção de tipos do schema (número como string, enum acentuado);
- confirmação WhatsApp com valores por extenso (``num2words`` pt_BR) e
  sinalização explícita dos campos de baixa confiança.
"""

import pytest
from fastapi.testclient import TestClient

from src import ai_flows, extenso
from src.api import app


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


def _fake_llm_response(payload_json: str):
    class _Resp:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": payload_json}}]}

    return _Resp()


# ---- low_confidence_fields (contrato Pydantic) -------------------------------

def test_low_confidence_fields_sinaliza_sem_lastro():
    """Valor LLM sem citação literal no relato -> campo sinalizado."""
    nodes = ai_flows._nodes_from_llm_json(
        {
            "produto_principal": "queijo",
            "capacidade_instalada_anual_kg": 500,
            "capacidade_periodo": "mes",
            "preco_venda_principal_kg": 999,  # ausente do relato
            "preco_materia_prima_kg": None,
            "municipio": None,
        },
        "produzo queijo em Palmas, 500 kg por mês",
    )
    sch = ai_flows.VoiceMvpsExtractionSchema(
        transcript_raw="t",
        detected_sector="AGROPECUARIA",
        extracted_nodes=nodes,
        confirmation_message_whatsapp="x",
    )
    assert sch.low_confidence_fields == ["preco_venda_principal_kg"]
    flagged = next(n for n in nodes if n.node_key == "preco_venda_principal_kg")
    assert flagged.requer_confirmacao is True
    assert flagged.confidence < ai_flows.LOW_CONFIDENCE_THRESHOLD


def test_low_confidence_fields_vazio_quando_tudo_com_lastro():
    nodes = ai_flows._nodes_from_llm_json(
        {
            "produto_principal": "queijo",
            "capacidade_instalada_anual_kg": 500,
            "capacidade_periodo": "mes",
            "preco_venda_principal_kg": 30,
            "preco_materia_prima_kg": None,
            "municipio": "Palmas",
        },
        "produzo queijo em Palmas, 500 kg por mês, vendo a 30",
    )
    sch = ai_flows.VoiceMvpsExtractionSchema(
        transcript_raw="t",
        detected_sector="AGROPECUARIA",
        extracted_nodes=nodes,
        confirmation_message_whatsapp="x",
    )
    assert sch.low_confidence_fields == []


def test_low_confidence_fields_cobre_confidence_abaixo_do_piso():
    node = ai_flows.ExtractedFieldConfidence(
        node_key="preco_venda_principal_kg",
        extracted_value=30.0,
        confidence=0.4,  # abaixo de LOW_CONFIDENCE_THRESHOLD sem flag manual
    )
    assert ai_flows.low_confidence_fields_of([node]) == ["preco_venda_principal_kg"]


def test_extract_with_llm_low_confidence_no_payload(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "vendor/model:free")
    monkeypatch.setattr("httpx.post", lambda *a, **kw: _fake_llm_response(
        '{"detected_sector":"AGROPECUARIA","produto_principal":"queijo",'
        '"capacidade_instalada_anual_kg":500,"capacidade_periodo":"mes",'
        '"preco_venda_principal_kg":999,"preco_materia_prima_kg":null,'
        '"municipio":"Palmas"}'
    ))
    out = ai_flows.extract_with_llm("produzo queijo em Palmas, 500 kg por mês")
    assert out is not None
    assert out.low_confidence_fields == ["preco_venda_principal_kg"]
    assert "preço de venda" in out.confirmation_message_whatsapp


# ---- Pré-reparo offline "confident-extract" (repair_llm_json) ----------------

def test_repair_json_direto_inalterado():
    assert ai_flows.repair_llm_json('{"a": 1}') == {"a": 1}


def test_repair_virgula_sobrando():
    assert ai_flows.repair_llm_json('{"a": 1, "b": [1, 2,],}') == {
        "a": 1, "b": [1, 2],
    }


def test_repair_comentarios_e_literais_python():
    raw = '{"a": 1 // ok\n, "b": None, "c": True, "d": False, /* bloco */ "e": 2}'
    assert ai_flows.repair_llm_json(raw) == {
        "a": 1, "b": None, "c": True, "d": False, "e": 2,
    }


def test_repair_aspas_simples_e_chaves_sem_aspas():
    raw = "{detected_sector: 'AGROPECUARIA', produto_principal: 'queijo'}"
    assert ai_flows.repair_llm_json(raw) == {
        "detected_sector": "AGROPECUARIA",
        "produto_principal": "queijo",
    }


def test_repair_nan_infinity_viram_null():
    raw = '{"cap": -Infinity, "x": NaN, "y": Infinity}'
    assert ai_flows.repair_llm_json(raw) == {"cap": None, "x": None, "y": None}


def test_repair_preserva_apostrofo_em_string_dupla():
    raw = '{"resumo": "não foi deferido, certo?", "v": "don\'t", "a": 1,}'
    out = ai_flows.repair_llm_json(raw)
    assert out["a"] == 1
    assert out["v"] == "don't"
    assert "não foi deferido" in out["resumo"]


def test_repair_irrecuperavel_falha_fechado():
    with pytest.raises(Exception):
        ai_flows.repair_llm_json("sem objeto json aqui")
    with pytest.raises(Exception):
        ai_flows.repair_llm_json('{"a": [1, 2,,,} totalmente quebrado')


# ---- Coerção de tipos do schema -----------------------------------------------

def test_coercao_numero_como_string():
    nodes = ai_flows._nodes_from_llm_json(
        {
            "produto_principal": None,
            "capacidade_instalada_anual_kg": "500 kg",
            "capacidade_periodo": "mês",  # enum acentuado reparado
            "preco_venda_principal_kg": "30,50",
            "preco_materia_prima_kg": "R$ 14",
            "municipio": None,
        },
        "produzo 500 kg por mês, vendo a 30,50 e pago R$ 14",
    )
    got = {n.node_key: n.extracted_value for n in nodes}
    assert got["capacidade_instalada_anual_kg"] == 6000.0  # 500 × 12 (mês)
    assert got["preco_venda_principal_kg"] == 30.5
    assert got["preco_materia_prima_kg"] == 14.0


def test_coercao_string_inparseavel_descarta_campo():
    nodes = ai_flows._nodes_from_llm_json(
        {"produto_principal": None, "capacidade_instalada_anual_kg": "bastante",
         "preco_venda_principal_kg": None, "preco_materia_prima_kg": None,
         "municipio": None},
        "relato",
    )
    assert all(n.node_key != "capacidade_instalada_anual_kg" for n in nodes)


def test_sector_enum_acentuado_reparado(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "vendor/model:free")
    monkeypatch.setattr("httpx.post", lambda *a, **kw: _fake_llm_response(
        '{"detected_sector":"agropecuária","produto_principal":"queijo",'
        '"capacidade_instalada_anual_kg":null,"preco_venda_principal_kg":null,'
        '"preco_materia_prima_kg":null,"municipio":null}'
    ))
    out = ai_flows.extract_with_llm("produzo queijo")
    assert out is not None
    assert out.detected_sector == "AGROPECUARIA"


# ---- Confirmação por extenso (num2words pt_BR) --------------------------------

def test_confirmacao_mock_por_extenso_monetario():
    out = ai_flows.extract_mvps_from_transcript(
        "vendo a 30,50 reais o quilo, 300 kg por mês de queijo coalho em Palmas"
    )
    msg = out.confirmation_message_whatsapp
    assert "R$ 30,50" in msg
    assert "trinta reais e cinquenta centavos" in msg
    assert "SIM" in msg


def test_confirmacao_mock_por_extenso_capacidade():
    out = ai_flows.extract_mvps_from_transcript(
        "produzo 500 kg por mês de queijo em Palmas"
    )
    node = next((n for n in out.extracted_nodes
                 if n.node_key == "capacidade_instalada_anual_kg"), None)
    if node is not None:
        assert node.extracted_value == 6000.0
        assert "6.000" in out.confirmation_message_whatsapp
        assert "seis mil" in out.confirmation_message_whatsapp


def test_confirmacao_llm_flag_baixa_confianca(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_EXTRACT_MODEL", "vendor/model:free")
    monkeypatch.setattr("httpx.post", lambda *a, **kw: _fake_llm_response(
        '{"detected_sector":"AGROPECUARIA","produto_principal":"queijo",'
        '"capacidade_instalada_anual_kg":500,"capacidade_periodo":"mes",'
        '"preco_venda_principal_kg":999,"preco_materia_prima_kg":null,'
        '"municipio":null}'
    ))
    out = ai_flows.extract_with_llm("produzo queijo, 500 kg por mês")
    assert out is not None
    msg = out.confirmation_message_whatsapp
    assert "Confirme principalmente: preço de venda" in msg
    assert "novecentos e noventa e nove reais" in msg  # por extenso mesmo flagado


# ---- Endpoint ------------------------------------------------------------------

def test_voice_extract_endpoint_expoe_low_confidence(client, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    res = client.post("/ai/voice-extract", json={
        "transcript": "quero fazer queijo coalho em Palmas, 300 kg por mês",
    })
    assert res.status_code == 200
    body = res.json()
    assert "low_confidence_fields" in body["extraction"]
    assert isinstance(body["extraction"]["low_confidence_fields"], list)
