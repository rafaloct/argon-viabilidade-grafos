"""API FastAPI da plataforma Desenvolve TO (porta 8000)."""

from __future__ import annotations
import dataclasses
from typing import Any, Dict, List

import httpx
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from src import __version__, db, territorial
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


class EvaluateRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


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
def projects_evaluate(body: EvaluateRequest, persist: bool = Query(False)) -> dict:
    inp = _parse_inputs(body.inputs)
    try:
        result = FinancialViabilityDAG(inp).evaluate()
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )

    if persist:
        client = db.get_client()
        if client is None:
            raise HTTPException(
                status_code=503,
                detail="SUPABASE_KEY não configurada; persistência indisponível.",
            )
        enquadramento = result["enquadramento_e_financiadores"]
        try:
            rows = client.insert("projects", {
                "razao_social": inp.razao_social,
                "municipio": inp.municipio,
                "uf": inp.uf,
                "setor": inp.setor,
                "porte_enquadrado": enquadramento["enquadramento_societario_tributario"],
                "fundo_competente": enquadramento["fundo_constitucional_competente"],
                "mvps_inputs": dataclasses.asdict(inp),
                "calculated_kpis": result,
                "status": "EVALUATED",
            })
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Falha ao persistir no Supabase: {exc}")
        if rows:
            result = {**result, "project_id": rows[0].get("id")}
        else:
            result = {**result, "project_id": None}
    return result


@app.post("/projects/missing-inputs")
def projects_missing_inputs(body: Dict[str, Any]) -> dict:
    missing = detect_missing_human_inputs(body)
    return {"missing": missing, "complete": not missing}
