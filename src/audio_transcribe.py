"""STT server-side — transcrição de áudio via OpenRouter (modelo omni).

Complementa a transcrição client-side (Web Speech API em
``static_index.html``) para produtores cujo navegador não a suporta. O áudio é
enviado inline (``input_audio`` base64, formato OpenAI-compat) para um modelo
omni com capacidade de áudio configurável por ``AI_STT_MODEL``.

Fronteira de falha: ``transcribe_audio`` **nunca** levanta exceção — chave
ausente, timeout, erro HTTP, formato recusado pelo modelo ou resposta vazia
retornam ``None`` com ``logging.warning``. O endpoint
``POST /ai/voice-extract-audio`` converte ``None`` em HTTP 501 orientando o
cliente ao fallback ``POST /ai/voice-extract`` (texto já transcrito).

LGPD: áudio não é sanitizável, logo é PII presumida — modelos ``:free`` só
recebem áudio quando ``AI_ALLOW_FREE_TIER_PII`` está explicitamente ativa;
caso contrário ``transcribe_audio`` retorna ``None`` sem chamar o provider.
"""

from __future__ import annotations

import base64
import logging
import os
from typing import Optional, Tuple

from src import aws_bedrock, guardrails

logger = logging.getLogger(__name__)

DEFAULT_STT_MODEL = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"

STT_TIMEOUT_SECONDS = 60.0

_STT_PROMPT = (
    "Transcreva este áudio em português do Brasil. "
    "Responda apenas com a transcrição literal, sem comentários."
)

# MIME type (sem parâmetros ``;codecs=...``) → ``format`` do input_audio.
_MEDIA_TYPE_TO_FORMAT = {
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/vnd.wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "application/ogg": "ogg",
}


def audio_format_for_media_type(media_type: str) -> Optional[str]:
    """Deriva o ``format`` (wav|mp3|webm|ogg) do content-type; ``None`` para
    MIME não mapeado — nunca adivinhar ``wav`` (AUD-MET-18: ``audio/aac`` e
    ``application/octet-stream`` viravam wav silenciosamente). O endpoint
    converte ``None`` em HTTP 415."""
    mt = (media_type or "").split(";")[0].strip().lower()
    return _MEDIA_TYPE_TO_FORMAT.get(mt)


def _stt_config() -> Optional[Tuple[str, str, str]]:
    """(api_url, api_key, model) quando OPENROUTER_API_KEY está configurada."""
    key = (os.environ.get("OPENROUTER_API_KEY") or "").strip()
    if not key:
        return None
    base = (os.environ.get("OPENROUTER_BASE_URL")
            or "https://openrouter.ai/api/v1").rstrip("/")
    model = (os.environ.get("AI_STT_MODEL") or DEFAULT_STT_MODEL).strip()
    return f"{base}/chat/completions", key, model


def stt_engine_id() -> str:
    """Identificador do backend STT para o campo ``stt_engine`` da resposta."""
    cfg = _stt_config()
    if cfg is None:
        return "unavailable"
    return f"openrouter:{cfg[2]}"


def transcribe_audio(audio_bytes: bytes, media_type: str) -> Optional[str]:
    """Transcreve ``audio_bytes`` via modelo omni no OpenRouter.

    Retorna o texto transcrito ou ``None`` em qualquer falha (sem exceção):
    provider não configurado, payload vazio, erro de rede/HTTP ou resposta
    sem conteúdo. Áudio é PII presumida: modelo ``:free`` é recusado salvo
    ``AI_ALLOW_FREE_TIER_PII`` ativa. O chamador decide o fallback
    (501 → ``/ai/voice-extract``).
    """
    cfg = _stt_config()
    if cfg is None:
        logger.warning(
            "voice-extract-audio: OPENROUTER_API_KEY ausente — STT indisponível"
        )
        return None
    if not audio_bytes:
        logger.warning("voice-extract-audio: payload de áudio vazio")
        return None

    blocked = aws_bedrock.bedrock_live_block()
    if blocked:
        logger.warning(
            "voice-extract-audio: STT OpenRouter bloqueado pela governança Bedrock (%s)", blocked
        )
        return None

    url, key, model = cfg
    if guardrails.is_free_model(model, url) and not guardrails.free_tier_pii_allowed():
        logger.warning(
            "voice-extract-audio: modelo :free recusado para áudio (PII "
            "presumida) — configure AI_STT_MODEL pago ou ative "
            "AI_ALLOW_FREE_TIER_PII"
        )
        return None
    fmt = audio_format_for_media_type(media_type)
    if fmt is None:
        logger.warning(
            "voice-extract-audio: media_type não suportado %r — recusando "
            "(o endpoint devolve 415)", media_type,
        )
        return None
    import httpx
    try:
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "temperature": 0,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "input_audio",
                                "input_audio": {
                                    "data": base64.b64encode(audio_bytes).decode("ascii"),
                                    "format": fmt,
                                },
                            },
                            {"type": "text", "text": _STT_PROMPT},
                        ],
                    }
                ],
            },
            timeout=STT_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        transcript = (content or "").strip()
        if not transcript:
            raise ValueError("resposta do STT sem texto")
        return transcript
    except Exception as exc:
        logger.warning(
            "voice-extract-audio: STT %s falhou (%s: %s)",
            model, type(exc).__name__, exc,
        )
        return None
