"""Testes do STT server-side (src.audio_transcribe) e do endpoint
POST /ai/voice-extract-audio (multipart + JSON base64, fallback 501/413)."""

import base64
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from src import audio_transcribe
from src.api import app


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture(autouse=True)
def _allow_free_tier_pii(monkeypatch):
    # Estes testes exercitam o contrato HTTP/STT, não a fronteira de PII;
    # a recusa de :free a áudio é coberta em tests/test_pii_llm_boundary.py.
    monkeypatch.setenv("AI_ALLOW_FREE_TIER_PII", "true")


@pytest.fixture()
def client():
    return TestClient(app)


# ---- helpers ----------------------------------------------------------------

class _FakeResp:
    def __init__(self, content: str):
        self._content = content

    def raise_for_status(self):
        pass

    def json(self):
        return {"choices": [{"message": {"content": self._content}}]}


def _is_audio_payload(payload: dict) -> bool:
    for msg in payload.get("messages") or []:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "input_audio":
                    return True
    return False


def _fake_openrouter(stt_text=None, stt_exc=None, extract_json=None):
    """Fake de httpx.post que distingue a chamada STT (input_audio) da chamada
    de extração LLM (texto): responde transcrição para a primeira e JSON (ou
    lixo → fallback pro mock determinístico) para a segunda."""
    def _post(url, **kw):
        payload = kw.get("json") or {}
        if _is_audio_payload(payload):
            if stt_exc is not None:
                raise stt_exc
            return _FakeResp(stt_text or "")
        return _FakeResp(extract_json if extract_json is not None else "não é json")
    return _post


# ---- audio_transcribe.transcribe_audio (unitário) ----------------------------

def test_transcribe_audio_returns_none_without_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert audio_transcribe.transcribe_audio(b"RIFF....", "audio/wav") is None


def test_transcribe_audio_ok_sends_input_audio(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_STT_MODEL", "vendor/omni:free")
    captured = {}

    def _post(url, **kw):
        captured["url"] = url
        captured["json"] = kw.get("json")
        captured["timeout"] = kw.get("timeout")
        return _FakeResp("quero montar uma queijaria em Gurupi")

    monkeypatch.setattr("httpx.post", _post)
    out = audio_transcribe.transcribe_audio(b"fake-webm", "audio/webm;codecs=opus")
    assert out == "quero montar uma queijaria em Gurupi"

    body = captured["json"]
    assert body["model"] == "vendor/omni:free"
    assert body["temperature"] == 0
    assert captured["timeout"] == 60.0
    parts = body["messages"][0]["content"]
    audio_part = next(p for p in parts if p.get("type") == "input_audio")
    assert audio_part["input_audio"]["format"] == "webm"
    assert audio_part["input_audio"]["data"] == base64.b64encode(b"fake-webm").decode()
    assert any(p.get("type") == "text" for p in parts)


@pytest.mark.parametrize("media_type,fmt", [
    ("audio/wav", "wav"),
    ("audio/mpeg", "mp3"),
    ("audio/webm", "webm"),
    ("audio/ogg", "ogg"),
    ("audio/webm;codecs=opus", "webm"),
    ("application/octet-stream", None),
    ("audio/aac", None),
    ("audio/mp4", None),
    ("", None),
])
def test_audio_format_for_media_type(media_type, fmt):
    assert audio_transcribe.audio_format_for_media_type(media_type) == fmt


def test_transcribe_audio_falls_back_on_http_error(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")

    def _boom(*a, **kw):
        raise httpx.ConnectError("down")

    monkeypatch.setattr("httpx.post", _boom)
    assert audio_transcribe.transcribe_audio(b"abc", "audio/wav") is None


def test_transcribe_audio_falls_back_on_empty_transcript(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr("httpx.post", lambda *a, **kw: _FakeResp("   "))
    assert audio_transcribe.transcribe_audio(b"abc", "audio/wav") is None


def test_transcribe_audio_empty_payload_returns_none(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    assert audio_transcribe.transcribe_audio(b"", "audio/wav") is None


# ---- POST /ai/voice-extract-audio --------------------------------------------

_TRANSCRIPT = "quero fazer queijo coalho em Palmas, 300 kg por mês"


def test_voice_extract_audio_multipart_ok(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_STT_MODEL", "vendor/omni:free")
    monkeypatch.setattr("httpx.post", _fake_openrouter(stt_text=_TRANSCRIPT))
    res = client.post(
        "/ai/voice-extract-audio",
        files={"file": ("relato.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["transcript"] == _TRANSCRIPT
    assert body["stt_engine"] == "openrouter:vendor/omni:free"
    # Mesmo shape do /ai/voice-extract
    assert body["extraction"]["engine"] == "mock_deterministic"
    assert "inputs_parciais" in body
    assert "missing_human_nodes" in body
    assert "template_defaults" in body


def test_voice_extract_audio_json_base64_ok(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(
        "httpx.post", _fake_openrouter(stt_text=_TRANSCRIPT)
    )
    res = client.post("/ai/voice-extract-audio", json={
        "audio_base64": base64.b64encode(b"fake-mp3").decode(),
        "media_type": "audio/mpeg",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["transcript"] == _TRANSCRIPT
    assert body["stt_engine"].startswith("openrouter:")
    assert "extraction" in body


def test_voice_extract_audio_stt_failure_returns_501(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr(
        "httpx.post",
        _fake_openrouter(stt_exc=httpx.ConnectError("openrouter down")),
    )
    res = client.post(
        "/ai/voice-extract-audio",
        files={"file": ("a.wav", b"fake", "audio/wav")},
    )
    assert res.status_code == 501
    assert "/ai/voice-extract" in res.json()["detail"]


def test_voice_extract_audio_without_key_returns_501(client, monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    res = client.post("/ai/voice-extract-audio", json={
        "audio_base64": base64.b64encode(b"fake").decode(),
        "media_type": "audio/wav",
    })
    assert res.status_code == 501


def test_voice_extract_audio_too_large_returns_413(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setattr("httpx.post", _fake_openrouter(stt_text=_TRANSCRIPT))
    big = b"x" * (10 * 1024 * 1024 + 1)
    res = client.post("/ai/voice-extract-audio", json={
        "audio_base64": base64.b64encode(big).decode(),
        "media_type": "audio/wav",
    })
    assert res.status_code == 413


def test_voice_extract_audio_mime_desconhecido_returns_415(client, monkeypatch):
    """AUD-MET-18: MIME fora da allowlist nunca vira wav silencioso — 415."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    chamadas = []
    monkeypatch.setattr(
        "httpx.post",
        lambda *a, **kw: chamadas.append(1) or _FakeResp("x"),
    )
    for mt in ("audio/aac", "audio/mp4", "application/octet-stream"):
        res = client.post("/ai/voice-extract-audio", json={
            "audio_base64": base64.b64encode(b"fake").decode(),
            "media_type": mt,
        })
        assert res.status_code == 415, (mt, res.status_code)
    assert not chamadas, "STT chamado com media_type fora da allowlist"


def test_voice_extract_audio_bad_base64_returns_422(client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    res = client.post("/ai/voice-extract-audio", json={
        "audio_base64": "!!!not-base64!!!",
        "media_type": "audio/wav",
    })
    assert res.status_code == 422


def test_voice_extract_audio_multipart_without_file_returns_422(
    client, monkeypatch
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    res = client.post(
        "/ai/voice-extract-audio",
        files={"outro_campo": ("a.wav", b"fake", "audio/wav")},
    )
    assert res.status_code == 422


def test_voice_extract_audio_llm_extract_when_available(client, monkeypatch):
    """Com o LLM de extração respondendo, o endpoint entrega engine openrouter
    no extraction (pipeline idêntico ao /ai/voice-extract)."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    extract_json = json.dumps({
        "detected_sector": "AGROPECUARIA",
        "produto_principal": "queijo coalho",
        "capacidade_instalada_anual_kg": 300,
        "capacidade_periodo": "mes",
        "preco_venda_principal_kg": 28,
        "preco_materia_prima_kg": 14,
        "municipio": "Palmas",
    })
    monkeypatch.setattr(
        "httpx.post",
        _fake_openrouter(stt_text=_TRANSCRIPT, extract_json=extract_json),
    )
    res = client.post("/ai/voice-extract-audio", json={
        "audio_base64": base64.b64encode(b"fake").decode(),
        "media_type": "audio/ogg",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["transcript"] == _TRANSCRIPT
    assert body["extraction"]["engine"].startswith("openrouter:")
    got = {n["node_key"]: n["extracted_value"]
           for n in body["extraction"]["extracted_nodes"]}
    assert got["capacidade_instalada_anual_kg"] == 3600.0  # 300 × 12
