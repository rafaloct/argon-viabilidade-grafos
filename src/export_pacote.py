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
Desde o M93 a pasta ``04_LICENCIAMENTO/`` abre com
``Pre_Check_Socioambiental.md`` — o pré-checklist BASA Ambiental (CMN
4.327/2014) que orienta o que anexar, antes do ``_PENDENTES.txt`` da fase.

Usado pelo endpoint ``GET /projects/{id}/export/pacote`` e enriquece o
ZIP de despacho dos processos de atendimento (pipeline projeto → vault).
"""

from __future__ import annotations

import dataclasses
import io
import json
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from src import (
    checklist_documental,
    credit_review,
    despacho_agencia,
    documents,
    efno_campos,
    export_xlsx,
    opportunities,
    presentations,
    socioambiental,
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
_PRECHECK_PASTA = "04_LICENCIAMENTO"
_PRECHECK_PATH = "04_LICENCIAMENTO/Pre_Check_Socioambiental.md"

# Texto honesto gravado no lugar do pré-check quando o builder falha — o
# membro continua existindo e o ZIP nunca quebra por este artefato.
_PRECHECK_INDISPONIVEL = (
    "# PRÉ-CHECK SOCIOAMBIENTAL — BASA Ambiental\n\n"
    "**Pré-check indisponível** — não foi possível gerar a avaliação "
    "socioambiental no momento da emissão deste dossiê.\n\n"
    "Os critérios do BASA Ambiental (Resolução CMN nº 4.327/2014) continuam "
    "valendo: verifique embargos e autos de infração (IBAMA), a 'Lista Suja' "
    "do trabalho escravo (MTE), o CAR (SICAR) e o enquadramento de "
    "licenciamento (Naturatins). O `_PENDENTES.txt` desta pasta lista os "
    "documentos de licenciamento exigidos pelas linhas de crédito elegíveis.\n"
)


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
            chave = str(d.get("doc") or "").strip()
            norm_chave = socioambiental._norm_doc_key(chave)
            if not norm_chave or norm_chave in por_fase[fase]:
                continue
            por_fase[fase][norm_chave] = {
                "doc": chave,
                "linha": bloco.get("nome"),
                "obrigatorio": bool(d.get("obrigatorio")),
                "bloqueia_protocolo": bool(d.get("bloqueia_protocolo")),
                "orgao_emissor": d.get("orgao_emissor") or "",
                "base_legal": d.get("base_legal") or "",
            }
    return {fase: list(docs.values()) for fase, docs in por_fase.items()}


def _payload_socioambiental(inp: Any) -> Dict[str, Any]:
    """Monta o payload do pré-check a partir dos mvps_inputs do projeto.

    ``inp`` é normalmente o dataclass validado — ``dataclasses.asdict``
    devolve os campos do projeto (município, CNAE, produto, setor) que
    alimentam a derivação de licenciamento. O bloco opcional
    ``socioambiental`` de autodeclaração é passthrough (não entra no
    dataclass): quando o chamador o reanexa — atributo no objeto ou chave
    num dict cru de mvps_inputs — ele viaja junto. Sem ele, o pré-check
    degrada honestamente para pendente/não verificado, nunca ``ok``.
    """
    if dataclasses.is_dataclass(inp) and not isinstance(inp, type):
        payload: Dict[str, Any] = dataclasses.asdict(inp)
    elif isinstance(inp, dict):
        payload = dict(inp)
    else:
        payload = {}
    bloco = getattr(inp, "socioambiental", None)
    if not isinstance(bloco, dict) or not bloco:
        bloco = payload.get("socioambiental")
    if isinstance(bloco, dict) and bloco:
        payload["socioambiental"] = bloco
    else:
        payload.pop("socioambiental", None)
    return payload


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


def validar_pdfs_pacote_basa_ambiental(gerados: Dict[str, bytes]) -> Dict[str, Any]:
    """Valida se os PDFs gerados no pacote respeitam o teto de 3 MB do BASA Ambiental."""
    anexos = [
        {"nome": nome, "tamanho_bytes": len(blob), "mime_type": "application/pdf"}
        for nome, blob in sorted(gerados.items())
        if nome.lower().endswith(".pdf") and isinstance(blob, (bytes, bytearray))
    ]
    return socioambiental.validar_anexos_basa_ambiental(anexos)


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
    n_opps = 0

    def _build_parecer() -> bytes:
        return credit_review.render_parecer_markdown(
            credit_review.build_credit_review(kpis, inp), inp
        ).encode("utf-8")

    def _build_despacho() -> bytes:
        return despacho_agencia.build_agency_dispatch_package(
            kpis, inp, project_id=meta.get("project_id")
        )["minuta_despacho_agencia_md"].encode("utf-8")

    def _build_xlsx() -> bytes:
        return export_xlsx.generate_viability_xlsx(kpis, inp).getvalue()

    def _build_pptx() -> bytes:
        return presentations.generate_presentation_pptx(kpis, inp)

    def _build_definitivo_pdf() -> bytes:
        return documents.render_pdf(kpis, inp, definitivo=True)

    def _build_carta_pdf() -> bytes:
        return documents.render_pdf(kpis, inp, definitivo=False)

    def _build_carta_html() -> bytes:
        return documents.render_carta_consulta(kpis, inp).encode("utf-8")

    # Payload e-FNO montado uma única vez (gate cadastral UXF-9 relaxado:
    # pendência embute o payload marcado, nunca perde o artefato) e
    # compartilhado entre o JSON do pacote e o checklist de protocolo
    # campo-a-campo (FILA-EFNO-01).
    efno_payload: Optional[Dict[str, Any]] = None
    try:
        efno_payload = documents.generate_efno_payload(
            kpis, inp, confirmar_pendencia_cnpj=True)
    except Exception:  # noqa: BLE001 — artefato independente, falha vai ao manifesto
        efno_payload = None

    def _build_efno() -> bytes:
        if efno_payload is None:
            raise RuntimeError("payload e-FNO indisponível na geração do pacote")
        return json.dumps(efno_payload, ensure_ascii=False, indent=2).encode("utf-8")

    def _build_checklist_efno() -> bytes:
        if efno_payload is None:
            raise RuntimeError("checklist e-FNO indisponível (payload não gerado)")
        checklist = efno_campos.build_checklist_efno(efno_payload)
        return efno_campos.render_checklist_efno_md(
            checklist, efno_payload).encode("utf-8")

    tasks: List[Tuple[str, str, Callable[[], bytes]]] = [
        (_PARECER_PATH, "Parecer_Pre_Protocolo.md", _build_parecer),
        ("00_REVISAO_BANCARIA/Despacho_Preparado_Agencia_Competente.md", "Despacho_Preparado_Agencia_Competente.md", _build_despacho),
        (f"{_PASTA_PROJETO}/Planilha_Viabilidade.xlsx", "Planilha_Viabilidade.xlsx", _build_xlsx),
        (f"{_PASTA_PROJETO}/Deck_Executivo.pptx", "Deck_Executivo.pptx", _build_pptx),
        (f"{_PASTA_PROJETO}/Projeto_Definitivo.pdf", "Projeto_Definitivo.pdf", _build_definitivo_pdf),
        (f"{_PASTA_PROJETO}/Carta_Consulta.pdf", "Carta_Consulta.pdf", _build_carta_pdf),
        (f"{_PASTA_PROJETO}/Carta_Consulta.html", "Carta_Consulta.html", _build_carta_html),
        (f"{_PASTA_PROJETO}/Payload_eFNO.json", "Payload_eFNO.json", _build_efno),
        (f"{_PASTA_PROJETO}/Checklist_Protocolo_eFNO.md", "Checklist_Protocolo_eFNO.md", _build_checklist_efno),
    ]

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [(zip_path, label, pool.submit(fn)) for zip_path, label, fn in tasks]
        fut_opps = pool.submit(_oportunidades_txt, inp)
        for zip_path, label, fut in futs:
            try:
                gerados[zip_path] = fut.result()
            except Exception as exc:  # noqa: BLE001 — artefato independente
                falhas[label] = str(exc)
        try:
            opps_txt, n_opps = fut_opps.result()
            gerados[f"{_PASTA_PROJETO}/Oportunidades_Convergentes.txt"] = (
                opps_txt.encode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            n_opps = 0
            falhas["Oportunidades_Convergentes.txt"] = str(exc)

    # Pré-check socioambiental (M93 + GAP-07 — BASA Ambiental 2026, CMN 4.327/2014):
    # orienta o que anexar na fase de licenciamento, por isso é escrito
    # ANTES do _PENDENTES.txt da pasta. Falha do builder → texto honesto
    # de indisponibilidade; este artefato nunca derruba o ZIP.
    socio_packet: Optional[Dict[str, Any]] = None
    try:
        socio_packet = socioambiental.build_pre_check_socioambiental(
            _payload_socioambiental(inp))
        gerados[_PRECHECK_PATH] = socioambiental.render_socioambiental_md(
            socio_packet
        ).encode("utf-8")
    except Exception:  # noqa: BLE001 — nunca quebra o pacote
        gerados[_PRECHECK_PATH] = _PRECHECK_INDISPONIVEL.encode("utf-8")

    pdfs_basa_check = validar_pdfs_pacote_basa_ambiental(gerados)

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
        "| `02_PROJETO/` | Artefatos gerados: Projeto Definitivo, Carta Consulta (PDF/HTML), planilha bancária XLSX, deck executivo, payload e-FNO, checklist de protocolo e-FNO e radar de oportunidades |",
        "| `03_GARANTIA/` | Documentos de garantia — ver `_PENDENTES.txt` |",
        "| `04_LICENCIAMENTO/` | Pré-check socioambiental (BASA Ambiental) + licenças e registros — ver `_PENDENTES.txt` |",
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
        "",
        "## Conformidade BASA Ambiental (PDF <= 3 MB e Pré-Check)",
        "",
        f"- Portal oficial: `{socioambiental.PORTAL_BASA_AMBIENTAL_URL}` (validade 90 dias · vegetação densa <= 0,5 ha · PDF <= 3 MB)",
    ]
    for pdf_item in pdfs_basa_check.get("itens") or []:
        tam_mb = pdf_item.get("tamanho_mb")
        tam_txt = f"{tam_mb:.3f} MB ({pdf_item.get('tamanho_bytes', 0)} bytes)" if tam_mb is not None else "—"
        st_pdf = "CONFORME (<= 3 MB)" if pdf_item.get("conforme") else "EXCEDE 3 MB — comprimir antes do upload"
        manifesto.append(f"- `{pdf_item.get('nome')}`: {tam_txt} — **{st_pdf}**")
    if socio_packet is not None:
        conf_basa = socio_packet.get("conformidade_basa_2026") or {}
        geo_basa = conf_basa.get("geodesia_sirgas2000") or {}
        asg_basa = conf_basa.get("formulario_asg") or {}
        if geo_basa.get("informado"):
            manifesto.append(
                f"- Geodésia SIRGAS2000 (NP 440): `{'CONFORME' if geo_basa.get('valido') else 'INVÁLIDO'}` "
                f"({geo_basa.get('total_glebas', 0)} gleba(s))"
            )
        if asg_basa.get("ativo"):
            manifesto.append(
                f"- Formulário ASG (NP 415 — 7 pilares): aderência **{asg_basa.get('score_aderencia_pct', 0.0):.1f}%**"
            )
        for bl in (conf_basa.get("bloqueios") or []):
            manifesto.append(f"- **[BLOQUEIO BASA AMBIENTAL]** {bl}")
    if falhas:
        manifesto += ["", "## Artefatos não gerados", ""]
        manifesto += [f"- `{nome}`: {erro}" for nome, erro in falhas.items()]

    manifesto += [
        "",
        "---",
        "",
        "> Dossiê gerado eletronicamente pela Plataforma Desenvolve TO (Tocantins 2045).",
        "> Instrumento de análise preliminar — **não constitui aprovação de crédito",
        "> nem garantia de contratação**. A decisão final é do agente financeiro.",
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        # O parecer pré-protocolo é o primeiro membro do ZIP — o documento
        # que o gestor lê antes de qualquer anexo.
        parecer = gerados.pop(_PARECER_PATH, None)
        if parecer is not None:
            z.writestr(_san(_PARECER_PATH), parecer)
        # O pré-check socioambiental abre a pasta de licenciamento — antes
        # do _PENDENTES.txt da fase, para orientar o que anexar.
        precheck = gerados.pop(_PRECHECK_PATH, None)
        for pasta, fase in _FASES_DOSSIE:
            if pasta == _PRECHECK_PASTA and precheck is not None:
                z.writestr(_san(_PRECHECK_PATH), precheck)
            z.writestr(_san(f"{pasta}/_PENDENTES.txt"),
                       _pendentes_txt(fase, pendentes.get(fase, []))
                       .encode("utf-8"))
        for nome, blob in gerados.items():
            z.writestr(_san(nome), blob)
        z.writestr("MANIFESTO.md", "\n".join(manifesto).encode("utf-8"))
    return buf.getvalue()
