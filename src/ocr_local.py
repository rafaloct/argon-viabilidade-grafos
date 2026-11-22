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
  caminho de imagem funciona;
- truncamento nunca é silencioso (AUD-MET-23): os limites de
  ``_MAX_TEXTO``/``_MAX_PAGINAS_OCR`` cortam a leitura, então o retorno
  carrega ``truncado``/``paginas_lidas``/``paginas_total`` (ver
  ``OcrResult``) e o próprio texto recebe um marcador visível de
  "leitura parcial" — o chamador pode sinalizar o anexo em vez de
  tratar o documento como completo.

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

# Marcador embutido no próprio texto devolvido quando há corte — assim a
# sinalização sobrevive a chamadores que só enxergam ``str`` (inclusive o
# prompt do classificador, que passa a saber que o documento é parcial).
MARCADOR_LEITURA_PARCIAL = "\n[leitura parcial — texto truncado]"


class OcrResult(str):
    """Texto extraído por OCR + metadados de cobertura da leitura.

    Subclasse de ``str`` para preservar 100 % do contrato legado
    (``Optional[str]``): igualdade, ``in``, fatiamento e ``if txt:``
    continuam funcionando. Os campos extras carregam o equivalente à
    tupla ``(texto, truncado, paginas_lidas, paginas_total)`` pedida pela
    recomendação AUD-MET-23 — ``as_tuple()`` devolve essa tupla.
    """

    texto: str
    truncado: bool
    paginas_lidas: int
    paginas_total: int

    def __new__(cls, texto: str, truncado: bool = False,
                paginas_lidas: int = 1, paginas_total: int = 1):
        obj = str.__new__(cls, texto)
        obj.texto = texto
        obj.truncado = truncado
        obj.paginas_lidas = paginas_lidas
        obj.paginas_total = paginas_total
        return obj

    def as_tuple(self):
        return (self.texto, self.truncado,
                self.paginas_lidas, self.paginas_total)


def aviso_leitura_parcial(res) -> Optional[str]:
    """Mensagem de "leitura parcial" para o operador, ou ``None``.

    Aceita ``OcrResult`` ou qualquer ``str`` (mocks/legado): sem o
    atributo ``truncado`` retorna ``None`` — nunca levanta."""
    if not getattr(res, "truncado", False):
        return None
    lidas = getattr(res, "paginas_lidas", 1)
    total = getattr(res, "paginas_total", 1)
    if total > lidas:
        return f"leitura parcial do documento ({lidas}/{total} páginas)"
    return "leitura parcial do documento (texto truncado)"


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


def ocr_imagem(conteudo: bytes, lang: Optional[str] = None
               ) -> Optional[OcrResult]:
    """Roda tesseract sobre bytes de imagem (png/jpeg/tiff...).

    Devolve ``OcrResult`` (subclasse de ``str`` com o texto, strip, cap
    ``_MAX_TEXTO``) ou ``None`` — nunca levanta. Texto maior que o cap é
    cortado **com sinalização**: ``truncado=True`` e o marcador
    ``MARCADOR_LEITURA_PARCIAL`` é anexado ao próprio texto.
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
            truncado = len(texto) > _MAX_TEXTO
            if truncado:
                texto = texto[:_MAX_TEXTO] + MARCADOR_LEITURA_PARCIAL
            return OcrResult(texto, truncado=truncado,
                             paginas_lidas=1, paginas_total=1)
        # rc=0 mas sem texto — imagem legível vazia; não vale tentar outra
        # língua, o resultado seria o mesmo.
        return None
    return None


def ocr_pdf(conteudo: bytes, max_paginas: int = _MAX_PAGINAS_OCR
            ) -> Optional[OcrResult]:
    """OCR de PDF sem camada de texto: rasteriza até ``max_paginas`` via
    pypdfium2 (import-guarded) e roda tesseract em cada página.

    Devolve ``OcrResult`` (subclasse de ``str`` com o texto concatenado)
    ou ``None`` — nunca levanta. ``truncado=True`` quando o PDF tem mais
    páginas que ``max_paginas`` ou o texto passa de ``_MAX_TEXTO``; nesse
    caso o marcador ``MARCADOR_LEITURA_PARCIAL`` é anexado ao texto e
    ``paginas_lidas``/``paginas_total`` informam a cobertura real."""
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
    paginas_total = 0
    paginas_lidas = 0
    truncado = False
    try:
        paginas_total = len(pdf)
        n = min(paginas_total, max(1, int(max_paginas)))
        truncado = paginas_total > n
        for i in range(n):
            paginas_lidas += 1
            try:
                bitmap = pdf[i].render(scale=_PDF_SCALE)
                buf = io.BytesIO()
                bitmap.to_pil().save(buf, format="PNG")
            except Exception as exc:
                log.warning("ocr_local: falha ao rasterizar página %s (%s)",
                            i, exc)
                continue
            texto_pag = ocr_imagem(buf.getvalue())
            if texto_pag:
                if getattr(texto_pag, "truncado", False):
                    truncado = True
                    texto_pag = texto_pag.replace(
                        MARCADOR_LEITURA_PARCIAL, "")
                partes.append(str(texto_pag))
    except Exception as exc:
        log.warning("ocr_local: iteração de páginas falhou (%s)", exc)
    finally:
        try:
            pdf.close()
        except Exception:
            pass
    if not partes:
        return None
    texto = "\n".join(partes)
    if len(texto) > _MAX_TEXTO:
        texto = texto[:_MAX_TEXTO]
        truncado = True
    if truncado:
        texto += MARCADOR_LEITURA_PARCIAL
    return OcrResult(texto, truncado=truncado,
                     paginas_lidas=paginas_lidas,
                     paginas_total=paginas_total)
