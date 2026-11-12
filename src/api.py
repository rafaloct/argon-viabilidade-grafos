"""API FastAPI da plataforma Desenvolve TO (porta 8000)."""

from __future__ import annotations
import dataclasses
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from src import (
    __version__,
    api_fco,
    db,
    documents,
    enrich,
    export_xlsx,
    opportunities,
    regional_policies,
    sheet_sections,
    territorial,
)
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    _MVPS_COMPONENTS,
    detect_missing_human_inputs,
)

app = FastAPI(title="Desenvolve TO — Argon Viabilidade", version=__version__)
app.include_router(api_fco.router)

_INPUTS_ADAPTER = TypeAdapter(MinimumViableProjectInputs)
_INPUT_FIELDS = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
CURVA_MIN_LEN = 6
CURVA_MAX_LEN = 10

_PERSIST_503 = "SUPABASE_KEY não configurada; persistência indisponível."


_INDEX_HTML = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Desenvolve TO — Argon Viabilidade</title>
  <style>
    :root {
      --bg: #0f172a;
      --card-bg: #1e293b;
      --card-border: #334155;
      --text: #f8fafc;
      --text-muted: #94a3b8;
      --primary: #38bdf8;
      --primary-hover: #0284c7;
      --accent: #22c55e;
      --accent-muted: rgba(34, 197, 94, 0.15);
      --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background-color: var(--bg);
      color: var(--text);
      font-family: var(--font);
      line-height: 1.6;
      padding: 2rem 1rem;
    }
    .container {
      max-width: 960px;
      margin: 0 auto;
    }
    header {
      margin-bottom: 2.5rem;
      border-bottom: 1px solid var(--card-border);
      padding-bottom: 1.5rem;
    }
    .badge {
      display: inline-block;
      padding: 0.25rem 0.6rem;
      border-radius: 9999px;
      font-size: 0.8rem;
      font-weight: 600;
      margin-right: 0.5rem;
      background: var(--accent-muted);
      color: var(--accent);
      border: 1px solid rgba(34, 197, 94, 0.3);
    }
    .badge-primary {
      background: rgba(56, 189, 248, 0.15);
      color: var(--primary);
      border-color: rgba(56, 189, 248, 0.3);
    }
    h1 {
      font-size: 2.25rem;
      margin-top: 0.75rem;
      margin-bottom: 0.5rem;
      color: #fff;
    }
    p.lead {
      color: var(--text-muted);
      font-size: 1.1rem;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      margin-top: 1.5rem;
    }
    .btn {
      display: inline-block;
      padding: 0.6rem 1.2rem;
      border-radius: 8px;
      font-weight: 600;
      text-decoration: none;
      transition: all 0.15s ease-in-out;
      font-size: 0.95rem;
      cursor: pointer;
    }
    .btn-primary {
      background: var(--primary);
      color: #0f172a;
    }
    .btn-primary:hover {
      background: var(--primary-hover);
      color: #fff;
    }
    .btn-secondary {
      background: var(--card-bg);
      color: var(--text);
      border: 1px solid var(--card-border);
    }
    .btn-secondary:hover {
      border-color: var(--primary);
    }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 1.25rem;
      margin-top: 2rem;
    }
    .card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 1.25rem;
    }
    .card h3 {
      font-size: 1.15rem;
      color: var(--primary);
      margin-bottom: 0.5rem;
    }
    .card p {
      color: var(--text-muted);
      font-size: 0.9rem;
    }
    .card code {
      display: inline-block;
      margin-top: 0.75rem;
      padding: 0.2rem 0.4rem;
      border-radius: 4px;
      background: #0f172a;
      font-family: monospace;
      font-size: 0.85rem;
      color: #e2e8f0;
    }
    .interactive-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 1.5rem;
      margin-top: 2rem;
    }
    .interactive-card h2 {
      font-size: 1.3rem;
      margin-bottom: 0.5rem;
    }
    .form-group {
      display: flex;
      gap: 0.5rem;
      margin-top: 1rem;
      flex-wrap: wrap;
    }
    input[type="text"] {
      flex: 1;
      min-width: 200px;
      padding: 0.6rem 0.8rem;
      border-radius: 8px;
      background: #0f172a;
      border: 1px solid var(--card-border);
      color: #fff;
      font-size: 0.95rem;
    }
    pre {
      margin-top: 1rem;
      padding: 1rem;
      background: #0f172a;
      border-radius: 8px;
      overflow-x: auto;
      font-family: monospace;
      font-size: 0.85rem;
      color: #38bdf8;
      max-height: 250px;
      display: none;
    }
    footer {
      margin-top: 3rem;
      text-align: center;
      color: var(--text-muted);
      font-size: 0.85rem;
      border-top: 1px solid var(--card-border);
      padding-top: 1.5rem;
    }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div>
        <span class="badge">v1.2.0</span>
        <span class="badge badge-primary">FastAPI Engine</span>
        <span class="badge">Grafo DAG &amp; PostgREST</span>
        <span class="badge badge-primary">n8n + Evolution WA</span>
      </div>
      <h1>Desenvolve TO — Argon Viabilidade</h1>
      <p class="lead">Plataforma de Viabilidade Financeira, Governança em Grafos e Enquadramento Legal Estratégico (FCO, FNO, BNDES e Pronampe).</p>
      <div class="actions">
        <a href="/docs" class="btn btn-primary">📖 Swagger UI (/docs)</a>
        <a href="/redoc" class="btn btn-secondary">📑 ReDoc (/redoc)</a>
        <a href="/health" class="btn btn-secondary">💓 Status (/health)</a>
        <a href="/vectors/tocantins-2045" class="btn btn-secondary">🧭 Vetores 2045</a>
      </div>
    </header>

    <div class="interactive-card">
      <h2>Simulador Rápido: Enriquecer CNPJ</h2>
      <p style="color: var(--text-muted); font-size: 0.9rem;">Consulte dados cadastrais e o setor derivado do CNAE fiscal via BrasilAPI:</p>
      <div class="form-group">
        <input type="text" id="cnpjInput" placeholder="Digite o CNPJ (ex: 00000000000191)" value="00000000000191">
        <button class="btn btn-primary" onclick="enrichCNPJ()">Consultar</button>
      </div>
      <pre id="resultOutput"></pre>
    </div>

    <div class="grid">
      <div class="card">
        <h3>Grafo e Persistência</h3>
        <p>Gera o Grafo Direcionado Acíclico (DAG) completo com 152 nós e 235 arestas, DRE projetada e linkage aos vetores estratégicos.</p>
        <code>POST /projects/evaluate?persist_graph=true</code>
      </div>
      <div class="card">
        <h3>Enriquecimento de Dados</h3>
        <p>Resolve dados cadastrais, município, UF e infere o setor econômico a partir dos primeiros dígitos do CNAE fiscal.</p>
        <code>POST /projects/enrich</code>
      </div>
      <div class="card">
        <h3>Human-in-the-Loop</h3>
        <p>Detecta nós-raiz pendentes e aciona automaticamente o webhook do n8n para envio das perguntas via WhatsApp (Evolution API).</p>
        <code>POST /projects/missing-inputs</code>
      </div>
      <div class="card">
        <h3>Emissão de Documentos</h3>
        <p>Gera a Carta Consulta executiva em HTML e o Projeto Definitivo de Viabilidade formatado para protocolo bancário.</p>
        <code>GET /projects/{id}/documents</code>
      </div>
    </div>

    <footer>
      <p>Desenvolve TO &bull; Governo do Estado do Tocantins &bull; Unitins &bull; UFT &bull; FAPTO</p>
    </footer>
  </div>

  <script>
    async function enrichCNPJ() {
      const cnpj = document.getElementById('cnpjInput').value.replace(/\\D/g, '');
      const out = document.getElementById('resultOutput');
      out.style.display = 'block';
      out.innerText = 'Consultando...';
      try {
        const resp = await fetch('/projects/enrich', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ cnpj_ou_cpf: cnpj })
        });
        const data = await resp.json();
        out.innerText = JSON.stringify(data, null, 2);
      } catch (e) {
        out.innerText = 'Erro: ' + e.message;
      }
    }
  </script>
</body>
</html>
"""


_STATIC_INDEX_FILE = os.path.join(os.path.dirname(__file__), "static_index.html")


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    if os.path.isfile(_STATIC_INDEX_FILE):
        try:
            with open(_STATIC_INDEX_FILE, "r", encoding="utf-8") as f:
                return HTMLResponse(content=f.read())
        except Exception:
            pass
    return HTMLResponse(content=_INDEX_HTML)


class EvaluateRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


class SensitivityRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    variations: Optional[List[float]] = None
    parameters: Optional[List[str]] = None


class MonteCarloRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    iterations: int = Field(default=300, ge=10, le=2000)
    seed: Optional[int] = 42


class GraphRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)



class EnrichRequest(BaseModel):
    cnpj_ou_cpf: str = ""
    setor_override: Optional[str] = None


class CollectResponseRequest(BaseModel):
    """Payload inbound do n8n com as respostas do produtor via WhatsApp."""
    project_id: str
    respostas: Dict[str, Any] = Field(default_factory=dict)
    phone: Optional[str] = None
    origem: Optional[str] = None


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


# ---------------------------------------------------------------------------
# INBOUND: respostas do produtor via WhatsApp → n8n → /projects/collect-response
# ---------------------------------------------------------------------------

_COLETA_RAW_KEY = "_respostas_coletadas"

# Rótulos curtos para a mensagem de confirmação no WhatsApp.
_NODE_SHORT_LABELS = {
    "cnpj_ou_cpf": "CNPJ",
    "produto_principal": "produto",
    "capacidade_instalada_anual_kg": "capacidade",
    "preco_venda_principal_kg": "preço de venda",
    "coeficientes_insumos": "ficha técnica de insumos",
    "orcamento_capex": "orçamento de investimentos",
    "quadro_pessoal": "quadro de pessoal",
}


def _short_label(node_id: str) -> str:
    return _NODE_SHORT_LABELS.get(node_id, node_id.replace("_", " "))


def _fmt_valor_whatsapp(value: Any) -> str:
    if isinstance(value, bool):
        return "sim" if value else "não"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _validate_input_field(name: str, value: Any) -> Tuple[bool, Any]:
    """Valida/coage um valor isolado contra o campo da dataclass MVPS."""
    try:
        validated = _INPUTS_ADAPTER.validate_python({name: value})
    except ValidationError:
        return False, None
    return True, getattr(validated, name)


def _merge_respostas(
    inputs: Dict[str, Any], respostas: Dict[str, Any]
) -> Tuple[List[Tuple[str, str]], List[str], Dict[str, Any]]:
    """
    Mescla as respostas coletadas no dicionário de inputs do projeto.

    Regras:
    - Nó lógico (``_MVPS_COMPONENTS``) respondido como dict de componentes →
      mescla nos campos físicos MVPS; chaves residuais/inválidas do dict vão
      para ``_respostas_coletadas``.
    - ``orcamento_capex`` respondido como lista → ``itens_investimento``.
    - Campo MVPS direto → atribuído após validação/coerção pydantic; se o tipo
      não validar, vai bruto para ``_respostas_coletadas``.
    - node_id desconhecido → armazenado bruto em ``_respostas_coletadas``
      para processamento humano.

    Retorna (recebidos[(node_id, display)], revisao[node_id], coletadas).
    """
    coletadas = dict(inputs.get(_COLETA_RAW_KEY) or {})
    recebidos: List[Tuple[str, str]] = []
    revisao: List[str] = []
    for node_id, valor in respostas.items():
        label = _short_label(node_id)
        if node_id in _MVPS_COMPONENTS and isinstance(valor, dict):
            aplicou = False
            sobras: Dict[str, Any] = {}
            for comp_key, comp_valor in valor.items():
                ok, norm = _validate_input_field(comp_key, comp_valor)
                if ok:
                    inputs[comp_key] = norm
                    aplicou = True
                else:
                    sobras[comp_key] = comp_valor
            if sobras:
                prev = coletadas.get(node_id)
                merged = dict(prev) if isinstance(prev, dict) else {}
                merged.update(sobras)
                coletadas[node_id] = merged
                revisao.append(node_id)
            if aplicou:
                recebidos.append((node_id, label))
            continue
        if node_id == "orcamento_capex" and isinstance(valor, list):
            inputs["itens_investimento"] = valor
            recebidos.append((node_id, label))
            continue
        if node_id in _INPUT_FIELDS:
            ok, norm = _validate_input_field(node_id, valor)
            if ok:
                inputs[node_id] = norm
                if isinstance(norm, (str, int, float, bool)):
                    recebidos.append((node_id, f"{label}={_fmt_valor_whatsapp(norm)}"))
                else:
                    recebidos.append((node_id, label))
            else:
                coletadas[node_id] = valor
                revisao.append(node_id)
            continue
        coletadas[node_id] = valor
        revisao.append(node_id)
    return recebidos, revisao, coletadas


def _build_resposta_whatsapp(
    recebidos: List[Tuple[str, str]],
    revisao: List[str],
    missing_restante: List[Dict[str, str]],
) -> str:
    """Mensagem pt-BR pronta para o n8n reenviar ao produtor via WhatsApp."""
    partes: List[str] = []
    if recebidos:
        partes.append("Recebido: " + ", ".join(d for _, d in recebidos) + ".")
    if revisao:
        pendentes = ", ".join(_short_label(n) for n in dict.fromkeys(revisao))
        partes.append(f"Também anotei para revisão da nossa equipe: {pendentes}.")
    if missing_restante:
        faltam = ", ".join(_short_label(m["node_id"]) for m in missing_restante)
        partes.append(f"Ainda faltam: {faltam}.")
    else:
        partes.append(
            "Obrigado! Recebemos todos os dados necessários para seguir "
            "com a análise do seu projeto."
        )
    return " ".join(partes)


@app.post("/projects/collect-response")
def projects_collect_response(body: CollectResponseRequest) -> dict:
    """
    INBOUND do fluxo human-in-the-loop: o n8n devolve as respostas que o
    produtor enviou pelo WhatsApp; a plataforma mescla nos inputs MVPS do
    projeto persistido e recalcula os nós-raiz ainda pendentes.
    """
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{body.project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")

    stored = rows[0].get("mvps_inputs")
    inputs = dict(stored) if isinstance(stored, dict) else {}

    recebidos, revisao, coletadas = _merge_respostas(inputs, body.respostas)

    if body.phone or body.origem:
        meta = dict(coletadas.get("_meta") or {})
        if body.phone:
            meta["phone"] = body.phone
        if body.origem:
            meta["origem"] = body.origem
        meta["ultima_resposta_em"] = datetime.now(timezone.utc).isoformat()
        coletadas["_meta"] = meta
    if coletadas:
        inputs[_COLETA_RAW_KEY] = coletadas
    else:
        inputs.pop(_COLETA_RAW_KEY, None)

    missing_restante = detect_missing_human_inputs(inputs)

    atualizado = False
    if body.respostas:
        patch: Dict[str, Any] = {
            "mvps_inputs": inputs,
            "missing_human_nodes": missing_restante,
        }
        if not missing_restante:
            patch["status"] = "INPUTS_COMPLETE"
        try:
            client.update("projects", {"id": f"eq.{body.project_id}"}, patch)
            atualizado = True
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Falha ao atualizar o projeto no Supabase: {exc}",
            )

    return {
        "atualizado": atualizado,
        "project_id": body.project_id,
        "respostas_aplicadas": [node_id for node_id, _ in recebidos],
        "respostas_para_revisao": list(dict.fromkeys(revisao)),
        "missing_restante": missing_restante,
        "resposta_whatsapp": _build_resposta_whatsapp(recebidos, revisao, missing_restante),
    }


@app.post("/projects/graph")
def projects_graph(body: GraphRequest) -> dict:
    """Retorna o Grafo Direcionado Acíclico (DAG) com nós e arestas para visualização (Milestone M12)."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    payload = dag.build_graph_payload(result)
    return {
        "summary": {
            "total_nodes": len(payload["nodes"]),
            "total_edges": len(payload["edges"]),
            "vpl_liquido_rs": result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"],
            "tir_pct": result["indicadores_viabilidade"]["tir_interna_6_anos_pct"],
        },
        "graph": payload,
    }


@app.post("/projects/sensitivity")
def projects_sensitivity(body: SensitivityRequest) -> dict:
    """Análise de Sensibilidade paramétrica & Diagrama de Tornado (Milestone M13)."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    return dag.sensitivity_analysis(variations=body.variations, parameters=body.parameters)


@app.post("/projects/monte-carlo")
def projects_monte_carlo(body: MonteCarloRequest) -> dict:
    """Simulação estocástica de risco de crédito via Monte Carlo (Milestone M15)."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    return dag.monte_carlo_simulation(iterations=body.iterations, seed=body.seed)


@app.get("/projects/{project_id}/export/e-fno")
def project_export_efno(project_id: str) -> dict:
    """Exportador oficial compatível com e-FNO do Banco da Amazônia para projeto persistido (Milestone M14)."""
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
            detail=f"mvps_inputs armazenado é inválido: {exc}",
        )
    return documents.generate_efno_payload(kpis, inp)


@app.post("/projects/export/e-fno")
def projects_export_efno_direct(body: EvaluateRequest) -> dict:
    """Exportador oficial compatível com e-FNO do Banco da Amazônia a partir de inputs diretos (Milestone M14)."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    return documents.generate_efno_payload(result, inp)


@app.get("/projects/{project_id}/export/xlsx")
def project_export_xlsx(project_id: str):
    """Exporta dossiê completo de viabilidade em planilha Excel (.xlsx) com as 9 seções do documento legado em abas auditadas."""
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
            detail=f"mvps_inputs armazenado é inválido: {exc}",
        )
    output = export_xlsx.generate_viability_xlsx(kpis, inp)
    filename = f"Viabilidade_{re.sub(r'[^a-zA-Z0-9_-]', '_', inp.razao_social or 'Projeto')}_{project_id[:8]}.xlsx"
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/projects/export/xlsx")
def projects_export_xlsx_direct(body: EvaluateRequest):
    """Exporta dossiê completo de viabilidade em planilha Excel (.xlsx) a partir de inputs diretos do simulador."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    output = export_xlsx.generate_viability_xlsx(result, inp)
    safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', inp.razao_social or "Projeto")
    filename = f"Viabilidade_DesenvolveTO_{safe_name}.xlsx"
    return Response(
        content=output.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/territorial/municipalities")
def territorial_municipalities(
    region: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
) -> dict:
    """Observatório Territorial dos 139 municípios do Tocantins (Milestone M16)."""
    items = territorial.get_municipalities(region=region, search=search)
    return {
        "total": len(items),
        "cobertura": territorial.get_municipalities_coverage(),
        "region_filter": region,
        "search_filter": search,
        "municipalities": items,
    }


@app.get("/territorial/municipalities/{name}")
def territorial_municipality_detail(name: str) -> dict:
    """Perfil socioeconômico e vocação de município tocantinense (Milestone M16)."""
    profile = territorial.get_municipality_profile(name)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    return profile


@app.post("/projects/regional-policy")
def projects_regional_policy(body: EvaluateRequest) -> dict:
    """Avaliação de incentivos fiscais (PROSPERAR/PROINDÚSTRIA), PNDR e Score Tocantins 2045."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    return regional_policies.evaluate_regional_policy_benefits(inp, result)


@app.get("/sheet-sections")
def get_sheet_sections() -> dict:
    """Retorna as 14 seções conceituais do Mega-Painel Vertical da Folha 1 (Padrão K-Dense AI)."""
    sections = [s.to_dict() for s in sheet_sections.list_sheet_sections()]
    anchors = sheet_sections.get_anchor_cells_map()
    return {
        "paradigma": "Mega-Painel Vertical Contínuo (Folha 1 como 14 Abas Virtuais)",
        "padrao_arquitetural": "K-Dense AI Scientific Agent Architecture",
        "total_secoes": len(sections),
        "secoes": sections,
        "celulas_ancora": anchors,
    }


@app.get("/sheet-sections/{section_id}")
def get_sheet_section_detail(section_id: str) -> dict:
    """Retorna os detalhes e células-âncora de uma seção específica da planilha."""
    sec = sheet_sections.get_section_by_id(section_id)
    if sec is None:
        raise HTTPException(status_code=404, detail=f"Seção '{section_id}' não encontrada.")
    return sec.to_dict()


@app.get("/territorial/opportunities")
def territorial_opportunities(
    categoria: Optional[str] = Query(None),
    regiao: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
) -> dict:
    """Oportunidades Municipais, Orçamentárias (Senado/Transferegov), Regulatórias e FNO 2026."""
    items = opportunities.list_opportunities(
        categoria=categoria,
        regiao=regiao,
        search=search,
    )
    return {
        "total": len(items),
        "categoria_filter": categoria,
        "regiao_filter": regiao,
        "search_filter": search,
        "opportunities": items,
    }


@app.get("/territorial/municipalities/{name}/opportunities")
def territorial_municipality_opportunities(name: str) -> dict:
    """Perfil socioeconômico com oportunidades orçamentárias (Senado, Transferegov, FNO, DOE-TO) do município."""
    profile = territorial.get_municipality_profile(name)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    opps = opportunities.get_opportunities_for_municipality(name)
    return {
        "municipio": profile,
        "total_oportunidades": len(opps),
        "oportunidades": opps,
    }



