"""Pós-geração de workbooks .xlsx — cache de fórmulas via LibreOffice headless (FILA-XLSX-01).

Nem ``openpyxl`` nem ``xlsxwriter`` avaliam fórmulas ao salvar: células com
fórmula ficam sem valor em cache e leitores ``data_only=True`` (web, mobile,
parsers bancários) enxergam ``None``. Esta etapa regrava o workbook através de
``soffice --headless --convert-to xlsx``, que materializa o resultado de cada
fórmula no próprio arquivo (cache OOXML), preservando as fórmulas para
auditoria no Excel/LibreOffice.

Garantias operacionais:

- **Perfil isolado**: cada chamada usa ``-env:UserInstallation`` em diretório
  temporário próprio, sem tocar o perfil do usuário e sem estado entre runs —
  seguro para chamadas concorrentes (o pacote gera artefatos em thread pool).
- **Recálculo forçado**: o perfil temporário é semeado com
  ``OOXMLRecalcMode=0`` (always recalculate), eliminando dependência da
  política de recálculo da instalação local.
- **Timeout**: ``XLSX_SOFFICE_TIMEOUT_S`` (default 120 s) mata o subprocesso;
  sem hang no request de export.
- **Fail-open por artefato**: binário ausente, falha de conversão ou saída
  inválida devolvem o blob original (fórmulas intactas, sem cache) — o dossiê
  nunca perde a planilha por causa desta etapa.

Variáveis de ambiente:

| Variável | Uso |
| :--- | :--- |
| ``XLSX_SOFFICE_BIN`` | Caminho do binário soffice/libreoffice (default: ``PATH``) |
| ``XLSX_SOFFICE_RECALC`` | ``0``/``false``/``off`` desliga a etapa (default: ligada) |
| ``XLSX_SOFFICE_TIMEOUT_S`` | Timeout da conversão em segundos (default: 120) |
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

ENV_SOFFICE_BIN = "XLSX_SOFFICE_BIN"
ENV_RECALC_ENABLED = "XLSX_SOFFICE_RECALC"
ENV_TIMEOUT_S = "XLSX_SOFFICE_TIMEOUT_S"

DEFAULT_TIMEOUT_S = 120.0

# Perfil mínimo forçando recálculo integral no load (OOXMLRecalcMode=0 e
# ODFRecalcMode=0 = "always recalculate"). Sem isso, instalações com política
# "never/prompt" poderiam converter sem reavaliar fórmulas sem cache.
_PROFILE_XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item>
 <item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="ODFRecalcMode" oor:op="fuse"><value>0</value></prop></item>
</oor:items>
"""


def soffice_binary() -> Optional[str]:
    """Binário LibreOffice configurado (env) ou encontrado no PATH."""
    env_bin = os.environ.get(ENV_SOFFICE_BIN, "").strip()
    if env_bin:
        return env_bin
    return shutil.which("soffice") or shutil.which("libreoffice")


def recalc_enabled() -> bool:
    return os.environ.get(ENV_RECALC_ENABLED, "1").strip().lower() not in (
        "0", "false", "off", "no",
    )


def recalc_timeout_s() -> float:
    try:
        val = float(os.environ.get(ENV_TIMEOUT_S, DEFAULT_TIMEOUT_S))
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_S
    return val if val > 0 else DEFAULT_TIMEOUT_S


def recalculate_xlsx_bytes(blob: bytes, timeout_s: Optional[float] = None) -> bytes:
    """Devolve o workbook com o cache de fórmulas materializado pelo LibreOffice.

    Em qualquer falha (sem soffice, timeout, rc != 0, saída ausente/inválida)
    retorna ``blob`` inalterado — degradação honesta, nunca perde o artefato.
    """
    if not recalc_enabled():
        return blob
    soffice = soffice_binary()
    if not soffice:
        logger.warning(
            "xlsx_recalc: soffice ausente — workbook segue com fórmulas sem cache "
            "(instalar libreoffice-calc-nogui ou definir %s)", ENV_SOFFICE_BIN,
        )
        return blob
    timeout = timeout_s if timeout_s is not None else recalc_timeout_s()
    try:
        with tempfile.TemporaryDirectory(prefix="xlsx-recalc-") as td:
            tdir = Path(td)
            src = tdir / "in.xlsx"
            src.write_bytes(blob)
            out_dir = tdir / "out"
            out_dir.mkdir()
            profile = tdir / "loprofile"
            (profile / "user").mkdir(parents=True)
            (profile / "user" / "registrymodifications.xcu").write_text(
                _PROFILE_XCU, encoding="utf-8")
            proc = subprocess.run(
                [
                    soffice, "--headless", "--norestore", "--nologo",
                    "--nofirststartwizard",
                    f"-env:UserInstallation={profile.as_uri()}",
                    "--convert-to", "xlsx",
                    "--outdir", str(out_dir),
                    str(src),
                ],
                capture_output=True, timeout=timeout, check=False,
            )
            out_file = out_dir / src.name
            if proc.returncode != 0 or not out_file.is_file():
                logger.warning(
                    "xlsx_recalc: conversão falhou (rc=%s, stderr=%.200s) — "
                    "workbook segue sem cache", proc.returncode,
                    (proc.stderr or proc.stdout or b"").decode("utf-8", "replace"),
                )
                return blob
            recalced = out_file.read_bytes()
            if not recalced.startswith(b"PK"):
                logger.warning("xlsx_recalc: saída não é um .xlsx válido — usando original")
                return blob
            return recalced
    except Exception as exc:  # noqa: BLE001 — fail-open por artefato
        logger.warning("xlsx_recalc: erro na etapa soffice (%s) — usando workbook sem cache", exc)
        return blob
