"""Testes do contrato estático da entrada multimodal — UX-7.

Garante que ``src/static_index.html`` expõe na Trilha os dois fluxos já
existentes no backend como pré-preenchimento revisável por seção:

1. **Áudio por seção** — botão "falar em vez de digitar" nas etapas da
   Trilha abre o painel compartilhado ``#falarPanel`` (movido para o slot
   da etapa), grava via ``MediaRecorder`` → ``POST /ai/voice-extract-audio``
   (``src/audio_transcribe.py``) e devolve a transcrição numa caixa
   **editável** — o produtor confere/corrige antes de "Preencher campos".
   Fallbacks obrigatórios: Web Speech API do navegador e digitação manual.
2. **Foto → OCR** — botão na etapa de investimento dispara o fluxo
   ``/ai/capex-extract`` (``src/capex_extract.py`` + ``src/ocr_local.py``)
   com a prévia revisável existente (prévia → "adicionar à lista").
3. **Revisável por seção** — ``aiVoiceApply`` marca cada campo preenchido
   com o badge "sugerido pela IA — confirme" (``.estimado``) e agrupa o
   resumo por etapa da Trilha.

Se alguém remover o painel, os botões, o upload para o endpoint de STT ou
o agrupamento por seção, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def _step_section(html: str, step: int) -> str:
    """Trecho do HTML do ``#trilhaStepN`` até o próximo ``trilha-step``."""
    m = re.search(
        r'id="trilhaStep' + str(step) + r'"(.*?)(?=<div class="trilha-step"|$)',
        html, re.S,
    )
    assert m, f"trilhaStep{step} não encontrado"
    return m.group(1)


# --- painel compartilhado de voz ----------------------------------------------


def test_painel_falar_existe_e_eh_revisavel(html):
    """Painel único, oculto até ser aberto, com caixa de transcrição editável."""
    assert html.count('id="falarPanel"') == 1
    m = re.search(r'<div class="ai-assist" id="falarPanel" hidden>(.*?)id="falarReply"', html, re.S)
    assert m, "bloco #falarPanel não encontrado"
    bloco = m.group(1)
    assert 'id="falarTexto"' in bloco, "transcrição revisável ausente (textarea)"
    assert 'id="falarRecBtn"' in bloco, "botão de gravar ausente"
    assert 'id="falarHint"' in bloco, "dica por seção ausente"
    assert 'onclick="falarToggleRec()"' in bloco
    assert 'onclick="falarAplicar()"' in bloco, "sem confirmação explícita — autocommit?"
    assert 'onclick="falarFechar()"' in bloco


def test_slots_das_secoes_existem(html):
    """O painel é movido para o slot da etapa ativa — slots nas etapas 2 e 3."""
    assert html.count('id="falarSlot2"') == 1
    assert html.count('id="falarSlot3"') == 1


def test_botao_falar_por_secao(html):
    """Etapa 2 (produção) e etapa 3 (investimento) têm o botão 'falar'."""
    for step in (2, 3):
        sec = _step_section(html, step)
        assert f"onclick=\"falarAbrir({step})\"" in sec, f"botão falar ausente na etapa {step}"
        assert "falar em vez de digitar" in sec
    assert "function falarAbrir(step)" in html
    assert "slot.appendChild(panel)" in html, "painel não é movido para a etapa"


# --- fluxo de áudio → STT servidor → revisão → preencher ----------------------


def test_upload_audio_para_endpoint_stt(html):
    """O áudio gravado vai para /ai/voice-extract-audio (audio_transcribe.py)."""
    assert "async function _enviarAudio(blob)" in html
    assert "'/ai/voice-extract-audio'" in html
    m = re.search(r"async function _enviarAudio\(blob\).*?return fetchJsonWithRetry", html, re.S)
    assert m and "FormData()" in m.group(0) and "fd.append('file'" in m.group(0)


def test_gravacao_usa_mediarecorder(html):
    assert "function _falarStartMediaRec()" in html
    assert "MediaRecorder" in html
    assert "getUserMedia({ audio: true })" in html
    assert "function _mimeGravacao()" in html


def test_transcricao_cai_na_caixa_editavel(html):
    """STT → textarea #falarTexto — nunca aplica sem revisão explícita."""
    m = re.search(r"async function _falarUpload\(blob\)(.*?)\n    \}", html, re.S)
    assert m, "_falarUpload não encontrado"
    assert "falarTexto" in m.group(1)
    assert "data.transcript" in m.group(1)


def test_texto_editado_reconsulta_voice_extract(html):
    """Relato corrigido/digitado vai por /ai/voice-extract (mesmo pipeline)."""
    m = re.search(r"async function falarAplicar\(\)(.*?)aiVoiceApply\(data, txt, reply\)", html, re.S)
    assert m, "falarAplicar não encontrado"
    corpo = m.group(1)
    assert "'/ai/voice-extract'" in corpo
    assert "data.transcript" in corpo, "payload do áudio reutilizado só se texto intacto"


def test_fallbacks_honestos(html):
    """501 do STT → Web Speech API; sem as duas → relato digitado na caixa."""
    assert "_falarSttDown" in html, "sem memória de STT indisponível"
    assert "function _falarStartSR()" in html, "sem fallback SpeechRecognition"
    assert "SpeechRecognition || window.webkitSpeechRecognition" in html
    assert "não grava áudio" in html, "sem mensagem honesta para digitação"


# --- foto → OCR na seção de investimento --------------------------------------


def test_botao_foto_na_etapa_investimento(html):
    sec = _step_section(html, 3)
    assert 'onclick="fotoOrcamentoAbrir()"' in sec
    assert "foto do orçamento" in sec
    m = re.search(r"function fotoOrcamentoAbrir\(\).*?\}", html, re.S)
    assert m and "capexUploadPick()" in m.group(0)


def test_fluxo_capex_revisavel_preservado(html):
    """A foto/PDF segue para /ai/capex-extract com prévia antes de aplicar."""
    for marker in ('id="capexOrcamentoFile"', "'/ai/capex-extract'",
                   'id="capexPreview"', "aplicarCapexPreview",
                   "Confira os itens antes de adicionar"):
        assert marker in html, f"{marker} ausente — fluxo revisável quebrado"


# --- pré-preenchimento revisável por seção -------------------------------------


def test_apply_marca_campos_para_revisao(html):
    """Todo campo preenchido recebe o badge 'sugerido pela IA — confirme'."""
    assert "function aiVoiceApply(data, sourceText, reply)" in html
    # UXF-7: markEst ganhou rastreio de fonte/cadeia — o badge continua
    # marcando para revisão, agora com origem 'ia' (nunca limpa a cadeia).
    assert "markEst(fid, 'sugerido pela IA — confirme', 'ia'" in html
    assert "markEst('trilhaMunicipio', 'sugerido pela IA — confirme', 'ia'" in html


def test_resumo_agrupado_por_secao(html):
    """O resumo do que foi reconhecido sai separado por etapa da Trilha."""
    assert "const AI_NODE_STEP" in html
    assert "const AI_STEP_LABEL" in html
    assert "porStep" in html
    for frag in ("Etapa 1", "Etapa 2", "Etapa 3"):
        assert frag in html, f"rótulo '{frag}' ausente no agrupamento"


def test_municipio_extraido_aplicado_no_select(html):
    """O nó 'municipio' do extrator casa com as opções oficiais do select."""
    assert "function _aiApplyMunicipio(nome)" in html
    assert "trilhaMunicipio" in html
    assert "municipio" in html


def test_mic_da_etapa1_com_modo_servidor(html):
    """Sem Web Speech API, o mic da etapa 1 grava e transcreve no servidor."""
    assert "_aiMicServerMode" in html
    m = re.search(r"function _aiMicToggleServer\(\).*?falarTemMic|async function _aiMicToggleServer\(\)", html, re.S)
    assert m, "modo servidor do mic da etapa 1 ausente"
    assert "aiTranscript" in html


# --- contrato de backend consumido pela UI ------------------------------------


def test_contrato_audio_endpoint_para_ui(client, monkeypatch):
    """O payload de /ai/voice-extract-audio traz as chaves que a UI consome:
    transcript (revisão), extraction.extracted_nodes (apply), stt_engine e
    missing_human_nodes (próximos passos)."""
    import base64

    import httpx
    from unittest.mock import Mock

    def _fake_post(url, **kw):
        resp = Mock()
        resp.raise_for_status = Mock()
        resp.json = Mock(return_value={
            "choices": [{"message": {"content": "relato de teste"}}]
        })
        return resp

    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("AI_ALLOW_FREE_TIER_PII", "true")
    monkeypatch.setattr(httpx, "post", _fake_post)
    res = client.post("/ai/voice-extract-audio", json={
        "audio_base64": base64.b64encode(b"fake").decode(),
        "media_type": "audio/webm",
    })
    assert res.status_code == 200
    body = res.json()
    assert isinstance(body["transcript"], str) and body["transcript"]
    assert body["stt_engine"].startswith("openrouter:")
    for n in body["extraction"]["extracted_nodes"]:
        assert {"node_key", "extracted_value", "confidence"} <= set(n)
    assert "missing_human_nodes" in body
