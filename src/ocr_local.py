"""OCR local (tesseract) — último fallback da cadeia de leitura (M100).

Quando o modelo de visão da cadeia OpenRouter falha (quota, timeout,
modelo texto-only) ou o PDF não tem camada de texto (documento escaneado),
o binário ``tesseract`` lê a imagem/página no próprio container — sem rede
e sem custo — e o texto resultante segue o caminho normal de
classificação/extração via LLM (texto), que costuma ter fallback próprio.

Honestidade:

- nunca levanta exceção — indisponível/erro → ``None`` e o fluxo degrada
  exatamente como antes (``sem_llm`` / "conteúdo não legível");
- o chamador registra ``metodo_extracao`` ``imagem_ocr``/``pdf_ocr`` para o
  operador saber que o texto veio de OCR local, não do modelo de visão;
- tesseract ausente do container → ``ocr_disponivel()`` ``False`` e as
  funções retornam ``None`` (fail-open, zero dependência obrigatória);
- rasterização de PDF é import-guarded em ``pypdfium2`` — sem a lib, só o
  caminho de imagem funciona.

Env:

- ``TESSERACT_CMD`` — caminho/nome do binário (default ``tesseract``);
- ``OCR_TESSERACT_LANG`` — idioma preferido (default ``por``). Se o
  traineddata não estiver instalado, tenta ``eng`` e depois o default do
  binário, nessa ordem.
"""

from __future__ import annotations

import io
import logging
import os
import shutil
import subprocess
from typing import List, Optional

log = logging.getLogger(__name__)

_TIMEOUT_S = 60.0
_MAX_TEXTO = 12_000
_MAX_PAGINAS_OCR = 5
_PDF_SCALE = 3.0  # ~216 dpi — equilíbrio entre nitidez e custo de CPU


def _cmd() -> str:
    return os.environ.get("TESSERACT_CMD", "tesseract")


def _langs() -> List[Optional[str]]:
    preferida = (os.environ.get("OCR_TESSERACT_LANG") or "por").strip()
    cadeia: List[Optional[str]] = []
    for lang in (preferida, "eng", None):
        if lang and lang not in cadeia:
            cadeia.append(lang)
    cadeia.append(None)  # default do binário
    return cadeia


def ocr_disponivel() -> bool:
    """``True`` se o binário tesseract está no PATH (ou em TESSERACT_CMD)."""
    return shutil.which(_cmd()) is not None


def ocr_imagem(conteudo: bytes, lang: Optional[str] = None) -> Optional[str]:
    """Roda tesseract sobre bytes de imagem (png/jpeg/tiff...).

    Devolve o texto (strip, cap ``_MAX_TEXTO``) ou ``None`` — nunca levanta.
    ``lang=None`` percorre a cadeia de idiomas de ``_langs()``; passando um
    idioma explícito tenta só ele (e o default do binário como última
    chance é responsabilidade do chamador via ``_langs``)."""
    if not conteudo or not ocr_disponivel():
        return None
    langs = [lang] if lang else _langs()
    for tentativa in langs:
        args = [_cmd(), "stdin", "stdout"]
        if tentativa:
            args += ["-l", tentativa]
        try:
            proc = subprocess.run(
                args, input=conteudo, capture_output=True,
                timeout=_TIMEOUT_S, check=False)
        except Exception as exc:  # timeout, OSError, etc.
            log.warning("ocr_local: tesseract falhou (%s)", exc)
            continue
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace").strip()
            log.warning(
                "ocr_local: tesseract rc=%s lang=%s: %s",
                proc.returncode, tentativa, err[:200])
            continue
        texto = proc.stdout.decode("utf-8", errors="replace").strip()
        if texto:
            return texto[:_MAX_TEXTO]
        # rc=0 mas sem texto — imagem legível vazia; não vale tentar outra
        # língua, o resultado seria o mesmo.
        return None
    return None


def ocr_pdf(conteudo: bytes, max_paginas: int = _MAX_PAGINAS_OCR
            ) -> Optional[str]:
    """OCR de PDF sem camada de texto: rasteriza até ``max_paginas`` via
    pypdfium2 (import-guarded) e roda tesseract em cada página.

    Devolve o texto concatenado ou ``None`` — nunca levanta."""
    if not conteudo or not ocr_disponivel():
        return None
    try:
        import pypdfium2 as pdfium  # type: ignore
    except ImportError:
        log.warning("ocr_local: pypdfium2 ausente — pdf_ocr indisponível")
        return None
    try:
        pdf = pdfium.PdfDocument(conteudo)
    except Exception as exc:
        log.warning("ocr_local: pdfium não abriu o PDF (%s)", exc)
        return None
    partes: List[str] = []
    try:
        n = min(len(pdf), max(1, int(max_paginas)))
        for i in range(n):
            try:
                bitmap = pdf[i].render(scale=_PDF_SCALE)
                buf = io.BytesIO()
                bitmap.to_pil().save(buf, format="PNG")
            except Exception as exc:
                log.warning("ocr_local: falha ao rasterizar página %s (%s)",
                            i, exc)
                continue
            texto = ocr_imagem(buf.getvalue())
            if texto:
                partes.append(texto)
    except Exception as exc:
        log.warning("ocr_local: iteração de páginas falhou (%s)", exc)
    finally:
        try:
            pdf.close()
        except Exception:
            pass
    if not partes:
        return None
    return "\n".join(partes)[:_MAX_TEXTO]
