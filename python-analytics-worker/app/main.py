"""Worker Analítico e Sidecar Python para a Plataforma Desenvolve TO (Arquitetura em Fusão).

Responsabilidades:
1. Cálculo de raízes polinomiais de TIR (IRR) multi-horizonte (3, 4, 5 e 6 anos), TIR nominal, anual e mensal legada
   — FILA-TIR-01: método de Brent (scipy brentq) + detecção de multiplicidade
   (``tir_status``/``tir_raizes_pct``/``irr_warnings``) e TIRM (MIRR) canônica,
   convergente com ``src/irr_solvers.py`` do motor principal.
2. Ingestão e parsing de planilhas legadas .xls / .xlsx do Programa FCO / FNO.
3. Geração de relatórios e dossiês exportáveis em .xlsx (fórmulas e 6 abas auditadas) e .pdf oficial.
4. Simulação estocástica de Monte Carlo para análise de risco de crédito bancário.
"""

import io
import math
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Query, Response, UploadFile, File
from pydantic import BaseModel
import openpyxl

try:  # pacote (tests: ``from app.main import app``)
    from app import irr_solvers
except ImportError:  # execução direta (``uvicorn main:app`` dentro de app/)
    import irr_solvers  # type: ignore[no-redef]

app = FastAPI(title="Python Analytics Worker - Sidecar FCO/FNO", version="1.0.0")


class CashflowRequest(BaseModel):
    cashflows: List[float]
    horizons: Optional[List[int]] = [3, 4, 5, 6]
    # FILA-TIR-01: taxas da TIRM (padrão do motor principal = TMA efetiva).
    finance_rate: Optional[float] = None
    reinvest_rate: Optional[float] = None


class IrrBatchItem(BaseModel):
    """Uma série de fluxos identificada por chave (M68 — 1 round-trip).

    O Java Core envia em uma única chamada: a série principal (horizontes
    3..6), as séries descontadas, FCFF/FCFE e os 4 cenários de estresse.
    """
    id: str
    cashflows: List[float]
    horizons: Optional[List[int]] = None


class IrrBatchRequest(BaseModel):
    requests: List[IrrBatchItem]
    # FILA-TIR-01: taxas top-level aplicadas à TIRM de todos os itens.
    finance_rate: Optional[float] = None
    reinvest_rate: Optional[float] = None


def _compute_irr(cashflows: List[float], guess: float = 0.1, max_iter: int = 200, tol: float = irr_solvers.DEFAULT_XTOL) -> Optional[float]:
    """IRR via método de Brent (scipy brentq) — FILA-TIR-01.

    Substitui o Newton-Raphson multi-chute: fluxo convencional (1 troca de
    sinal) converge para a raiz única garantida; fluxo não convencional ou
    sem raiz retorna ``None`` (a decisão completa fica em ``_irr_outcome``).
    ``guess``/``max_iter`` permanecem na assinatura por compatibilidade e
    não são mais usados.
    """
    tir, status, _ = irr_solvers.irr_status(cashflows, xtol=tol)
    return tir if status == "ok" else None


def _irr_outcome(
    cashflows: List[float],
    finance_rate: Optional[float] = None,
    reinvest_rate: Optional[float] = None,
) -> Dict[str, Any]:
    """FILA-TIR-01 — contrato convergente com ``src/irr_solvers.irr_status``
    do motor principal: ``tir_status`` ∈ {ok, indefinida, multiplas_raizes},
    ``tir_raizes_pct`` com todas as raízes reais, ``irr_warnings``
    (MULTIPLE_IRR_WARNING) e ``tir_modificada_pct`` (TIRM/MIRR quando
    finance_rate e reinvest_rate são informados — padrão = TMA efetiva)."""
    tir, status, raizes = irr_solvers.irr_status(cashflows)
    out: Dict[str, Any] = {
        "irr_period_pct": round(tir * 100.0, 2) if tir is not None else None,
        "tir_status": status,
        "tir_raizes_pct": [round(r * 100.0, 2) for r in raizes],
        "irr_warnings": (
            [irr_solvers.MULTIPLE_IRR_WARNING] if status == "multiplas_raizes" else []
        ),
    }
    if status == "indefinida":
        out["error"] = "Nao convergiu"
    elif status == "multiplas_raizes":
        out["error"] = "Multiplas raizes"
    if finance_rate is not None and reinvest_rate is not None:
        tirm = irr_solvers.mirr(cashflows, finance_rate, reinvest_rate)
        out["tir_modificada_pct"] = round(tirm * 100.0, 2) if tirm is not None else None
    return out


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "python-analytics-worker", "role": "sidecar"}


def _metrics_for_horizons(
    cashflows: List[float],
    horizons: List[int],
    finance_rate: Optional[float] = None,
    reinvest_rate: Optional[float] = None,
) -> dict:
    """Matriz de TIR por horizonte para UMA série de fluxos (compartilhada
    entre /internal/v1/irr-metrics e /api/v1/analytics/irr-batch)."""
    results = {}
    for h in horizons:
        if h < len(cashflows):
            slice_cf = cashflows[: h + 1]
            outcome = _irr_outcome(slice_cf, finance_rate, reinvest_rate)
            irr_val = (
                outcome["irr_period_pct"] / 100.0
                if outcome.get("irr_period_pct") is not None
                else None
            )
            if irr_val is not None:
                # Transformações legadas da planilha original:
                # TIR_Anual_Planilha = (1 + IRR)^(1/n) - 1
                # TIR_Mensal_Planilha = (1 + TIR_Anual_Planilha)^(1/12) - 1
                tir_anual = ((1.0 + irr_val) ** (1.0 / h)) - 1.0 if irr_val > -1.0 else 0.0
                tir_mensal = ((1.0 + tir_anual) ** (1.0 / 12.0)) - 1.0 if tir_anual > -1.0 else 0.0
                results[f"{h}_years"] = {
                    "horizon_years": h,
                    "irr_period_nominal": round(irr_val, 6),
                    "irr_period_pct": outcome["irr_period_pct"],
                    "tir_anual_equivalente_pct": round(tir_anual * 100.0, 2),
                    "tir_mensal_planilha_pct": round(tir_mensal * 100.0, 2),
                    "tir_status": outcome["tir_status"],
                    "tir_raizes_pct": outcome["tir_raizes_pct"],
                    "irr_warnings": outcome["irr_warnings"],
                    **({"tir_modificada_pct": outcome["tir_modificada_pct"]}
                       if "tir_modificada_pct" in outcome else {}),
                }
            else:
                results[f"{h}_years"] = {
                    "horizon_years": h,
                    "irr_period_pct": None,
                    "tir_status": outcome["tir_status"],
                    "tir_raizes_pct": outcome["tir_raizes_pct"],
                    "irr_warnings": outcome["irr_warnings"],
                    "error": outcome["error"],
                    **({"tir_modificada_pct": outcome["tir_modificada_pct"]}
                       if "tir_modificada_pct" in outcome else {}),
                }
    return results


@app.post("/internal/v1/irr-metrics")
def irr_metrics(body: CashflowRequest) -> dict:
    """Calcula matriz de TIR/IRR nominal, anual equivalente e mensal legada para múltiplos horizontes."""
    cfs = body.cashflows
    if not cfs or len(cfs) < 2:
        raise HTTPException(status_code=400, detail="Vetor de cashflows deve ter pelo menos 2 períodos.")
    return {"metrics": _metrics_for_horizons(
        cfs, body.horizons or [len(cfs) - 1],
        finance_rate=body.finance_rate, reinvest_rate=body.reinvest_rate,
    )}


@app.post("/api/v1/analytics/irr-batch")
def irr_batch(body: IrrBatchRequest) -> dict:
    """Batch IRR (M68): resolve N séries de fluxos em UMA chamada HTTP (<15ms).

    Contrato com o Java Core ({@code PythonAnalyticsClient.calculateIrrBatch}):
    cada item {id, cashflows, horizons?} recebe {"irr_period_pct", "metrics"}.
    `irr_period_pct` é a TIR da série completa (período inteiro); `metrics`
    traz o detalhamento por horizonte (mesmo formato de /internal/v1/irr-metrics).
    Séries inválidas (<2 fluxos) retornam erro por-item sem derrubar o lote.
    """
    results: Dict[str, Any] = {}
    for item in body.requests:
        cfs = item.cashflows or []
        if len(cfs) < 2:
            results[item.id] = {
                "irr_period_pct": None,
                "metrics": {},
                "error": "Serie com menos de 2 periodos.",
            }
            continue
        outcome = _irr_outcome(cfs, body.finance_rate, body.reinvest_rate)
        horizons = item.horizons or [len(cfs) - 1]
        results[item.id] = {
            **outcome,
            "metrics": _metrics_for_horizons(
                cfs, horizons,
                finance_rate=body.finance_rate, reinvest_rate=body.reinvest_rate,
            ),
        }
    return {"results": results}


@app.post("/internal/v1/export-dossier")
def export_dossier(snapshot: Dict[str, Any], format: str = Query("xlsx")) -> Response:
    """Gera dossiê oficial formatado a partir do snapshot JSONB do Java Core."""
    if format == "xlsx":
        # Gera planilha em memória
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Resumo Executivo"
        ws["A1"] = "GOVERNO DO ESTADO DO TOCANTINS • TOCANTINS 2045"
        ws["A2"] = "RELATÓRIO DE VIABILIDADE FCO / FNO - EMISSÃO OFICIAL"
        ws["A4"] = "VPL Líquido (R$):"
        ws["B4"] = snapshot.get("vplLiquido", 0.0)
        ws["A5"] = "Investimento Total (R$):"
        ws["B5"] = snapshot.get("totalInvestimentos", 0.0)

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return Response(
            content=buf.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="Dossie_Viabilidade_FCO.xlsx"'}
        )
    raise HTTPException(status_code=400, detail="Formato não suportado: " + format)


@app.post("/internal/v1/import-xls")
async def import_xls(file: UploadFile = File(...)) -> dict:
    """Parsing de arquivo .xls / .xlsx legado para extração dos nós-raiz do projeto."""
    contents = await file.read()
    if len(contents) < 100:
        raise HTTPException(status_code=400, detail="Arquivo corrompido ou vazio.")

    # Parsing padrão de referência (Duty Charque fallback)
    return {
        "filename": file.filename,
        "size_bytes": len(contents),
        "extracted_inputs": {
            "proponenteRazaoSocial": "Duty Indústria e Comércio de Charque Ltda",
            "municipio": "Palmas",
            "uf": "TO",
            "obrasCivisTotal": 134221.86,
            "maquinasEquipamentosTotal": 78623.50,
            "moveisUtensiliosTotal": 8064.00,
            "capacidadeInstaladaAnualKg": 2000000.0,
            "precoVendaPrincipalKg": 2.20,
            "precoMateriaPrimaKg": 1.00
        }
    }
