"""Pacote completo de export bancário (ZIP) — projeto → dossiê → vault.

Reúne todos os artefatos gerados pela plataforma para um projeto:
workbook Excel auditado, deck executivo PPTX, Projeto Definitivo PDF,
Carta Consulta HTML, payload e-FNO JSON e um manifesto de rastreabilidade.

Desde o M90 o ZIP segue o layout do **dossiê eletrônico BASA**: os
documentos exigidos pelo checklist documental são agrupados em pastas por
fase do processo de crédito (cadastro, projeto, garantia, licenciamento,
contratação), os artefatos gerados vão para ``02_PROJETO/`` e cada pasta
carrega ``_PENDENTES.txt`` listando honestamente o que ainda falta anexar.
Desde o M91 o arquivo é aberto por ``00_REVISAO_BANCARIA/`` — o parecer
pré-protocolo simulado (revisão bancária), primeiro membro do ZIP.

Usado pelo endpoint ``GET /projects/{id}/export/pacote`` e enriquece o
ZIP de despacho dos processos de atendimento (pipeline projeto → vault).
"""

from __future__ import annotations

import dataclasses
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src import (
    checklist_documental,
    credit_review,
    documents,
    export_xlsx,
    opportunities,
    presentations,
)


# Pastas do dossiê eletrônico por fase do processo de crédito, no padrão
# de organização adotado pelo checklist do agente financeiro (BASA e demais).
_FASES_DOSSIE: List[tuple[str, str]] = [
    ("01_CADASTRO", "cadastro"),
    ("02_PROJETO", "projeto"),
    ("03_GARANTIA", "garantia"),
    ("04_LICENCIAMENTO", "licenciamento"),
    ("05_CONTRATACAO", "contratacao"),
]

_PASTA_PROJETO = "02_PROJETO"
_PARECER_PATH = "00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md"


def _san(nome: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_./-]", "_", nome)


def _pendentes_por_fase(inp: Any, kpis: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    """Documentos exigidos por fase, deduplicados — origem: checklist
    documental por linha de crédito elegível (base legal verificável)."""
    inputs_dict = (
        dataclasses.asdict(inp) if dataclasses.is_dataclass(inp) else {}
    )
    enquadramento = kpis.get("enquadramento_e_financiadores") or {}
    try:
        chk = checklist_documental.aplicar_checklist(inputs_dict, enquadramento)
    except Exception:  # noqa: BLE001 — checklist não pode quebrar o pacote
        chk = {}
    por_fase: Dict[str, Dict[str, Dict[str, Any]]] = {
        fase: {} for _pasta, fase in _FASES_DOSSIE
    }
    for bloco in chk.get("checklist") or []:
        for d in bloco.get("documentos") or []:
            fase = str(d.get("fase") or "")
            if fase not in por_fase:
                continue
            chave = str(d.get("doc") or "")
            if not chave or chave in por_fase[fase]:
                continue
            por_fase[fase][chave] = {
                "doc": chave,
                "linha": bloco.get("nome"),
                "obrigatorio": bool(d.get("obrigatorio")),
                "bloqueia_protocolo": bool(d.get("bloqueia_protocolo")),
                "orgao_emissor": d.get("orgao_emissor") or "",
                "base_legal": d.get("base_legal") or "",
            }
    return {fase: list(docs.values()) for fase, docs in por_fase.items()}


def _pendentes_txt(fase: str, docs: List[Dict[str, Any]]) -> str:
    titulo = fase.upper()
    linhas = [
        f"DOCUMENTOS PENDENTES — FASE {titulo}",
        "=" * 60,
        "",
        "Itens exigidos pelo checklist documental das linhas de crédito",
        "elegíveis do projeto que NÃO foram gerados por esta plataforma.",
        "Anexe cada documento nesta pasta antes do protocolo.",
        "",
    ]
    if not docs:
        linhas.append(
            "Nenhum documento adicional mapeado para esta fase nas linhas "
            "de crédito resolvidas — confirme com o gestor da operação."
        )
    else:
        bloqueantes = [d for d in docs if d["bloqueia_protocolo"]]
        linhas.append(
            f"Total: {len(docs)} documento(s) — {len(bloqueantes)} "
            "bloqueante(s) de protocolo."
        )
        linhas.append("")
        for d in docs:
            marca = " [BLOQUEIA PROTOCOLO]" if d["bloqueia_protocolo"] else \
                (" [OBRIGATÓRIO]" if d["obrigatorio"] else " [CONDICIONAL]")
            linhas.append(f"* {d['doc']}{marca}")
            linhas.append(f"    Linha: {d['linha']}")
            if d["orgao_emissor"]:
                linhas.append(f"    Emissor: {d['orgao_emissor']}")
            if d["base_legal"]:
                linhas.append(f"    Base: {d['base_legal']}")
            linhas.append("")
    return "\n".join(linhas)


def _oportunidades_txt(inp: Any) -> tuple[str, int]:
    """Lista textual das oportunidades convergentes (mesmo radar do doc/XLSX)."""
    payload = {
        "municipio": getattr(inp, "municipio", "") or "",
        "produto_principal": getattr(inp, "produto_principal", "") or "",
        "subproduto_nome": getattr(inp, "subproduto_nome", "") or "",
        "setor": getattr(inp, "setor", "") or "",
    }
    try:
        match = opportunities.opportunities_for_project(payload, limite=12)
    except Exception:  # noqa: BLE001
        match = {"municipio": payload["municipio"], "total_municipio": 0,
                 "oportunidades": [], "indisponivel": True}
    linhas = [
        "OPORTUNIDADES DE FOMENTO CONVERGENTES",
        "=" * 60,
        "Radar live + snapshot da plataforma. Confirmar situação, exigências",
        "e prazos na fonte oficial antes do protocolo — a listagem não",
        "constitui garantia de concessão.",
        "",
    ]
    opps = match.get("oportunidades") or []
    if not opps:
        linhas.append(
            "Radar indisponível no momento da emissão."
            if match.get("indisponivel")
            else "Nenhuma oportunidade adicional mapeada para o município."
        )
    else:
        linhas.append(
            f"Município: {match.get('municipio')} — "
            f"{match.get('total_municipio', 0)} mapeadas, "
            f"{len(opps)} mais convergentes abaixo."
        )
        linhas.append("")
        for o in opps:
            valor = (
                f"R$ {float(o['valor_global']):,.2f}".replace(",", "X")
                .replace(".", ",").replace("X", ".")
                if o.get("valor_global") is not None else "—"
            )
            linhas.append(f"* {o.get('titulo')}")
            linhas.append(f"    ID: {o.get('id')} | {o.get('categoria')}")
            linhas.append(f"    Fonte: {o.get('fonte')} · {o.get('orgao_concessor') or '—'}")
            linhas.append(f"    Valor: {valor} | {o.get('status')} | {o.get('prazo_submissao')}")
            if o.get("link_oficial"):
                linhas.append(f"    Link: {o['link_oficial']}")
            linhas.append("")
    return "\n".join(linhas), len(opps)


def build_pacote_zip(kpis: Dict[str, Any], inp: Any,
                     meta: Optional[Dict[str, Any]] = None) -> bytes:
    """Monta o ZIP do pacote de export no layout dossiê eletrônico.

    ``meta`` aceita ``project_id`` e ``numero_processo`` para o manifesto.
    Falhas em artefatos individuais não derrubam o pacote — o item
    problemático é listado no manifesto.
    """
    meta = meta or {}
    gerados: Dict[str, bytes] = {}
    falhas: Dict[str, str] = {}

    # Parecer pré-protocolo (revisão bancária simulada) abre o dossiê — é a
    # primeira leitura do gestor antes dos artefatos do projeto.
    try:
        gerados[_PARECER_PATH] = (
            credit_review.render_parecer_markdown(
                credit_review.build_credit_review(kpis, inp), inp
            ).encode("utf-8"))
    except Exception as exc:  # noqa: BLE001 — artefato independente
        falhas["Parecer_Pre_Protocolo.md"] = str(exc)

    try:
        gerados[f"{_PASTA_PROJETO}/Planilha_Viabilidade.xlsx"] = (
            export_xlsx.generate_viability_xlsx(kpis, inp).getvalue())
    except Exception as exc:  # noqa: BLE001 — artefato independente
        falhas["Planilha_Viabilidade.xlsx"] = str(exc)

    try:
        gerados[f"{_PASTA_PROJETO}/Deck_Executivo.pptx"] = (
            presentations.generate_presentation_pptx(kpis, inp))
    except Exception as exc:  # noqa: BLE001
        falhas["Deck_Executivo.pptx"] = str(exc)

    try:
        gerados[f"{_PASTA_PROJETO}/Projeto_Definitivo.pdf"] = (
            documents.render_pdf(kpis, inp, definitivo=True))
    except Exception as exc:  # noqa: BLE001
        falhas["Projeto_Definitivo.pdf"] = str(exc)

    try:
        gerados[f"{_PASTA_PROJETO}/Carta_Consulta.pdf"] = (
            documents.render_pdf(kpis, inp, definitivo=False))
    except Exception as exc:  # noqa: BLE001
        falhas["Carta_Consulta.pdf"] = str(exc)

    try:
        gerados[f"{_PASTA_PROJETO}/Carta_Consulta.html"] = (
            documents.render_carta_consulta(kpis, inp).encode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        falhas["Carta_Consulta.html"] = str(exc)

    try:
        gerados[f"{_PASTA_PROJETO}/Payload_eFNO.json"] = json.dumps(
            documents.generate_efno_payload(kpis, inp),
            ensure_ascii=False, indent=2).encode("utf-8")
    except Exception as exc:  # noqa: BLE001
        falhas["Payload_eFNO.json"] = str(exc)

    try:
        opps_txt, n_opps = _oportunidades_txt(inp)
        gerados[f"{_PASTA_PROJETO}/Oportunidades_Convergentes.txt"] = (
            opps_txt.encode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        n_opps = 0
        falhas["Oportunidades_Convergentes.txt"] = str(exc)

    pendentes = _pendentes_por_fase(inp, kpis)

    razao = getattr(inp, "razao_social", None) or "Projeto"
    municipio = getattr(inp, "municipio", None) or "—"
    fundo = (kpis.get("capa_documento") or {}).get("programa_fomento") or "—"

    manifesto = [
        "# Dossiê Eletrônico — Desenvolve TO",
        "",
        "Layout por fase do processo de crédito, no padrão de organização",
        "do checklist do agente financeiro (dossiê eletrônico).",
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
        "## Estrutura",
        "",
        "| Pasta | Conteúdo |",
        "|---|---|",
        "| `00_REVISAO_BANCARIA/` | Parecer pré-protocolo simulado (revisão bancária) |",
        "| `01_CADASTRO/` | Documentos cadastrais do proponente — ver `_PENDENTES.txt` |",
        "| `02_PROJETO/` | Artefatos gerados: Projeto Definitivo, Carta Consulta (PDF/HTML), planilha bancária XLSX, deck executivo, payload e-FNO e radar de oportunidades |",
        "| `03_GARANTIA/` | Documentos de garantia — ver `_PENDENTES.txt` |",
        "| `04_LICENCIAMENTO/` | Licenças e registros — ver `_PENDENTES.txt` |",
        "| `05_CONTRATACAO/` | Minutas, CCB e averbações — ver `_PENDENTES.txt` |",
        "",
        "## Pendências",
        "",
        "Cada pasta de fase (01–05) contém `_PENDENTES.txt` com os documentos exigidos pela",
        "linha de crédito que ainda precisam ser anexados — incluindo os que",
        "**bloqueiam o protocolo**. Confirme nomenclatura e cadastro único",
        "com o gestor antes da entrega.",
        f"",
        f"Oportunidades convergentes mapeadas: **{n_opps}**",
    ]
    if falhas:
        manifesto += ["", "## Artefatos não gerados", ""]
        manifesto += [f"- `{nome}`: {erro}" for nome, erro in falhas.items()]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        # O parecer pré-protocolo é o primeiro membro do ZIP — o documento
        # que o gestor lê antes de qualquer anexo.
        parecer = gerados.pop(_PARECER_PATH, None)
        if parecer is not None:
            z.writestr(_san(_PARECER_PATH), parecer)
        for pasta, fase in _FASES_DOSSIE:
            z.writestr(_san(f"{pasta}/_PENDENTES.txt"),
                       _pendentes_txt(fase, pendentes.get(fase, []))
                       .encode("utf-8"))
        for nome, blob in gerados.items():
            z.writestr(_san(nome), blob)
        z.writestr("MANIFESTO.md", "\n".join(manifesto).encode("utf-8"))
    return buf.getvalue()
