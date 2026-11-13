"""Pacote completo de export bancário (ZIP) — projeto → dossiê → vault.

Reúne todos os artefatos gerados pela plataforma para um projeto:
workbook Excel auditado, deck executivo PPTX, Projeto Definitivo PDF,
Carta Consulta HTML, payload e-FNO JSON e um manifesto de rastreabilidade.

Usado pelo endpoint ``GET /projects/{id}/export/pacote`` e enriquece o
ZIP de despacho dos processos de atendimento (pipeline projeto → vault).
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from src import documents, export_xlsx, presentations


def _san(nome: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]", "_", nome)


def build_pacote_zip(kpis: Dict[str, Any], inp: Any,
                     meta: Optional[Dict[str, Any]] = None) -> bytes:
    """Monta o ZIP do pacote de export completo.

    ``meta`` aceita ``project_id`` e ``numero_processo`` para o manifesto.
    Falhas em artefatos individuais não derrubam o pacote — o item
    problemático é listado no manifesto.
    """
    meta = meta or {}
    gerados: Dict[str, bytes] = {}
    falhas: Dict[str, str] = {}

    try:
        gerados["workbook_bancario.xlsx"] = export_xlsx.generate_viability_xlsx(
            kpis, inp).getvalue()
    except Exception as exc:  # noqa: BLE001 — artefato independente
        falhas["workbook_bancario.xlsx"] = str(exc)

    try:
        gerados["deck_executivo.pptx"] = presentations.generate_presentation_pptx(
            kpis, inp)
    except Exception as exc:  # noqa: BLE001
        falhas["deck_executivo.pptx"] = str(exc)

    try:
        gerados["projeto_definitivo.pdf"] = documents.render_pdf(
            kpis, inp, definitivo=True)
    except Exception as exc:  # noqa: BLE001
        falhas["projeto_definitivo.pdf"] = str(exc)

    try:
        gerados["carta_consulta.pdf"] = documents.render_pdf(
            kpis, inp, definitivo=False)
    except Exception as exc:  # noqa: BLE001
        falhas["carta_consulta.pdf"] = str(exc)

    try:
        gerados["carta_consulta.html"] = documents.render_carta_consulta(
            kpis, inp).encode("utf-8")
    except Exception as exc:  # noqa: BLE001
        falhas["carta_consulta.html"] = str(exc)

    try:
        gerados["efno_payload.json"] = json.dumps(
            documents.generate_efno_payload(kpis, inp),
            ensure_ascii=False, indent=2).encode("utf-8")
    except Exception as exc:  # noqa: BLE001
        falhas["efno_payload.json"] = str(exc)

    razao = getattr(inp, "razao_social", None) or "Projeto"
    municipio = getattr(inp, "municipio", None) or "—"
    fundo = (kpis.get("capa_documento") or {}).get("programa_fomento") or "—"

    manifesto = [
        "# Pacote de Export — Desenvolve TO",
        "",
        f"**Proponente**: {razao}",
        f"**Município**: {municipio}",
        f"**Fundo competente**: {fundo}",
    ]
    if meta.get("project_id"):
        manifesto.append(f"**Projeto**: `{meta['project_id']}`")
    if meta.get("numero_processo"):
        manifesto.append(f"**Processo**: {meta['numero_processo']}")
    manifesto += [
        f"**Gerado em**: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Conteúdo",
        "",
        "| Arquivo | Conteúdo |",
        "|---|---|",
        "| `workbook_bancario.xlsx` | Dossiê Excel auditado (Usos/Fontes, DRE, Fluxo, Dívida, ICSD, CAPEX, Pessoal, Capital de Giro, Embalagem, TIR, Estresse) |",
        "| `deck_executivo.pptx` | Apresentação bancária executiva (capa, KPIs, Usos/Fontes, projeção, enquadramento, protocolo) |",
        "| `projeto_definitivo.pdf` | Projeto Definitivo — documento bancário completo |",
        "| `carta_consulta.pdf` / `.html` | Carta Consulta FNO — consulta prévia de enquadramento |",
        "| `efno_payload.json` | Payload e-FNO Digital BASA (CMN 4.889 / MCR-10) |",
    ]
    if falhas:
        manifesto += ["", "## Artefatos não gerados", ""]
        manifesto += [f"- `{nome}`: {erro}" for nome, erro in falhas.items()]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, blob in gerados.items():
            z.writestr(_san(nome), blob)
        z.writestr("MANIFESTO.md", "\n".join(manifesto).encode("utf-8"))
    return buf.getvalue()
