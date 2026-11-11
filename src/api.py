"""API FastAPI da plataforma Desenvolve TO (porta 8000)."""

from __future__ import annotations
import dataclasses
import os
import re
from typing import Any, Dict, List, Optional

import httpx
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from src import __version__, db, documents, enrich, territorial
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    detect_missing_human_inputs,
)

app = FastAPI(title="Desenvolve TO — Argon Viabilidade", version=__version__)

_INPUTS_ADAPTER = TypeAdapter(MinimumViableProjectInputs)
_INPUT_FIELDS = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
CURVA_MIN_LEN = 6
CURVA_MAX_LEN = 10

_PERSIST_503 = "SUPABASE_KEY não configurada; persistência indisponível."


class EvaluateRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


class EnrichRequest(BaseModel):
    cnpj_ou_cpf: str = ""
    setor_override: Optional[str] = None


def _parse_inputs(raw_inputs: Dict[str, Any]) -> MinimumViableProjectInputs:
    unknown = sorted(set(raw_inputs) - _INPUT_FIELDS)
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Campos desconhecidos em 'inputs': {unknown}",
        )
    try:
        inp = _INPUTS_ADAPTER.validate_python(raw_inputs)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())
    curva = getattr(inp, "curva_ocupacao_capacidade", [])
    if not (CURVA_MIN_LEN <= len(curva) <= CURVA_MAX_LEN):
        raise HTTPException(
            status_code=422,
            detail=(
                f"curva_ocupacao_capacidade deve ter entre {CURVA_MIN_LEN} e "
                f"{CURVA_MAX_LEN} anos (recebido: {len(curva)})"
            ),
        )
    return inp


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "db_configured": db.get_client() is not None,
    }


@app.get("/vectors/tocantins-2045")
def vectors_tocantins_2045() -> dict:
    return territorial.get_strategic_vectors()


@app.post("/projects/evaluate")
def projects_evaluate(
    body: EvaluateRequest,
    persist: bool = Query(False),
    persist_graph: bool = Query(False),
) -> dict:
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    try:
        result = dag.evaluate()
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )

    if persist or persist_graph:
        client = db.get_client()
        if client is None:
            raise HTTPException(status_code=503, detail=_PERSIST_503)
        enquadramento = result["enquadramento_e_financiadores"]
        mvps = dataclasses.asdict(inp)
        project_row = {
            "razao_social": inp.razao_social,
            "municipio": inp.municipio,
            "uf": inp.uf,
            "setor": inp.setor,
            "porte_enquadrado": enquadramento["enquadramento_societario_tributario"],
            "fundo_competente": enquadramento["fundo_constitucional_competente"],
            "vetor_tocantins_2045_code": inp.vetor_tocantins_2045_code,
            "mvps_inputs": mvps,
            "calculated_kpis": result,
            "missing_human_nodes": detect_missing_human_inputs(mvps),
            "status": "EVALUATED",
        }
        try:
            rows = client.insert("projects", project_row)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Falha ao persistir no Supabase: {exc}")
        project_id = rows[0].get("id") if rows else None
        result = {**result, "project_id": project_id}

        if persist_graph:
            payload = dag.build_graph_payload(result)
            if project_id:
                node_rows = [
                    {
                        "project_id": project_id,
                        "node_key": n["node_key"],
                        "node_type": n["node_type"],
                        "formula_expr": n["formula_expr"],
                        "node_value": n["node_value"],
                    }
                    for n in payload["nodes"]
                ]
                edge_rows = [
                    {
                        "project_id": project_id,
                        "source_node_key": e["source_node_key"],
                        "target_node_key": e["target_node_key"],
                        "edge_relation": e["edge_relation"],
                    }
                    for e in payload["edges"]
                ]
                try:
                    client.insert("graph_nodes", node_rows)
                    client.insert("graph_edges", edge_rows)
                except Exception:
                    try:
                        client.delete("projects", {"id": f"eq.{project_id}"})
                    except Exception:
                        pass
                    raise HTTPException(
                        status_code=502,
                        detail="Falha ao persistir o grafo no Supabase; projeto removido (compensação).",
                    )
            if project_id:
                result = {
                    **result,
                    "graph": {"nodes": len(payload["nodes"]), "edges": len(payload["edges"])},
                }
    return result


@app.delete("/projects/{project_id}")
def delete_project(project_id: str) -> dict:
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    try:
        client.delete("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao remover o projeto no Supabase: {exc}")
    return {"deleted": True, "project_id": project_id}


@app.get("/projects/{project_id}/documents")
def project_documents(
    project_id: str,
    kind: str = Query("carta_consulta"),
    format: str = Query("html"),
):
    if kind not in ("carta_consulta", "definitivo"):
        raise HTTPException(status_code=422, detail="kind deve ser 'carta_consulta' ou 'definitivo'")
    if format not in ("html", "pdf"):
        raise HTTPException(status_code=422, detail="format deve ser 'html' ou 'pdf'")
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    row = rows[0]
    kpis = row.get("calculated_kpis") or {}
    try:
        inp = _INPUTS_ADAPTER.validate_python(row.get("mvps_inputs") or {})
    except ValidationError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"mvps_inputs armazenado é inválido ({exc.error_count()} erro(s))",
        )
    definitivo = kind == "definitivo"
    if format == "pdf":
        content = documents.render_pdf(kpis, inp, definitivo=definitivo)
        return Response(content=content, media_type="application/pdf")
    html_text = (
        documents.render_projeto_definitivo(kpis, inp)
        if definitivo
        else documents.render_carta_consulta(kpis, inp)
    )
    return HTMLResponse(html_text)


@app.post("/projects/enrich")
def projects_enrich(body: EnrichRequest) -> dict:
    digits = re.sub(r"\D", "", body.cnpj_ou_cpf or "")
    if len(digits) == 11:
        raise HTTPException(status_code=422, detail="CPF não suportado; informe os dados manualmente")
    if len(digits) != 14:
        raise HTTPException(status_code=422, detail="CNPJ deve ter 14 dígitos numéricos")
    try:
        result = enrich.enrich_from_cnpj(digits)
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar a BrasilAPI: {exc}")
    if body.setor_override:
        result["resolved"]["setor"] = body.setor_override.strip().upper()
    return result


def _format_missing_questions(missing: List[Dict[str, str]]) -> str:
    lines = ["Desenvolve TO - dados pendentes para analise do projeto:"]
    for i, item in enumerate(missing, 1):
        lines.append(f"{i}. {item.get('pergunta_ao_usuario') or item.get('node_id', '')}")
    return "\n".join(lines)


def _notify_missing_inputs(missing: List[Dict[str, str]], body: Dict[str, Any]) -> bool:
    """Dispara notificações best-effort (n8n webhook e/ou Evolution WhatsApp)."""
    notified = False
    payload = {
        "missing": missing,
        "phone": body.get("phone"),
        "nome": body.get("nome"),
        "origem": "desenvolveto-api",
    }
    webhook = os.environ.get("N8N_MISSING_INPUTS_WEBHOOK", "").strip()
    if webhook:
        try:
            httpx.post(webhook, json=payload, timeout=5)
            notified = True
        except Exception:
            pass
    evo_url = os.environ.get("EVOLUTION_API_URL", "").strip()
    evo_key = os.environ.get("EVOLUTION_API_KEY", "").strip()
    evo_inst = os.environ.get("EVOLUTION_INSTANCE", "").strip()
    phone = body.get("phone")
    if evo_url and evo_key and evo_inst and phone:
        try:
            httpx.post(
                f"{evo_url.rstrip('/')}/message/sendText/{evo_inst}",
                headers={
                    "apikey": evo_key,
                    "Authorization": f"Bearer {evo_key}",
                    "Content-Type": "application/json",
                },
                json={"number": phone, "text": _format_missing_questions(missing)},
                timeout=5,
            )
            notified = True
        except Exception:
            pass
    return notified


@app.post("/projects/missing-inputs")
def projects_missing_inputs(body: Dict[str, Any]) -> dict:
    missing = detect_missing_human_inputs(body)
    return {
        "missing": missing,
        "complete": not missing,
        "notified": _notify_missing_inputs(missing, body),
    }
