"""API FastAPI da plataforma Desenvolve TO (porta 8000)."""

from __future__ import annotations
import base64
import binascii
import dataclasses
import hashlib
import json
import ipaddress
import logging
import mimetypes
import os
import re
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Literal, Optional, Tuple

import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, TypeAdapter, ValidationError, field_validator

from src import (
    captacao,
    datas,
    __version__,
    ai_flows,
    anexo_analise,
    arquivos,
    api_agro,
    api_fco,
    audio_transcribe,
    auth,
    aws_bedrock,
    bot_brain,
    capex_extract,
    checklist_documental,
    coach,
    commit_publicado,
    codevasf_obras,
    compartilhar,
    pncp_compras,
    pncp_detalhe,
    conab_referencias,
    fno2026,
    fontes_oficiais,
    contextual_help,
    cost_reference,
    credit_review,
    db,
    despacho_agencia,
    documento_fiscal,
    documents,
    efno_campos,
    enrich,
    export_pacote,
    export_xlsx,
    ficha_unica,
    fomento_sources,
    fontes_saude,
    gdocs_export,
    geo_camadas,
    guardrails,
    java_bridge,
    log_seguro,
    mercadopago_checkout,
    numparse,
    opportunities,
    opportunities_feed,
    painel_servicos,
    oportunidades_copia,
    plain_language,
    pontos_mapa,
    precos_base_to as precos_base_to_lib,
    premissas,
    regimes,
    presentations,
    presets_to as presets_to_lib,
    processos,
    proposals,
    rag_context,
    regional_policies,
    sheet_sections,
    socioambiental,
    territorial,
    tesouro_capag,
    transferegov_convenios,
    whatsapp_collection,
    validade_http,
)
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
    _MVPS_COMPONENTS,
    detect_missing_human_inputs,
    detect_template_default_inheritance,
    upstream_subgraph,
)

logger = logging.getLogger("desenvolveto")


def _warm_opportunities_feed() -> None:
    """Aquece o cache das fontes live (Transferegov/CGU/DOE) em background.

    A primeira recoleta leva ~60-90s; sem o warm-up, o primeiro request a
    ``/territorial/opportunities`` pós-deploy pagava esse custo síncrono.
    Executado em daemon thread no startup — falha silenciosa por design
    (a rota serve o snapshot estático mesmo sem live).
    """
    try:
        started = time.monotonic()
        items = opportunities.list_opportunities()
        fontes = opportunities_feed.get_feed_status().get("fontes", {})
        resumo = {k: v.get("status") for k, v in fontes.items()}
        logger.info(
            "feed warm-up concluído em %.1fs — %d itens (%s)",
            time.monotonic() - started, len(items), resumo,
        )
    except Exception:
        logger.exception("feed warm-up falhou — snapshot estático segue servindo")


def _manter_opportunities_feed() -> None:
    """Aquece e confere de hora em hora: a base vencida se renova sem depender de visita.

    Também apaga do disco a cópia fora do prazo, mesmo que as fontes não respondam.
    """
    oportunidades_copia.apagar_vencidas()
    _warm_opportunities_feed()
    while True:
        time.sleep(60 * 60)
        oportunidades_copia.apagar_vencidas()
        try:
            opportunities.list_opportunities()
        except Exception:
            logger.exception("conferência do feed falhou — vale a base anterior")
        painel_servicos.registrar()


@asynccontextmanager
async def _lifespan(app: FastAPI):
    aws_bedrock.assert_guardrail_policy()
    threading.Thread(target=_manter_opportunities_feed, daemon=True).start()
    conab_referencias.iniciar_agendamento()
    leituras.iniciar()
    captacao.iniciar()
    yield


log_seguro.instalar()

app = FastAPI(title="Desenvolve TO — Argon Viabilidade", version=__version__, lifespan=_lifespan)
app.include_router(api_fco.router)
app.include_router(transferegov_convenios.router)
app.include_router(api_agro.router)
app.include_router(ficha_unica.router)
app.include_router(tesouro_capag.router)
app.include_router(fontes_oficiais.router)
app.include_router(pontos_mapa.router)
from src import schema_inputs  # noqa: E402
from src.transparencia import leituras  # noqa: E402
app.include_router(schema_inputs.router)


# --- Rate limit dos endpoints /ai/* (OpenRouter pago) ------------------------
# Endpoints públicos que consomem créditos LLM — sem limite, qualquer cliente
# poderia drenar a conta. 20 req/IP/hora por janela deslizante em memória.
_AI_RATE_IP: Dict[str, List[float]] = {}
_AI_RATE_LIMIT = 20
_AI_RATE_WINDOW_S = 60 * 60


app.middleware("http")(validade_http.etiquetar)


@app.middleware("http")
async def _ai_rate_limit_middleware(request: Request, call_next):
    if request.method == "POST" and request.url.path.startswith("/ai/"):
        ip = request.client.host if request.client else ""
        if ip and not _rate_hit(_AI_RATE_IP, ip, _AI_RATE_LIMIT, _AI_RATE_WINDOW_S):
            logger.warning("rate limit /ai excedido — path=%s", request.url.path)
            return JSONResponse(
                status_code=429,
                content={"detail": "Limite de requisições /ai excedido — tente novamente em instantes."},
            )
    return await call_next(request)


# --- Gate dos endpoints de documentação OpenAPI ------------------------------
# Swagger/ReDoc expõem o catálogo completo de rotas operacionais (webhooks,
# exports, coleta WhatsApp) — superfície de reconhecimento em produção
# (auditoria UX docs/vault/23, bug crítico 4). Fail-closed por padrão: sem
# ``EXPOSE_API_DOCS`` truthy no ambiente, /docs, /redoc e /openapi.json
# respondem 404 como se a rota não existisse. Staging liga a flag no env
# Dokploy; dev local via .env. ``/health`` NÃO entra no gate — é usado pelo
# HEALTHCHECK do Docker e pela verificação de deploy do protocolo.
_DOCS_GATE_PATHS = frozenset({"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})


def _api_docs_enabled() -> bool:
    return os.environ.get("EXPOSE_API_DOCS", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


@app.middleware("http")
async def _api_docs_gate_middleware(request: Request, call_next):
    if request.url.path in _DOCS_GATE_PATHS and not _api_docs_enabled():
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    return await call_next(request)

_INPUTS_ADAPTER = TypeAdapter(MinimumViableProjectInputs)
_INPUT_FIELDS = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}

# Chaves extra documentadas que atravessam ``inputs`` sem entrar no dataclass:
# blocos opcionais de contexto consumidos por endpoints auxiliares (nunca pelo
# motor). ``socioambiental`` alimenta o pré-check M93 — sem a exceção, todo
# endpoint com ``_parse_inputs`` rejeitaria o payload com 422.
_PASSTHROUGH_INPUT_KEYS = {"socioambiental"}
# Só existe no que já está gravado: metadados e respostas da coleta (BL-02).
# Quem escreve é a própria coleta; no corpo de um pedido continua dando 422.
_STORED_ONLY_INPUT_KEYS = {"_respostas_coletadas"}
CURVA_MIN_LEN = 6
CURVA_MAX_LEN = 10

_PERSIST_503 = "SUPABASE_KEY não configurada; persistência indisponível."


_INDEX_HTML = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8"><title>Desenvolve TO</title></head>
<body><p>Interface indisponível: static_index.html não encontrado. Verifique o deploy.</p></body>
</html>
"""


def _render_version(html_text: str) -> str:
    """Injeta a versão canônica (``src.__version__``) nos estáticos servidos."""
    return html_text.replace("{{APP_VERSION}}", __version__)


_STATIC_INDEX_FILE = os.path.join(os.path.dirname(__file__), "static_index.html")

# Flutter web é a página servida na raiz em produção (build no Dockerfile,
# --base-href /flutter/). A interface completa anterior (login da equipe,
# processos, proposals) segue preservada em /equipe (alias /legado) e a API
# não muda. Sem build Flutter presente (dev/testes), a raiz cai para a
# interface anterior — nenhum deploy quebra por ausência do artefato.
_FLUTTER_WEB_DEFAULT = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "flutter_web"
)


def _flutter_web_dir() -> str:
    return os.environ.get("FLUTTER_WEB_DIR", "").strip() or _FLUTTER_WEB_DEFAULT


@lru_cache(maxsize=4)
def _versao_flutter(base: str, _publicado_em: int) -> str:
    """Impressão digital do build: muda quando qualquer arquivo dele muda."""
    resumo = hashlib.sha256()
    for pasta, subpastas, arquivos in os.walk(base):
        subpastas.sort()
        for nome in sorted(arquivos):
            caminho = os.path.join(pasta, nome)
            resumo.update(os.path.relpath(caminho, base).encode())
            with open(caminho, "rb") as f:
                resumo.update(hashlib.file_digest(f, "sha256").digest())
    return "v-" + resumo.hexdigest()[:16]


def _versao_flutter_atual() -> str:
    base = os.path.realpath(_flutter_web_dir())
    indice = os.stat(os.path.join(base, "index.html"))
    return _versao_flutter(base, indice.st_mtime_ns)


def _motor_flutter_atual() -> str:
    """Endereço do motor gráfico (CanvasKit, 2 MB). Só muda quando o Flutter muda:
    com o endereço do build, cada publicação fazia todos baixarem de novo."""
    base = os.path.realpath(_flutter_web_dir())
    pasta = os.path.join(base, "canvaskit")
    if not os.path.isdir(pasta):
        return ""
    indice = os.stat(os.path.join(base, "index.html"))
    return "motor-" + _versao_flutter(pasta, indice.st_mtime_ns)[2:]


def _legacy_index() -> HTMLResponse:
    if os.path.isfile(_STATIC_INDEX_FILE):
        try:
            with open(_STATIC_INDEX_FILE, "r", encoding="utf-8") as f:
                return HTMLResponse(
                    content=compartilhar.aplicar(
                        _render_version(f.read()), *compartilhar.EQUIPE, "/equipe"
                    )
                )
        except Exception:
            pass
    return HTMLResponse(content=_INDEX_HTML)


@app.get("/", response_class=HTMLResponse)
def index(municipio: str = "") -> HTMLResponse:
    flutter_index = os.path.join(_flutter_web_dir(), "index.html")
    if os.path.isfile(flutter_index):
        try:
            with open(flutter_index, "r", encoding="utf-8") as f:
                # Endereço próprio por build: navegador e CDN guardavam fonte e
                # código da versão anterior depois de um deploy.
                motor = _motor_flutter_atual()
                pagina = f.read().replace(
                    '<base href="/flutter/">',
                    f'<base href="/flutter/{_versao_flutter_atual()}/">'
                    + (f'<meta name="motor-grafico" content="/flutter/{motor}/">' if motor else ""),
                    1,
                )
                cartao = compartilhar.do_municipio(municipio) or compartilhar.INICIO
                return HTMLResponse(
                    content=compartilhar.aplicar(pagina, *cartao),
                    headers={"Cache-Control": "no-cache"},
                )
        except Exception:
            pass
    return _legacy_index()


@app.get("/equipe", response_class=HTMLResponse)
@app.get("/legado", response_class=HTMLResponse)
def equipe_index() -> HTMLResponse:
    """Interface completa anterior: login, processos e proposals."""
    return _legacy_index()


_FLUTTER_NO_CACHE = {"flutter_bootstrap.js", "main.dart.js", "flutter_service_worker.js"}


@app.get("/flutter/{asset_path:path}")
def flutter_asset(asset_path: str) -> FileResponse:
    base = os.path.realpath(_flutter_web_dir())
    versao, _, resto = asset_path.partition("/")
    com_versao = re.fullmatch(r"(v|motor)-[0-9a-f]{16}", versao) is not None
    atual = ""
    if com_versao:
        do_motor = versao.startswith("motor-")
        atual = _motor_flutter_atual() if do_motor else _versao_flutter_atual()
        if do_motor:
            base = os.path.join(base, "canvaskit")
        asset_path = resto
    target = os.path.realpath(os.path.join(base, asset_path))
    if target != base and not target.startswith(base + os.sep):
        raise HTTPException(status_code=404, detail="Asset Flutter não encontrado")
    if not os.path.isfile(target):
        raise HTTPException(status_code=404, detail="Asset Flutter não encontrado")
    media_type = mimetypes.guess_type(target)[0] or "application/octet-stream"
    if target.endswith(".wasm"):
        media_type = "application/wasm"
    elif target.endswith(".js"):
        media_type = "text/javascript; charset=utf-8"
    if com_versao:
        # Página aberta antes do deploy pede a versão velha e recebe a nova:
        # serve, mas não deixa ninguém guardar com o endereço trocado.
        cache = (
            "public, max-age=31536000, immutable"
            if versao == atual
            else "no-store"
        )
    elif os.path.basename(target) in _FLUTTER_NO_CACHE:
        cache = "no-cache"
    else:
        cache = "public, max-age=86400"
    return FileResponse(target, media_type=media_type, headers={"Cache-Control": cache})


_STATIC_MANUAL_FILE = os.path.join(os.path.dirname(__file__), "static_manual.html")
_STATIC_ICONS_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "icons.svg")
_STATIC_GEO_DIR = os.path.join(os.path.dirname(__file__), "static", "geo")
_STATIC_VENDOR_MAPLIBRE_DIR = os.path.join(os.path.dirname(__file__), "static", "vendor", "maplibre")
# Endereço sem versão não pode valer um ano: o arquivo muda e quem já visitou fica com o antigo. Um dia, e a
# cópia vencida ainda aparece enquanto o navegador busca a nova.
_UM_DIA = {"Cache-Control": "public, max-age=86400, stale-while-revalidate=604800"}
_MAPLIBRE_VENDOR_MIME = {
    "maplibre-gl.js": "application/javascript; charset=utf-8",
    "maplibre-gl-csp-worker.js": "application/javascript; charset=utf-8",
    "maplibre-gl.css": "text/css; charset=utf-8",
}


@app.get("/static/compartilhar.jpg")
def static_compartilhar() -> FileResponse:
    """Imagem do cartão de quem compartilha o link."""
    return FileResponse(os.path.join(os.path.dirname(__file__), "static", "compartilhar.jpg"),
                        media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/static/icons.svg")
def static_icons_svg() -> Response:
    if os.path.isfile(_STATIC_ICONS_FILE):
        with open(_STATIC_ICONS_FILE, "r", encoding="utf-8") as f:
            return Response(
                content=f.read(),
                media_type="image/svg+xml",
                headers={"Cache-Control": "public, max-age=86400"},
            )
    raise HTTPException(status_code=404, detail="icons.svg não encontrado")


# As fotos vêm no build do Flutter; fora da imagem, da pasta do próprio app.
_FOTOS_PARLAMENTARES_DEV = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "apps", "desenvolve_to_flutter", "assets", "parlamentares"
)


@app.get("/static/parlamentares/{id_camara}.jpg")
def static_foto_parlamentar(id_camara: int) -> FileResponse:
    """Foto oficial da Câmara guardada no projeto, para a tela da equipe."""
    build = os.path.join(_flutter_web_dir(), "assets", "assets", "parlamentares")
    for pasta in (build, _FOTOS_PARLAMENTARES_DEV):
        caminho = os.path.join(pasta, f"{id_camara}.jpg")
        if os.path.isfile(caminho):
            return FileResponse(
                caminho,
                media_type="image/jpeg",
                headers={"Cache-Control": "public, max-age=86400"},
            )
    raise HTTPException(status_code=404, detail="Foto não encontrada")


@app.get("/static/vendor/maplibre/{asset_name}")
def static_vendor_maplibre(asset_name: str) -> Response:
    """Ativos self-hosted do MapLibre GL JS (sem CDN externa, compatível com CSP)."""
    media_type = _MAPLIBRE_VENDOR_MIME.get(asset_name)
    if not media_type:
        raise HTTPException(status_code=404, detail="Asset MapLibre não encontrado")
    path = os.path.join(_STATIC_VENDOR_MAPLIBRE_DIR, asset_name)
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return Response(
                content=f.read(),
                media_type=media_type,
                headers=_UM_DIA,
            )
    raise HTTPException(status_code=404, detail="Asset MapLibre ausente no servidor")


@app.get("/static/geo/to_municipios.geojson")
def static_geo_municipios() -> Response:
    """Malha oficial IBGE v3 dos 139 municípios do Tocantins (ativo estático offline)."""
    path = os.path.join(_STATIC_GEO_DIR, "to_municipios.geojson")
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return Response(
                content=f.read(),
                media_type="application/geo+json",
                headers=_UM_DIA,
            )
    raise HTTPException(status_code=404, detail="to_municipios.geojson não encontrado")


@app.get("/static/geo/to_centroides.json")
def static_geo_centroides() -> Response:
    """Centroides (bbox e label_point) dos 139 municípios do Tocantins (ativo estático offline)."""
    path = os.path.join(_STATIC_GEO_DIR, "to_centroides.json")
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return Response(
                content=f.read(),
                media_type="application/json",
                headers=_UM_DIA,
            )
    raise HTTPException(status_code=404, detail="to_centroides.json não encontrado")


@app.get("/manual", response_class=HTMLResponse)
def manual() -> HTMLResponse:
    if os.path.isfile(_STATIC_MANUAL_FILE):
        try:
            with open(_STATIC_MANUAL_FILE, "r", encoding="utf-8") as f:
                return HTMLResponse(content=_render_version(f.read()))
        except Exception:
            pass
    return HTMLResponse(content="<p>Manual indisponível.</p>")


class EvaluateRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


class _SeedRequest(BaseModel):
    """Seed compartilhada (F11): ``ge=0``, default 42, ``null`` → 42."""

    seed: int = Field(default=42, ge=0)

    @field_validator("seed", mode="before")
    @classmethod
    def _seed_null_para_padrao(cls, valor: Any) -> Any:
        return 42 if valor is None else valor


class SensitivityRequest(_SeedRequest):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    variations: Optional[List[float]] = None
    parameters: Optional[List[str]] = None
    # FILA-QMC-01: tamanho-base desejado do design Saltelli (coagido a 2**m;
    # default 128 → 128×(d+2) avaliações do motor).
    amostras_sobol: Optional[int] = Field(default=None, ge=8, le=8192)


class MonteCarloRequest(_SeedRequest):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    # FILA-QMC-01: total de avaliações coagido a potência de 2 (Sobol base +
    # antitéticas); 2048/4096 são os níveis de referência da spec.
    iterations: int = Field(default=2048, ge=10, le=8192)


class GraphRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


class GraphTraceRequest(BaseModel):
    """FILA-CYTO-01: upstream trace — 'explique este número' no DAG."""
    inputs: Dict[str, Any] = Field(default_factory=dict)
    node_key: str = Field(min_length=1, max_length=120)



class EnrichRequest(BaseModel):
    cnpj_ou_cpf: str = ""
    setor_override: Optional[str] = None


class CollectResponseRequest(BaseModel):
    """Payload inbound do n8n com as respostas do produtor via WhatsApp."""
    project_id: str
    respostas: Dict[str, Any] = Field(default_factory=dict)
    phone: Optional[str] = None
    origem: Optional[str] = None


class BotReplyRequest(BaseModel):
    """Mensagem inbound do bot WhatsApp para o cérebro Bedrock+RAG (UX-6).

    ``text`` chega já sanitizado pelo worker n8n (que reaplica ``sanitize_pii``
    server-side por defesa em profundidade). ``contexto`` pode vir pronto do
    worker; se vier só ``phone``/``project_id``, o endpoint tenta resolver o
    contexto de projeto via ``rag_context`` (best-effort — falha não derruba
    a resposta).
    """
    text: str = Field(min_length=1, max_length=4000)
    phone: Optional[str] = None
    contexto: Optional[str] = None
    project_id: Optional[str] = None
    channel: str = "whatsapp"
    session_id: Optional[str] = None


class ProcessoCreate(BaseModel):
    project_id: str
    linha_fomento: Optional[str] = None
    orgao_destino: Optional[str] = None
    responsavel: Optional[str] = None
    observacoes: Optional[str] = None


class ProcessoStatusReq(BaseModel):
    status: str
    autor: Optional[str] = None
    descricao: Optional[str] = None


class ProcessoNotaReq(BaseModel):
    texto: str
    autor: Optional[str] = None


class ProcessoAssumirReq(BaseModel):
    responsavel: Optional[str] = None  # gestão pode atribuir a terceiros


class ProcessoDevolverReq(BaseModel):
    motivo: Optional[str] = None


class ProcessoAndamentoReq(BaseModel):
    descricao: str
    fonte: Optional[str] = None      # ex.: "gestor BASA", "e-FNO", "e-mail"
    protocolo: Optional[str] = None  # nº de protocolo externo, se houver
    doc_ids_reabrir: List[str] = []  # docs do checklist que a exigência reabre


class ProcessoInterpretarReq(BaseModel):
    texto: str = Field(min_length=5)  # retorno do gestor, colado pelo operador


class ProcessoDespachoReq(BaseModel):
    orgao_destino: str
    forma: str
    protocolo: Optional[str] = None
    autor: Optional[str] = None
    observacao: Optional[str] = None


class ProcessoUpdateReq(BaseModel):
    responsavel: Optional[str] = None
    orgao_destino: Optional[str] = None
    prioridade: Optional[str] = None
    linha_fomento: Optional[str] = None
    observacoes: Optional[str] = None


class DocStatusRequest(BaseModel):
    """Marca o andamento de um documento obrigatório do dossiê de protocolo."""
    doc_id: str
    status: str  # pendente | em_andamento | pronto | dispensado
    observacao: Optional[str] = None


_DOC_STATUS_VALIDOS = {"pendente", "em_andamento", "pronto", "dispensado"}


class SocioambientalPreCheckRequest(BaseModel):
    """Body do pré-check socioambiental — mesmo shape do evaluate.

    ``inputs`` é ``Any`` de propósito: o pré-check degrada qualquer
    malformação para o packet honesto (pendente/nao_verificado) em vez de
    rejeitar — o endpoint nunca responde 5xx por payload ruim.
    """
    inputs: Any = None


def _attach_passthrough_keys(
    inp: MinimumViableProjectInputs, raw: Any, *, armazenado: bool = False
) -> MinimumViableProjectInputs:
    """Reanexa os blocos de contexto; os de coleta só quando ``raw`` veio do banco."""
    if isinstance(raw, dict):
        for _k in _PASSTHROUGH_INPUT_KEYS | (_STORED_ONLY_INPUT_KEYS if armazenado else set()):
            if _k in raw:
                setattr(inp, _k, raw[_k])
    return inp


def _hydrate_stored_inputs(
    mvps_stored: Any, *, invalid_status: int = 500
) -> MinimumViableProjectInputs:
    """Hidrata ``mvps_inputs`` persistido preservando blocos passthrough (BL-02/BL-03)."""
    raw = mvps_stored if isinstance(mvps_stored, dict) else {}
    try:
        inp = _INPUTS_ADAPTER.validate_python(raw)
    except ValidationError as exc:
        raise HTTPException(
            status_code=invalid_status,
            detail=f"mvps_inputs armazenado é inválido ({exc.error_count()} erro(s))",
        ) from exc
    return _attach_passthrough_keys(inp, raw, armazenado=True)


def _parse_inputs(
    raw_inputs: Dict[str, Any], *, armazenado: bool = False
) -> MinimumViableProjectInputs:
    """Valida ``inputs``. ``armazenado=True`` só para ``mvps_inputs`` lido do banco."""
    aceitas = _PASSTHROUGH_INPUT_KEYS | (_STORED_ONLY_INPUT_KEYS if armazenado else set())
    unknown = sorted(set(raw_inputs) - _INPUT_FIELDS - aceitas)
    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Campos desconhecidos em 'inputs': {unknown}",
        )
    try:
        inp = _INPUTS_ADAPTER.validate_python(raw_inputs)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())
    _attach_passthrough_keys(inp, raw_inputs, armazenado=armazenado)
    if not armazenado:
        # No projeto salvo, quem diz se houve escolha é o resultado guardado.
        inp._regime_escolhido = regimes.informado(raw_inputs)
    curva = getattr(inp, "curva_ocupacao_capacidade", [])
    if not (CURVA_MIN_LEN <= len(curva) <= CURVA_MAX_LEN):
        raise HTTPException(
            status_code=422,
            detail=(
                f"curva_ocupacao_capacidade deve ter entre {CURVA_MIN_LEN} e "
                f"{CURVA_MAX_LEN} anos (recebido: {len(curva)})"
            ),
        )
    try:
        inp.validate()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return inp


_STARTED_AT = datetime.now(timezone.utc)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "commit": commit_publicado.atual(),
        "db_configured": db.get_client() is not None,
        "feed": opportunities_feed.get_feed_status().get("fonte"),
        "uptime_s": int((datetime.now(timezone.utc) - _STARTED_AT).total_seconds()),
    }


@app.get("/health/parity")
def health_parity() -> dict:
    """Placar de paridade Python x Java Core (M71 — Strangler Fig shadow mode)."""
    return java_bridge.get_parity_health()


@app.get("/vectors/tocantins-2045")
def vectors_tocantins_2045() -> dict:
    return territorial.get_strategic_vectors()


@app.get("/presets/to")
def presets_to() -> dict:
    return {
        "presets": presets_to_lib.com_referencias(),
        "fonte": presets_to_lib.BIBLIOTECA_VERSAO,
        # Diz à tela se vale oferecer a referência opcional, sem outro pedido.
        "referencias_conab": conab_referencias.ativa(),
    }


@app.get("/precos/to")
def precos_to() -> dict:
    """Base auditável de preços do Tocantins (protocolo PRISMA — vault doc 17)."""
    return {
        "entries": precos_base_to_lib.PRECOS_BASE_TO,
        "protocolo": precos_base_to_lib.PROTOCOLO,
        "n": len(precos_base_to_lib.PRECOS_BASE_TO),
    }


class CostIngestRequest(BaseModel):
    custom_records: Optional[List[Dict[str, Any]]] = None
    persist_supabase: bool = False


@app.get("/costs/references")
def costs_references(
    fonte: Optional[str] = None,
    orgao: Optional[str] = None,
    tabela: Optional[str] = None,
    municipio_ibge: Optional[str] = None,
    caso_base: Optional[str] = None,
    fase: Optional[str] = None,
) -> dict:
    """Camada versionada de referências oficiais de custos (`cost_reference` — DATA-1 / vault doc 28)."""
    refs = cost_reference.get_cost_references(
        fonte=fonte,
        orgao=orgao,
        tabela=tabela,
        municipio_ibge=municipio_ibge,
        caso_base=caso_base,
        fase=fase,
    )
    return {
        "version": cost_reference.COST_REFERENCE_VERSION,
        "total": len(refs),
        "references": refs,
    }


@app.get("/costs/base-cases")
def costs_base_cases() -> dict:
    """Os 4 casos-base calibrados por fontes oficiais (Fase 1 + Fase 2 — vault doc 28)."""
    cases = cost_reference.get_calibrated_base_cases()
    return {
        "version": cost_reference.COST_REFERENCE_VERSION,
        "total": len(cases),
        "cases": cases,
    }


@app.post("/costs/ingest")
def costs_ingest(body: CostIngestRequest) -> dict:
    """Ingere registros na camada `cost_reference` bloqueando fontes privadas na lista de alerta."""
    try:
        return cost_reference.ingest_cost_references(
            custom_records=body.custom_records,
            persist_supabase=body.persist_supabase,
        )
    except cost_reference.BlockedPrivateSourceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _insert_project_row(client, row: Dict[str, Any]) -> Tuple[list, Optional[str]]:
    """Insert em ``projects`` resiliente a FK pendente.

    Quando ``vetor_tocantins_2045_code`` referencia um vetor ainda não
    semeado em ``strategic_vectors`` (PostgREST 409 / PG 23503), retenta sem
    o campo — o código permanece preservado dentro de ``mvps_inputs`` —
    e devolve o código descartado para aviso ao chamador.
    """
    try:
        return client.insert("projects", row), None
    except httpx.HTTPStatusError as exc:
        resp = exc.response
        code = row.get("vetor_tocantins_2045_code")
        if code and resp is not None and resp.status_code == 409:
            try:
                pgcode = resp.json().get("code")
            except Exception:
                pgcode = None
            if pgcode == "23503":
                rows = client.insert(
                    "projects", {**row, "vetor_tocantins_2045_code": None})
                return rows, code
        raise


def _supabase_persist_error(exc: httpx.HTTPError) -> HTTPException:
    """Mapeia falha de escrita no Supabase: erro determinístico de dados
    (PostgREST 4xx, ex.: violação de constraint) vira 422 com o detalhe real —
    que atravessa o gateway — em vez de 502, cuja página o Cloudflare
    substitui por HTML genérico de indisponibilidade."""
    resp = getattr(exc, "response", None)
    if isinstance(exc, httpx.HTTPStatusError) and resp is not None and resp.status_code < 500:
        try:
            msg = resp.json().get("message") or str(exc)
        except Exception:
            msg = str(exc)
        return HTTPException(
            status_code=422,
            detail=f"Dados rejeitados pela persistência (PostgREST {resp.status_code}): {msg}",
        )
    return HTTPException(
        status_code=502, detail=f"Falha ao persistir no Supabase: {exc}")


async def _operador_se_salva(
    persist: bool = Query(False),
    persist_graph: bool = Query(False),
    authorization: Optional[str] = Header(None),
) -> Optional[auth.AuthCtx]:
    """Calcular é aberto; salvar exige sessão de operador, como as outras escritas."""
    if not (persist or persist_graph):
        return None
    return await auth.require_role("operador")(authorization)


def _avaliar(body: EvaluateRequest) -> Tuple[MinimumViableProjectInputs, FinancialViabilityDAG, dict]:
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    _py_t0 = time.perf_counter()
    try:
        result = dag.evaluate()
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    py_latency_ms = round((time.perf_counter() - _py_t0) * 1000.0, 2)

    inputs_payload = body.inputs if isinstance(body.inputs, dict) else dataclasses.asdict(inp)
    if java_bridge.is_java_primary():
        java_res, java_latency_ms = java_bridge.call_java_evaluate(inputs_payload)
        if java_res is not None:
            scr_py = result.get("endividamento_scr") or {}
            deducao_scr_py = bool(scr_py.get("deduzir_divida_previa_cfads"))
            est_py = result.get("estrutura_societaria") or {}
            result = {
                **java_res,
                "solvencia_bancaria": (
                    result.get("solvencia_bancaria")
                    if deducao_scr_py
                    else java_res.get("solvencia_bancaria")
                ),
                "checkup_basa": (
                    result.get("checkup_basa")
                    if deducao_scr_py
                    else (java_res.get("checkup_basa") or result.get("checkup_basa"))
                ),
                "endividamento_scr": java_res.get("endividamento_scr") or scr_py,
                "estrutura_societaria": java_res.get("estrutura_societaria") or est_py,
                "_engine": "java-core",
            }
        else:
            result = {**result, "_engine": "python-fallback", "_java_latency_ms": java_latency_ms}
    elif java_bridge.is_shadow_enabled():
        threading.Thread(
            target=java_bridge.run_shadow_compare,
            args=(inputs_payload, result),
            kwargs={
                "canonical_case": inp.razao_social,
                "corrigir_bugs_legado": inp.corrigir_bugs_planilha_legada,
                "python_latency_ms": py_latency_ms,
            },
            daemon=True,
        ).start()
    result = {**result, "regime_tributario": regimes.bloco(inp, body.inputs)}
    return inp, dag, result


def _exige_regime(body: EvaluateRequest) -> None:
    """Projeto salvo guarda um regime escolhido, nunca um padrão que ninguém viu."""
    if not regimes.informado(body.inputs):
        raise HTTPException(status_code=422, detail=regimes.PEDE.replace("calcular", "salvar"))


def _linha_do_projeto(body: EvaluateRequest, inp: MinimumViableProjectInputs, result: dict) -> Dict[str, Any]:
    enquadramento = result["enquadramento_e_financiadores"]
    mvps = dataclasses.asdict(inp)
    # Blocos passthrough (ex.: ``socioambiental``) não entram no dataclass —
    # reanexar para que endpoints auxiliares (pré-check M93) leiam do JSONB.
    for _k in _PASSTHROUGH_INPUT_KEYS:
        if isinstance(body.inputs, dict) and _k in body.inputs:
            mvps[_k] = body.inputs[_k]
    return {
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


def _grafo_do_projeto(dag: FinancialViabilityDAG, result: dict) -> Tuple[List[dict], List[dict]]:
    payload = dag.build_graph_payload(result)
    nos = [{k: n[k] for k in ("node_key", "node_type", "formula_expr", "node_value")} for n in payload["nodes"]]
    arestas = [{k: a[k] for k in ("source_node_key", "target_node_key", "edge_relation")} for a in payload["edges"]]
    return nos, arestas


def _com_avisos(body: EvaluateRequest, inp: MinimumViableProjectInputs, result: dict) -> dict:
    # Guard anti-contaminação de template (campos herdados do caso-base
    # Charque (kg) quando o produto é outro) — fail-visible, não bloqueia.
    contaminacao = detect_template_default_inheritance(body.inputs)
    if contaminacao["campos_suspeitos"]:
        result = {**result, "avisos_contaminacao_template": contaminacao}
    # Nós-raiz pendentes — o coach contextual (UX-4) e os canais de coleta
    # leem o estado do DAG direto da resposta de evaluate, sem chamada extra.
    result = {
        **result,
        "missing_human_nodes": detect_missing_human_inputs(
            body.inputs if isinstance(body.inputs, dict) else dataclasses.asdict(inp)),
        # O que o cálculo usou sem a pessoa informar, e como o VPL é feito.
        "transparencia": premissas.bloco(result, inp, body.inputs if isinstance(body.inputs, dict) else None),
        "giro_fno": fno2026.giro_do_resultado(result, inp),
    }
    return result


@app.post("/projects/evaluate")
def projects_evaluate(
    body: EvaluateRequest,
    persist: bool = Query(False),
    persist_graph: bool = Query(False),
    ctx: Optional[auth.AuthCtx] = Depends(_operador_se_salva),
) -> dict:
    if persist or persist_graph:
        _exige_regime(body)
    inp, dag, result = _avaliar(body)
    if persist or persist_graph:
        client = db.get_client()
        if client is None:
            raise HTTPException(status_code=503, detail=_PERSIST_503)
        project_row = _linha_do_projeto(body, inp, result)
        try:
            rows, vetor_dropped = _insert_project_row(client, project_row)
        except httpx.HTTPError as exc:
            raise _supabase_persist_error(exc)
        project_id = rows[0].get("id") if rows else None
        result = {**result, "project_id": project_id}
        if vetor_dropped:
            result = {**result, "aviso_persistencia": (
                f"vetor_tocantins_2045_code '{vetor_dropped}' ainda não "
                "cadastrado em strategic_vectors — projeto gravado sem "
                "vínculo FK (código preservado em mvps_inputs).")}

        if persist_graph:
            nos, arestas = _grafo_do_projeto(dag, result)
            if project_id:
                try:
                    client.insert("graph_nodes", [{"project_id": project_id, **n} for n in nos])
                    client.insert("graph_edges", [{"project_id": project_id, **a} for a in arestas])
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
                    "graph": {"nodes": len(nos), "edges": len(arestas)},
                }
            if project_id and _atualizar_projeto_ligado():
                result = {**result, "atualizacao": {"base": _digital(rows[0].get("mvps_inputs"))}}
        # Sem isso, um operador comum não abre processo sobre o que acabou de salvar.
        if project_id:
            result = {**result, "acesso_ao_projeto": processos.registrar_posse_do_criador(
                project_id, ctx.operador, ctx.nome or "evaluate")}
    return _com_avisos(body, inp, result)


# --- Atualizar um projeto salvo (migration 024) ------------------------------
# A versão anterior é copiada e a nova gravada na mesma transação, no banco.
def _atualizar_projeto_ligado() -> bool:
    """Ligado: a tabela de versões (024) existe no banco. ``=0`` desliga sem publicar código."""
    return os.environ.get("ATUALIZAR_PROJETO_ENABLED", "1").strip().lower() not in ("0", "false", "no", "off")


def _digital(mvps: Any) -> str:
    """Identifica os dados salvos que a pessoa tinha na tela."""
    return hashlib.sha256(json.dumps(mvps or {}, sort_keys=True).encode("utf-8")).hexdigest()


_MOTIVOS_NAO_ATUALIZA = {
    "processo_despachado": "o processo deste projeto já foi despachado com os números anteriores. Salve como novo projeto.",
    "taxa_cobrada": "a taxa deste projeto já foi cobrada com os números anteriores. Salve como novo projeto.",
    "mudou": "alguém mudou este projeto depois que você o salvou. Nada foi sobrescrito; salve como novo projeto.",
}


class AtualizarProjetoRequest(EvaluateRequest):
    base: str = Field(min_length=64, max_length=64)
    confirmar: bool = False


_MOTIVOS_NAO_RESTAURA = {
    "processo_despachado": "O processo deste projeto já foi despachado com os números atuais. Nada mudou.",
    "taxa_cobrada": "A taxa deste projeto já foi cobrada com os números atuais. Nada mudou.",
    "mudou": "O projeto mudou depois que você abriu esta lista. Nada foi trocado; abra a lista de novo.",
}


def _nao_atualiza(motivo: str, restaurando: bool = False) -> HTTPException:
    if motivo == "nao_encontrado":
        return HTTPException(status_code=404, detail="Projeto não encontrado.")
    if restaurando and motivo in _MOTIVOS_NAO_RESTAURA:
        return HTTPException(status_code=409, detail=_MOTIVOS_NAO_RESTAURA[motivo])
    return HTTPException(status_code=409, detail="Não foi atualizado: " + _MOTIVOS_NAO_ATUALIZA.get(motivo, motivo))


def _trocar_versao(client, ctx: auth.AuthCtx, project_id: str, vistos: dict, novo: dict,
                   nos: List[dict], arestas: List[dict], descricao: str, metadados: dict,
                   restaurando: bool = False) -> dict:
    """Guarda a versão atual e grava a nova, numa transação só (migration 024)."""
    try:
        gravado = client.rpc("atualizar_projeto", {
            "p_project_id": project_id,
            "p_inputs_vistos": vistos,
            "p_novo": novo,
            "p_nos": nos,
            "p_arestas": arestas,
            "p_autor_id": ctx.operador.get("id"),
            "p_autor_nome": ctx.nome,
            "p_descricao": descricao,
            "p_metadados": metadados,
        })
    except httpx.HTTPError as exc:
        raise _supabase_persist_error(exc)
    if not isinstance(gravado, dict) or not gravado.get("ok"):
        raise _nao_atualiza(str(gravado.get("motivo")) if isinstance(gravado, dict) else "resposta inesperada do banco",
                            restaurando)
    return gravado


@app.put("/projects/{project_id}")
def atualizar_projeto(
    project_id: str,
    body: AtualizarProjetoRequest,
    ctx: auth.AuthCtx = Depends(auth.require_project("operador")),
) -> dict:
    """Troca os números de um projeto salvo e guarda a versão anterior.

    Exige ``confirmar`` e a ``base`` devolvida no salvamento. Não atualiza
    projeto despachado, com taxa cobrada ou mudado por outra pessoa. Devolvido
    pelo gestor aceita correção (migration 025).
    """
    if not _atualizar_projeto_ligado():
        raise HTTPException(status_code=503, detail="Atualizar projeto salvo está desligado.")
    if not body.confirmar:
        raise HTTPException(status_code=422, detail="Confirme a atualização: os números salvos serão trocados.")
    _exige_regime(body)
    client = db.get_service_role_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise _nao_atualiza("nao_encontrado")
    vistos = rows[0].get("mvps_inputs") or {}
    inp, dag, result = _avaliar(body)
    novo = _linha_do_projeto(body, inp, result)
    # Respostas da coleta e blocos que o formulário não envia continuam no projeto.
    for chave in (_PASSTHROUGH_INPUT_KEYS | _STORED_ONLY_INPUT_KEYS) & set(vistos):
        novo["mvps_inputs"].setdefault(chave, vistos[chave])
    if _digital(vistos) != body.base:
        if _digital(vistos) != _digital(novo["mvps_inputs"]):
            raise _nao_atualiza("mudou")
        # Pedido repetido (a resposta anterior se perdeu): já está gravado.
        return _com_avisos(body, inp, {**result, "project_id": project_id, "atualizacao": {
            "base": _digital(vistos), "versao_guardada": None}})
    antes = dataclasses.asdict(_hydrate_stored_inputs(vistos))
    campos = [c for c, v in dataclasses.asdict(inp).items() if v != antes.get(c)]
    nomes = ", ".join(_short_label(c) for c in campos[:8]) + (f" e mais {len(campos) - 8}" if len(campos) > 8 else "")
    nos, arestas = _grafo_do_projeto(dag, result)
    gravado = _trocar_versao(
        client, ctx, project_id, vistos, novo, nos, arestas,
        f"Números do projeto atualizados: {nomes or 'recalculado sem mudança nos dados'}. "
        "A versão anterior está guardada.", {"campos": campos})
    result = {
        **result,
        "project_id": project_id,
        "graph": {"nodes": len(nos), "edges": len(arestas)},
        "atualizacao": {"base": _digital(gravado.get("mvps_inputs")), "versao_guardada": gravado.get("versao_guardada")},
    }
    return _com_avisos(body, inp, result)


def _mudancas(antes: Dict[str, Any], depois: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Campos diferentes entre duas versões. Lista e bloco só dizem que mudaram."""
    def simples(v: Any) -> Any:
        return None if isinstance(v, (list, dict)) else v
    return [
        {"campo": _short_label(c), "antes": simples(antes.get(c)), "depois": simples(depois.get(c)),
         "detalhado": not isinstance(antes.get(c), (list, dict)) and not isinstance(depois.get(c), (list, dict))}
        for c in sorted(_INPUT_FIELDS & (set(antes) | set(depois))) if antes.get(c) != depois.get(c)
    ]


@app.get("/projects")
def projetos_salvos(
    busca: str = Query("", max_length=80), limite: int = Query(20, ge=1, le=100),
    ctx: auth.AuthCtx = Depends(auth.require_role("leitor")),
) -> dict:
    """Projetos salvos que a pessoa pode abrir, do mais novo para o mais antigo.

    A leitura usa a sessão dela: quem decide o que aparece é a policy
    ``projects_le_por_acesso`` (migration 021), a mesma da posse por projeto.
    """
    filtro = {"select": "id,razao_social,municipio,updated_at,vpl:calculated_kpis->indicadores_viabilidade->vpl_liquido_12aa_rs",
              "order": "updated_at.desc", "limit": str(limite)}
    nome = re.sub(r"[^\w\s.&-]", " ", busca).strip()
    if nome:
        filtro["razao_social"] = f"ilike.*{nome}*"
    try:
        linhas = ctx.client.select("projects", filtro)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    return {"projetos": [{"project_id": x["id"], "razao_social": x.get("razao_social"), "municipio": x.get("municipio"),
                          "atualizado_em": x.get("updated_at"), "vpl_rs": x.get("vpl")} for x in linhas]}


@app.get("/projects/{project_id}/formulario")
def projeto_no_formulario(
    project_id: str, ctx: auth.AuthCtx = Depends(auth.require_project("leitor")),
) -> dict:
    """Dados e resultado guardados, para reabrir no formulário. Não recalcula nem grava nada."""
    client = db.get_service_role_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        linhas = client.select("projects", {
            "id": f"eq.{project_id}", "select": "razao_social,updated_at,mvps_inputs,calculated_kpis"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not linhas:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    guardado, resultado = linhas[0].get("mvps_inputs") or {}, linhas[0].get("calculated_kpis") or {}
    return {
        "project_id": project_id,
        "razao_social": linhas[0].get("razao_social"),
        "atualizado_em": linhas[0].get("updated_at"),
        "base": _digital(guardado),
        "inputs": {c: v for c, v in guardado.items() if c in _INPUT_FIELDS | _PASSTHROUGH_INPUT_KEYS},
        # Sem a escolha registrada, o regime guardado era um padrão que ninguém viu.
        "regime_escolhido": bool((resultado.get("regime_tributario") or {}).get("escolhido")),
        "resultado": resultado if resultado.get("indicadores_viabilidade") else None,
        "pode_atualizar": _atualizar_projeto_ligado() and auth.ROLE_LEVEL.get(ctx.papel, 0) >= auth.ROLE_LEVEL["operador"],
    }


@app.get("/projects/{project_id}/versoes")
def versoes_do_projeto(
    project_id: str, ctx: auth.AuthCtx = Depends(auth.require_project("leitor")),
) -> dict:
    """Versões anteriores, da mais nova para a mais antiga, e o que mudou em seguida."""
    client = db.get_service_role_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        atual = client.select("projects", {"id": f"eq.{project_id}", "select": "mvps_inputs,vpl:calculated_kpis->indicadores_viabilidade->vpl_liquido_12aa_rs"})
        linhas = client.select("projects_versoes", {
            "project_id": f"eq.{project_id}", "order": "versao.desc",
            "select": "versao,substituida_em,substituida_por_nome,inputs:projeto->mvps_inputs,"
                      "indicadores:projeto->calculated_kpis->indicadores_viabilidade",
        })
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not atual:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    seguinte, versoes = atual[0].get("mvps_inputs") or {}, []
    for linha in linhas:
        inputs, ind = linha.get("inputs") or {}, linha.get("indicadores") or {}
        versoes.append({
            "versao": linha["versao"],
            "substituida_em": linha["substituida_em"],
            "substituida_por": linha.get("substituida_por_nome"),
            "vpl_rs": ind.get("vpl_liquido_12aa_rs"),
            "mudancas": _mudancas(inputs, seguinte),
        })
        seguinte = inputs
    return {
        "project_id": project_id,
        "base": _digital(atual[0].get("mvps_inputs")),
        "vpl_atual_rs": atual[0].get("vpl"),
        "pode_restaurar": _atualizar_projeto_ligado() and auth.ROLE_LEVEL.get(ctx.papel, 0) >= auth.ROLE_LEVEL["operador"],
        "versoes": versoes,
    }


class RestaurarVersaoRequest(BaseModel):
    base: str = Field(min_length=64, max_length=64)
    confirmar: bool = False


_COLUNAS_DA_VERSAO = (
    "razao_social", "municipio", "uf", "setor", "porte_enquadrado", "fundo_competente",
    "vetor_tocantins_2045_code", "mvps_inputs", "calculated_kpis", "missing_human_nodes", "status",
)


@app.post("/projects/{project_id}/versoes/{versao}/restaurar")
def restaurar_versao(
    project_id: str,
    versao: int,
    body: RestaurarVersaoRequest,
    ctx: auth.AuthCtx = Depends(auth.require_project("operador")),
) -> dict:
    """Volta aos números de uma versão guardada, exatamente como estavam.

    A versão que estava valendo vai para o histórico antes. Não recalcula.
    Segue as mesmas recusas de ``atualizar_projeto``.
    """
    if not _atualizar_projeto_ligado():
        raise HTTPException(status_code=503, detail="Atualizar projeto salvo está desligado.")
    if not body.confirmar:
        raise HTTPException(status_code=422, detail="Confirme a volta à versão: os números atuais serão trocados.")
    client = db.get_service_role_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        atual = client.select("projects", {"id": f"eq.{project_id}", "select": "mvps_inputs"})
        guardada = client.select("projects_versoes", {
            "project_id": f"eq.{project_id}", "versao": f"eq.{versao}", "select": "projeto,grafo"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not atual:
        raise _nao_atualiza("nao_encontrado")
    if not guardada:
        raise HTTPException(status_code=404, detail="Versão não encontrada.")
    vistos = atual[0].get("mvps_inputs") or {}
    novo = {c: guardada[0]["projeto"].get(c) for c in _COLUNAS_DA_VERSAO}
    # O que a coleta recebeu não volta no tempo.
    novo["mvps_inputs"] = {**(novo["mvps_inputs"] or {}), **{k: vistos[k] for k in _STORED_ONLY_INPUT_KEYS & set(vistos)}}
    ind = (novo["calculated_kpis"] or {}).get("indicadores_viabilidade") or {}
    saida = {"ok": True, "project_id": project_id, "versao": versao,
             "razao_social": novo["razao_social"], "vpl_rs": ind.get("vpl_liquido_12aa_rs")}
    if _digital(vistos) != body.base:
        if _digital(vistos) != _digital(novo["mvps_inputs"]):
            raise _nao_atualiza("mudou", restaurando=True)
        return {**saida, "base": _digital(vistos), "versao_guardada": None}  # pedido repetido
    grafo = guardada[0].get("grafo") or {}
    gravado = _trocar_versao(
        client, ctx, project_id, vistos, novo, grafo.get("nos") or [], grafo.get("arestas") or [],
        f"Projeto voltou aos números da versão {versao}. A versão que estava valendo foi guardada.",
        {"versao_restaurada": versao}, restaurando=True)
    return {**saida, "base": _digital(gravado.get("mvps_inputs")), "versao_guardada": gravado.get("versao_guardada")}


@app.delete("/projects/{project_id}", dependencies=[Depends(auth.require_role("supervisor"))])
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
        resp = getattr(exc, "response", None) if isinstance(exc, httpx.HTTPStatusError) else None
        if resp is not None and "projects_versoes" in resp.text:
            raise HTTPException(status_code=409, detail="Este projeto tem versões anteriores guardadas e não foi apagado.")
        raise HTTPException(status_code=502, detail=f"Falha ao remover o projeto no Supabase: {exc}")
    return {"deleted": True, "project_id": project_id}


_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
_TIPO_DOCUMENTO = {"carta_consulta": ("carta-consulta", "carta-consulta"), "definitivo": ("projeto-definitivo", "memorial")}


def _o_que_falta(entradas: Any, inp: MinimumViableProjectInputs) -> List[Dict[str, Any]]:
    """Pergunta sem resposta e valor herdado do projeto de exemplo.

    Projeto salvo já vem preenchido com o exemplo: só procurar campo vazio diria que está sempre completo."""
    entradas = entradas if isinstance(entradas, dict) else {}
    herdados = [c["campo"] for c in detect_template_default_inheritance(entradas)["campos_suspeitos"]]
    # Máquinas, obras e folha saem da lista de itens e do quadro de pessoal, quando há: aí o campo avulso não entra na conta.
    contado = arquivos.entradas_usadas(dataclasses.replace(inp, **{c: None for c in herdados}))
    return [*detect_missing_human_inputs(entradas), *({"node_id": c} for c in herdados if contado[c] is None)]


def _guarda_arquivo(row: dict, tipo: str, nome: str, mime: str, conteudo: Any, kpis: dict, inp: Any) -> Dict[str, str]:
    """Guarda o que acabou de ser gerado, em segundo plano. Devolve o cabeçalho com o ``run_id``."""
    run_id = arquivos.registra(
        tipo, nome, mime, conteudo.encode("utf-8") if isinstance(conteudo, str) else conteudo, kpis, inp,
        project_id=str(row["id"]) if row.get("id") else None,
        faltantes=_o_que_falta(row.get("mvps_inputs"), inp), calculado_em=row.get("updated_at"))
    return {"X-Arquivo-Run-Id": run_id} if run_id else {}


@app.get("/projects/{project_id}/documents", dependencies=[Depends(auth.require_project("leitor"))])
def project_documents(
    project_id: str,
    kind: str = Query("carta_consulta"),
    format: str = Query("html"),
):
    if kind not in ("carta_consulta", "definitivo", "apresentacao"):
        raise HTTPException(
            status_code=422,
            detail="kind deve ser 'carta_consulta', 'definitivo' ou 'apresentacao'",
        )
    if format not in ("html", "pdf", "pptx"):
        raise HTTPException(status_code=422, detail="format deve ser 'html', 'pdf' ou 'pptx'")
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    definitivo = kind == "definitivo"
    if kind == "apresentacao":
        if format != "pptx":
            raise HTTPException(status_code=422, detail="apresentacao aceita apenas format 'pptx'")
        content = presentations.generate_presentation_pptx(kpis, inp)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            headers={"Content-Disposition": f'inline; filename="apresentacao_{project_id[:8]}.pptx"',
                     **_guarda_arquivo(row, "apresentacao", "apresentacao.pptx", _PPTX, content, kpis, inp)},
        )
    if format == "pptx":
        raise HTTPException(status_code=422, detail="pptx aceito apenas com kind 'apresentacao'")
    tipo, arquivo = _TIPO_DOCUMENTO[kind]
    if format == "pdf":
        content = documents.render_pdf(kpis, inp, definitivo=definitivo)
        return Response(content=content, media_type="application/pdf", headers=_guarda_arquivo(
            row, tipo, f"{arquivo}.pdf", "application/pdf", content, kpis, inp))
    html_text = (
        documents.render_projeto_definitivo(kpis, inp)
        if definitivo
        else documents.render_carta_consulta(kpis, inp)
    )
    return HTMLResponse(html_text, headers=_guarda_arquivo(
        row, tipo, f"{arquivo}.html", "text/html; charset=utf-8", html_text, kpis, inp))


_NOME_DO_CAMPO = {
    "capacidade_instalada_anual_kg": "produção máxima por ano", "subproduto_nome": "nome do subproduto",
    "preco_venda_subproduto_kg": "preço do subproduto", "coef_materia_prima_por_kg": "matéria-prima por unidade",
    "preco_materia_prima_kg": "preço da matéria-prima", "coef_mat_secundario_por_kg": "material secundário por unidade",
    "preco_mat_secundario_kg": "preço do material secundário", "consumo_energia_cap_plena_kwh": "consumo de energia",
    "tarifa_energia_kwh": "tarifa de energia", "terreno_realizado_rs": "valor do terreno", "obras_civis_m2": "área das obras",
    "obras_civis_total_rs": "valor das obras", "maquinas_equipamentos_total_rs": "valor das máquinas",
    "moveis_utensilios_total_rs": "valor dos móveis", "folha_direta_anual_rs": "folha da produção por ano",
    "folha_indireta_anual_rs": "folha administrativa por ano", "pro_labore_mensal_total_rs": "pró-labore por mês",
}


@app.get("/arquivos/qualidade")
def qualidade_dos_arquivos(_: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Painel interno: contagens dos arquivos gerados. Não identifica projeto nenhum."""
    try:
        p = arquivos.painel()
    except (arquivos.r2.FalhaR2, ValueError, KeyError):
        raise HTTPException(status_code=502, detail="Não foi possível ler o registro dos arquivos agora.")
    for c in p.get("campos_faltantes", []):
        c["nome"] = _NOME_DO_CAMPO.get(c["campo"]) or _short_label(c["campo"])
    return p


def _documentacao_payload(project_id: str, row: dict) -> dict:
    """Checklist de protocolo do projeto: linhas elegíveis, guia prático por
    documento, status persistido, links dos gerados pela plataforma e
    resumo de prontidão do dossiê."""
    kpis = row.get("calculated_kpis") or {}
    mvps = row.get("mvps_inputs") or {}
    status_map = row.get("documentacao_status") or {}
    enquadramento = kpis.get("enquadramento_e_financiadores") or {}

    aplicado = checklist_documental.aplicar_checklist(mvps, enquadramento)
    gerados = {
        "carta_consulta_html": f"/projects/{project_id}/documents?kind=carta_consulta&format=html",
        "carta_consulta_pdf": f"/projects/{project_id}/documents?kind=carta_consulta&format=pdf",
        "projeto_definitivo_html": f"/projects/{project_id}/documents?kind=definitivo&format=html",
        "projeto_definitivo_pdf": f"/projects/{project_id}/documents?kind=definitivo&format=pdf",
        "apresentacao_pptx": f"/projects/{project_id}/documents?kind=apresentacao&format=pptx",
    }

    tot = {"total": 0, "pronto": 0, "em_andamento": 0, "pendente": 0, "dispensado": 0,
           "bloqueantes_total": 0, "bloqueantes_pendentes": 0}
    for bloco in aplicado["checklist"]:
        for doc in bloco["documentos"]:
            registro = status_map.get(doc["doc_id"]) or {}
            guia = doc.get("guia") or {}
            if guia.get("origem") == "plataforma":
                status = "pronto"
                doc["download"] = gerados
            else:
                status = registro.get("status", "pendente")
            doc["status"] = status
            if registro.get("observacao"):
                doc["observacao"] = registro["observacao"]
            if registro.get("updated_at"):
                doc["status_updated_at"] = registro["updated_at"]
            tot["total"] += 1
            tot[status] = tot.get(status, 0) + 1
            if doc.get("bloqueia_protocolo"):
                tot["bloqueantes_total"] += 1
                if status not in ("pronto", "dispensado"):
                    tot["bloqueantes_pendentes"] += 1

    tot["pct_pronto"] = round(100.0 * tot["pronto"] / tot["total"], 1) if tot["total"] else 0.0
    tot["pronto_para_protocolo"] = tot["bloqueantes_pendentes"] == 0
    return {
        "project_id": project_id,
        "linhas_resolvidas": aplicado["linhas_resolvidas"],
        "fases_que_bloqueiam_protocolo": aplicado["fases_que_bloqueiam_protocolo"],
        "documentos_gerados_plataforma": gerados,
        "resumo": tot,
        "checklist": aplicado["checklist"],
    }


@app.get("/projects/{project_id}/documentacao", dependencies=[Depends(auth.require_project("leitor"))])
def project_documentacao(project_id: str) -> dict:
    """Dossiê de protocolo do projeto: o que falta, como obter cada documento
    (canal, custo, prazo, quem preenche), o que a plataforma já gerou e o
    roteiro de despacho por linha de crédito elegível."""
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return _documentacao_payload(project_id, rows[0])


@app.post("/projects/{project_id}/documentacao", dependencies=[Depends(auth.require_project("operador"))])
def project_documentacao_status(project_id: str, body: DocStatusRequest) -> dict:
    """Atualiza o status de um documento do dossiê (pendente → em_andamento
    → pronto | dispensado), persistido em ``documentacao_status``."""
    if body.status not in _DOC_STATUS_VALIDOS:
        raise HTTPException(
            status_code=422,
            detail=f"status inválido '{body.status}'. Use: {sorted(_DOC_STATUS_VALIDOS)}",
        )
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
    status_map = dict(row.get("documentacao_status") or {})
    status_map[body.doc_id] = {
        "status": body.status,
        "observacao": body.observacao,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        client.update("projects", {"id": f"eq.{project_id}"},
                      {"documentacao_status": status_map})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao atualizar o Supabase: {exc}")
    return {"ok": True, "doc_id": body.doc_id, "status": body.status}


# -----------------------------------------------------------------------------
# Gestão de processos de atendimento (equipe de apoio → despacho ao gestor)
# Autenticação: Bearer JWT do Supabase Auth; papéis na tabela 'operadores'
#   leitor: consulta somente os próprios | operador: + movimenta, anexa, anota, edita
#   supervisor: + despacha e remove anexos | admin: gerencia operadores
# -----------------------------------------------------------------------------


def _public_anon_key() -> str:
    """Anon key para a SPA — com guarda: se a env apontar uma chave
    não-anon (ex.: service_role configurada por engano em SUPABASE_KEY),
    o endpoint não a expõe e loga o erro."""
    key = (
        os.environ.get("SUPABASE_ANON_KEY")
        or os.environ.get("SUPABASE_KEY")
        or ""
    ).strip()
    if not key:
        return ""
    # Deny by default (AUD-CONF-01): só expõe o que comprova ser anon.
    if key.startswith("sb_publishable_"):
        return key  # formato novo do Supabase = equivalente da anon key
    try:
        parts = key.split(".")
        if len(parts) != 3:
            raise ValueError("não é JWT de 3 partes")
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        role = json.loads(base64.urlsafe_b64decode(payload)).get("role")
    except Exception:
        logger.error(
            "/config/public: chave Supabase em formato não reconhecido como "
            "anon (JWT role=anon ou sb_publishable_*) — não exposta"
        )
        return ""
    if role != "anon":
        logger.error(
            "/config/public: chave Supabase com role=%r não é anon — não exposta",
            role,
        )
        return ""
    return key


@app.get("/config/public")
def config_public() -> dict:
    """Config pública para a SPA se autenticar no Supabase Auth
    (a anon key é pública por desenho — o RLS faz a guarda real)."""
    return {
        "supabase_url": os.environ.get(
            "SUPABASE_URL", "https://lgtphbbpgqnzduhtyate.supabase.co"),
        "supabase_anon_key": _public_anon_key(),
        "auth_required": True,
        # Public key do Mercado Pago é pública por desenho (SDK do checkout) —
        # o access token nunca sai do servidor.
        "mercadopago_public_key": mercadopago_checkout.get_public_key(),
        "mercadopago_checkout_enabled": mercadopago_checkout.is_configured(),
    }


def _e_gestao(ctx: auth.AuthCtx) -> bool:
    return auth.ROLE_LEVEL.get(ctx.papel, 0) >= auth.ROLE_LEVEL["supervisor"]


def _e_leitor(ctx: auth.AuthCtx) -> bool:
    return ctx.papel == "leitor"


def _processo_visivel_ao_leitor(proc: Optional[dict], ctx: auth.AuthCtx) -> bool:
    """Leitor é somente leitura dos próprios processos (sem fila/terceiros).

    A RLS da migration 022 impõe a mesma regra no banco; esta conferência
    protege também a janela entre deploy da API e aplicação da migration.
    """
    if not _e_leitor(ctx):
        return proc is not None
    if not proc:
        return False
    responsavel = str(proc.get("responsavel") or "").strip().lower()
    identidades = {
        str(ctx.nome or "").strip().lower(),
        str(ctx.operador.get("email") or "").strip().lower(),
        str(ctx.user.get("email") or "").strip().lower(),
    }
    return bool(responsavel) and responsavel in identidades


def _detalhar_processo_visivel(processo_id: str, ctx: auth.AuthCtx) -> Optional[dict]:
    proc = processos.detalhar_processo(ctx.client, processo_id)
    return proc if _processo_visivel_ao_leitor(proc, ctx) else None


@app.post("/processos", status_code=201)
def processo_criar(body: ProcessoCreate,
                   ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Abre um processo de atendimento sobre um projeto avaliado.

    A gestão abre processo sobre qualquer projeto; os demais, só sobre projeto
    a que já têm acesso (#112) — senão, 404. Ele nasce **sem responsável**
    (entra na fila) até alguém executar ``POST /processos/{id}/assumir``.
    A gestão pode já abrir com ``responsavel`` definido.
    """
    if body.responsavel and not _e_gestao(ctx) and body.responsavel != ctx.nome:
        raise HTTPException(
            status_code=403,
            detail="Só a gestão pode abrir processo já atribuído a terceiros.",
        )
    try:
        return processos.criar_processo(
            ctx.client, body.project_id, body.linha_fomento,
            body.orgao_destino, body.responsavel, body.observacoes,
            autor=ctx.nome,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.get("/processos")
def processo_listar(status: Optional[str] = Query(None),
                    responsavel: Optional[str] = Query(None),
                    project_id: Optional[str] = Query(None),
                    visao: Optional[str] = Query(
                        None,
                        description="todas | fila | minhas | minhas_fila"),
                    ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))) -> dict:
    """Lista processos de atendimento.

    Gestão (supervisor/admin) vê tudo por padrão e pode filtrar qualquer
    responsável. Operador vê a fila + os próprios processos
    (``minhas_fila``). Leitor vê somente os próprios (``minhas``), mesmo
    se pedir outra visão — sem fila nem processos de terceiros.
    """
    if _e_gestao(ctx):
        vis = visao or "todas"
    elif _e_leitor(ctx):
        vis = "minhas"
        responsavel = None
    else:
        vis = visao if visao in ("fila", "minhas", "minhas_fila") else "minhas_fila"
        responsavel = None  # filtro por terceiro só vale para a gestão
    try:
        return {"processos": processos.listar_processos(
                    ctx.client, status, responsavel, project_id,
                    visao=vis, operador_nome=ctx.nome),
                "status_labels": processos.STATUS_LABELS,
                "visao": vis}
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar: {exc}")


@app.post("/processos/{processo_id}/assumir")
def processo_assumir(processo_id: str,
                     body: Optional[ProcessoAssumirReq] = None,
                     ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Assume o processo da fila para si (``responsavel`` := usuário logado).

    A gestão pode atribuir a outra pessoa via ``body.responsavel`` e
    reatribuir processo já assumido; demais papéis só assumem processo
    sem dono para si.
    """
    gestao = _e_gestao(ctx)
    quem = (body.responsavel if body else None) or ctx.nome
    if quem != ctx.nome and not gestao:
        raise HTTPException(
            status_code=403,
            detail="Só a gestão pode atribuir processo a outra pessoa.",
        )
    try:
        return processos.assumir(ctx.client, processo_id, quem,
                                 autor=ctx.nome, forcar=gestao)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.post("/processos/{processo_id}/devolver")
def processo_devolver(processo_id: str,
                      body: Optional[ProcessoDevolverReq] = None,
                      ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Devolve o processo à fila (``responsavel`` := NULL).

    O responsável devolve o próprio; a gestão devolve qualquer um.
    """
    gestao = _e_gestao(ctx)
    rows = ctx.client.select("processos", {"id": f"eq.{processo_id}"})
    if not rows:
        raise HTTPException(status_code=404, detail="Processo não encontrado.")
    atual = rows[0].get("responsavel")
    if atual and atual != ctx.nome and not gestao:
        raise HTTPException(
            status_code=403,
            detail="Só o responsável ou a gestão pode devolver o processo à fila.",
        )
    try:
        return processos.devolver_fila(
            ctx.client, processo_id, autor=ctx.nome,
            motivo=(body.motivo if body else None))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.post("/processos/{processo_id}/andamentos", status_code=201)
def processo_andamento(processo_id: str, body: ProcessoAndamentoReq,
                       ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Registra andamento externo do protocolo (retorno do gestor, exigência,
    complementação, deferimento) na timeline do processo. ``doc_ids_reabrir``
    reabre itens do checklist marcados como prontos (loop da exigência)."""
    try:
        rows = ctx.client.select("processos", {"id": f"eq.{processo_id}"})
        if not rows:
            raise HTTPException(status_code=404, detail="Processo não encontrado.")
        project_id = rows[0].get("project_id")
        processos.registrar_andamento(
            ctx.client, processo_id, body.descricao, autor=ctx.nome,
            metadata={"fonte": body.fonte, "protocolo": body.protocolo,
                      "doc_ids_reabrir": body.doc_ids_reabrir})
        reabertos = [
            d for d in body.doc_ids_reabrir
            if processos.reabrir_doc_exigencia(
                ctx.client, project_id, d, body.descricao,
                autor=ctx.nome, processo_id=processo_id)
        ]
        return {"ok": True, "docs_reabertos": reabertos}
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.post("/processos/{processo_id}/interpretar-andamento")
def processo_interpretar_andamento(
    processo_id: str, body: ProcessoInterpretarReq,
    ctx: auth.AuthCtx = Depends(auth.require_role("operador")),
) -> dict:
    """IA classifica o retorno do gestor: tipo (exigência/deferimento/...),
    protocolo, prazo, itens exigidos e doc_ids do checklist relacionados —
    pré-preenche o formulário de andamento e sugere docs a reabrir."""
    try:
        proc = _detalhar_processo_visivel(processo_id, ctx)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar: {exc}")
    if proc is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado.")
    docs = anexo_analise._docs_do_projeto(proc.get("projeto") or {})
    interpretacao = ai_flows.interpretar_retorno_gestor(body.texto, docs)
    return {
        "interpretacao": interpretacao,
        "ai_status": dict(ai_flows.LLM_STATUS),
    }


@app.get("/processos/{processo_id}")
def processo_detalhe(processo_id: str,
                     ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))) -> dict:
    """Detalhe: projeto vinculado, anexos, histórico de movimentações e
    próximos status permitidos."""
    try:
        proc = _detalhar_processo_visivel(processo_id, ctx)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar: {exc}")
    if proc is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado.")
    proc["seu_papel"] = ctx.papel
    proc["prontidao"] = _processo_prontidao(proc)
    return proc


@app.get("/processos/{processo_id}/memorial")
def processo_memorial(processo_id: str, kind: str = "carta_consulta",
                      ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))) -> dict:
    """Fatia E — memorial contextual: narrativa bancária (tokens NODE/KPI)
    + seção de tramitação do dossiê (tokens REF resolvidos das evidências
    reais: anexos verificados, protocolo, andamentos)."""
    if kind not in ("carta_consulta", "definitivo"):
        raise HTTPException(422, "kind deve ser 'carta_consulta' ou 'definitivo'")
    try:
        proc = _detalhar_processo_visivel(processo_id, ctx)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar: {exc}")
    if proc is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado.")
    proj = proc.get("projeto") or {}
    inputs = proj.get("mvps_inputs") or {}
    try:
        inp = _parse_inputs(inputs, armazenado=True)
        # O resultado salvo, como no PDF e na planilha do mesmo processo; só recalcula se não houver.
        result = proj.get("calculated_kpis") or FinancialViabilityDAG(inp).evaluate()
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    bundle = ai_flows.compose_narrative_tokens(kind=kind, com_processo=True)
    bundle = ai_flows.polish_narrative_llm(bundle) or bundle
    rendered = ai_flows.render_narrative(
        bundle, result, dataclasses.asdict(inp),
        ref_map=ai_flows.ref_map_processo(proc), regime=regimes.declaracao(result, inp),
    )
    return {
        "processo_id": processo_id,
        "engine": bundle.engine,
        "kind": kind,
        "secoes_tokens": [s.model_dump() for s in bundle.secoes],
        "leaks": bundle.leaks,
        **rendered,
    }


def _processo_prontidao(proc: dict) -> dict:
    """Verificar → anexar → despachar: cruza o checklist do projeto com os
    anexos vinculados por doc_id e resume a aptidão do processo ao despacho."""
    proj = proc.get("projeto") or {}
    vazio = {"resumo": None, "docs_com_anexo": 0,
             "bloqueantes_sem_anexo": [], "anexos_suspeitos": [],
             "pode_despachar": False}
    if not proj:
        return vazio
    resumo = _documentacao_payload(proj["id"], proj).get("resumo") or {}
    docs_anexados = {a.get("doc_id") for a in proc.get("anexos") or []
                     if a.get("doc_id")}
    suspeitos = [a["id"] for a in proc.get("anexos") or []
                 if (a.get("analise") or {}).get("inconsistencias")]
    status_map = proj.get("documentacao_status") or {}
    aplicado = checklist_documental.aplicar_checklist(
        proj.get("mvps_inputs") or {},
        (proj.get("calculated_kpis") or {}).get("enquadramento_e_financiadores") or {})
    sem_anexo = []
    for bloco in aplicado["checklist"]:
        for doc in bloco["documentos"]:
            if not doc.get("bloqueia_protocolo"):
                continue
            registro = status_map.get(doc["doc_id"]) or {}
            status = "pronto" if (doc.get("guia") or {}).get("origem") == "plataforma" \
                else registro.get("status", "pendente")
            if status not in ("pronto", "dispensado") \
                    and doc["doc_id"] not in docs_anexados:
                sem_anexo.append(doc["doc_id"])
    return {
        "resumo": resumo,
        "docs_com_anexo": len(docs_anexados),
        "bloqueantes_sem_anexo": sem_anexo,
        "anexos_suspeitos": suspeitos,
        "pode_despachar": resumo.get("pronto_para_protocolo", False)
            and not suspeitos,
        "proxima_acao": _proxima_acao(proc, sem_anexo, suspeitos),
    }


def _proxima_acao(proc: dict, sem_anexo: list, suspeitos: list) -> dict:
    """Fatia D — próxima melhor ação do operador (regra determinística, sem LLM)."""
    if not proc.get("responsavel"):
        return {"acao": "assumir",
                "texto": "Processo na fila — assuma para iniciar o atendimento."}
    if suspeitos:
        return {"acao": "revisar_anexos",
                "texto": f"Revise {len(suspeitos)} anexo(s) com inconsistência "
                         "apontada pela IA antes de seguir."}
    if sem_anexo:
        primeiro = sem_anexo[0].split(":")[-1].replace("_", " ")
        extra = f" (+{len(sem_anexo) - 1} outros)" if len(sem_anexo) > 1 else ""
        return {"acao": "cobrar_documentos",
                "texto": f"Cobrar do proponente: {primeiro}{extra}.",
                "docs": sem_anexo}
    status = proc.get("status")
    if status == "pronto_despacho":
        return {"acao": "despachar",
                "texto": "Dossiê pronto — gere o ZIP e registre o despacho."}
    if status == "despachado":
        return {"acao": "acompanhar",
                "texto": "Aguardando retorno do gestor — registre andamentos."}
    if status == "devolvido":
        return {"acao": "cobrar_documentos",
                "texto": "Devolvido pelo gestor — trate as exigências e reenvie."}
    return {"acao": "avancar",
            "texto": "Avance o status conforme a montagem do dossiê."}


@app.patch("/processos/{processo_id}")
def processo_editar(processo_id: str, body: ProcessoUpdateReq,
                    ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Edita dados do processo (responsável, destino, prioridade, obs.)."""
    patch = body.model_dump(exclude_none=True)
    if patch.get("responsavel") and patch["responsavel"] != ctx.nome \
            and not _e_gestao(ctx):
        raise HTTPException(
            status_code=403,
            detail="Atribuir a terceiros é exclusivo da gestão — use /assumir.",
        )
    try:
        return processos.atualizar_processo(
            ctx.client, processo_id, patch, ctx.nome)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.post("/processos/{processo_id}/status")
def processo_status(processo_id: str, body: ProcessoStatusReq,
                    ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Transição de status da máquina de atendimento (registra movimentação)."""
    try:
        return processos.mudar_status(ctx.client, processo_id, body.status,
                                      body.autor or ctx.nome, body.descricao)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.post("/processos/{processo_id}/notas", status_code=201)
def processo_nota(processo_id: str, body: ProcessoNotaReq,
                  ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Registra uma movimentação de anotação na timeline do processo."""
    try:
        rows = ctx.client.select("processos", {"id": f"eq.{processo_id}"})
        if not rows:
            raise HTTPException(status_code=404, detail="Processo não encontrado.")
        processos.registrar_nota(ctx.client, processo_id, body.texto,
                                 body.autor or ctx.nome)
        return {"ok": True}
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")


@app.post("/processos/{processo_id}/anexos", status_code=201)
async def processo_anexo(
    processo_id: str,
    arquivo: UploadFile = File(...),
    doc_id: Optional[str] = Form(None),
    uploaded_by: Optional[str] = Form(None),
    analisar: bool = Form(False),
    ctx: auth.AuthCtx = Depends(auth.require_role("operador")),
) -> dict:
    """Upload de documento obrigatório/anexo ao processo (bucket privado).
    ``analisar=true`` dispara leitura documental da IA (classificação contra
    o checklist + campos + inconsistências) logo após o upload."""
    conteudo = await arquivo.read()
    if not conteudo:
        raise HTTPException(status_code=422, detail="Arquivo vazio.")
    try:
        anexo = processos.upload_anexo(
            ctx.client, processo_id, arquivo.filename or "arquivo",
            conteudo, arquivo.content_type or "application/octet-stream",
            doc_id, uploaded_by or ctx.nome, token=ctx.token,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha no storage/persistência: {exc}")
    if analisar:
        try:
            # LLM sync em threadpool — não bloqueia o event loop (M98).
            anexo["analise"] = await run_in_threadpool(
                anexo_analise.analisar_anexo,
                ctx.client, processo_id, anexo["id"],
                ctx.nome, ctx.token)
        except Exception:
            anexo["analise"] = None  # análise nunca derruba o upload
    return anexo


@app.post("/processos/{processo_id}/anexos/{anexo_id}/analisar")
def processo_anexo_analisar(processo_id: str, anexo_id: str,
                            ctx: auth.AuthCtx = Depends(auth.require_role("operador"))) -> dict:
    """Lê o anexo com IA: classifica contra o checklist do projeto, extrai
    campos (CNPJ, emissão, validade) e sinaliza inconsistências. Auto-vincula
    o doc_id quando confiança ≥ limiar e zero inconsistências."""
    try:
        return anexo_analise.analisar_anexo(
            ctx.client, processo_id, anexo_id,
            autor=ctx.nome, token=ctx.token)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha na análise: {exc}")


@app.post("/processos/{processo_id}/analisar-lote")
def processo_anexos_analisar_lote(
    processo_id: str,
    forcar: bool = Query(False),
    ctx: auth.AuthCtx = Depends(auth.require_role("operador")),
) -> dict:
    """Analisa em paralelo todos os anexos ainda não analisados do processo
    (ou todos quando `?forcar=true`) via Roteador Frontier (`vision`/`extraction`)."""
    try:
        return anexo_analise.analisar_lote_anexos(
            ctx.client, processo_id, autor=ctx.nome, token=ctx.token, forcar=forcar
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha na análise em lote: {exc}")


@app.get("/processos/{processo_id}/anexos/{anexo_id}")
def processo_anexo_download(processo_id: str, anexo_id: str,
                            ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))):
    """Download de um anexo do processo (sessão autenticada)."""
    rows = ctx.client.select("processo_anexos", {"id": f"eq.{anexo_id}",
                                                 "processo_id": f"eq.{processo_id}"})
    if not rows:
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")
    proc_rows = ctx.client.select("processos", {"id": f"eq.{processo_id}"})
    if not proc_rows or not _processo_visivel_ao_leitor(proc_rows[0], ctx):
        raise HTTPException(status_code=404, detail="Anexo não encontrado.")
    anexo = rows[0]
    try:
        dados = processos.download_anexo(anexo, token=ctx.token)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha no storage: {exc}")
    return Response(
        content=dados,
        media_type=anexo.get("mime") or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{anexo["nome_arquivo"]}"'},
    )


@app.delete("/processos/{processo_id}/anexos/{anexo_id}")
def processo_anexo_remover(processo_id: str, anexo_id: str,
                           motivo: Optional[str] = Query(None),
                           ctx: auth.AuthCtx = Depends(auth.require_role("supervisor"))) -> dict:
    """Remove um anexo (supervisor+). O motivo fica registrado na timeline."""
    try:
        processos.remover_anexo(ctx.client, processo_id, anexo_id,
                                motivo or "", ctx.nome, token=ctx.token)
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha no storage/persistência: {exc}")


@app.get("/processos/{processo_id}/zip")
def processo_zip(processo_id: str,
                 ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))):
    """ZIP de despacho: anexos + documentos gerados (Carta/Definitivo PDF)
    + manifesto com histórico de movimentações."""
    proc = _detalhar_processo_visivel(processo_id, ctx)
    if proc is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado.")
    gerados: dict = {}
    proj = proc.get("projeto") or {}
    kpis = proj.get("calculated_kpis") or {}
    try:
        inp = _hydrate_stored_inputs(proj.get("mvps_inputs"))
        gerados["carta_consulta.pdf"] = documents.render_pdf(kpis, inp, definitivo=False)
        gerados["projeto_definitivo.pdf"] = documents.render_pdf(kpis, inp, definitivo=True)
    except Exception:
        pass
    try:
        gerados["workbook_bancario.xlsx"] = export_xlsx.generate_viability_xlsx(
            kpis, inp).getvalue()
        gerados["deck_executivo.pptx"] = presentations.generate_presentation_pptx(kpis, inp)
        # Dossiê nunca perde o artefato: com pendência cadastral o payload
        # embutido sai marcado (validacao_cadastral.apto_protocolo=false).
        gerados["efno_payload.json"] = json.dumps(
            documents.generate_efno_payload(kpis, inp, confirmar_pendencia_cnpj=True),
            ensure_ascii=False, indent=2).encode("utf-8")
        gerados["despacho_agencia_competente.md"] = (
            despacho_agencia.build_agency_dispatch_package(
                kpis, inp, proc=proc, project_id=proj.get("id")
            )["minuta_despacho_agencia_md"].encode("utf-8"))
    except Exception:
        pass
    # O dossiê leva anexos do proponente, que não vão para o bucket: só o que a plataforma gerou.
    for nome, tipo, mime in (("carta_consulta.pdf", "carta-consulta", "application/pdf"),
                             ("projeto_definitivo.pdf", "projeto-definitivo", "application/pdf"),
                             ("workbook_bancario.xlsx", "planilha", _XLSX), ("deck_executivo.pptx", "apresentacao", _PPTX)):
        if nome in gerados:
            _guarda_arquivo(proj, tipo, {"projeto_definitivo.pdf": "memorial.pdf"}.get(nome, nome.replace("_", "-")),
                            mime, gerados[nome], kpis, inp)
    try:
        blob = processos.gerar_zip_despacho(ctx.client, processo_id, gerados,
                                            token=ctx.token)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=blob, media_type="application/zip",
        headers={"Content-Disposition":
                 f'attachment; filename="dossie_{proc["numero"]}.zip"'},
    )


@app.post("/processos/{processo_id}/despachar")
def processo_despachar(processo_id: str, body: ProcessoDespachoReq,
                       ctx: auth.AuthCtx = Depends(auth.require_role("supervisor"))) -> dict:
    """Registra o despacho do dossiê ao gestor — ação de supervisor."""
    try:
        updated = processos.despachar(ctx.client, processo_id, body.orgao_destino,
                                      body.forma, body.protocolo,
                                      body.autor or ctx.nome, body.observacao)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir: {exc}")
    detalhe = processos.detalhar_processo(ctx.client, processo_id)
    prontidao = _processo_prontidao(detalhe or {})
    pend = (prontidao.get("resumo") or {}).get("bloqueantes_pendentes", 0)
    if pend:
        updated["aviso_pendencias"] = (
            f"Dossiê despachado com {pend} documento(s) bloqueante(s) pendente(s)."
        )
    return updated


@app.get("/documentos/checklist")
def documentos_checklist(linha: Optional[str] = Query(None)) -> dict:
    """Checklist documental obrigatório para protocolo, por linha de crédito.

    ``linha`` aceita as chaves ``fno_basa``, ``fco``, ``fne``, ``bndes``,
    ``pronampe`` e ``finep_inovacred``; sem o parâmetro, retorna todas.
    Cada documento é anotado com ``bloqueia_protocolo`` quando sua ausência
    impede o registro da proposta (fases de cadastro e projeto).
    """
    if linha:
        chave = linha.strip().lower()
        if chave not in checklist_documental.CHECKLIST_DOCUMENTAL:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Linha '{linha}' desconhecida. Disponíveis: "
                    f"{sorted(checklist_documental.CHECKLIST_DOCUMENTAL)}"
                ),
            )
        return checklist_documental.checklist_linha(chave)
    return {
        "linhas_disponiveis": sorted(checklist_documental.CHECKLIST_DOCUMENTAL),
        "fases_que_bloqueiam_protocolo": list(
            checklist_documental.FASES_QUE_BLOQUEIAM_PROTOCOLO
        ),
        "checklist": [
            checklist_documental.checklist_linha(chave)
            for chave in sorted(checklist_documental.CHECKLIST_DOCUMENTAL)
        ],
    }


# Consulta de CNPJ: rota pública que leva o CNPJ a um serviço externo. Limite por
# IP no mesmo mecanismo de /ai/* (20/h), mais baixo porque cada chamada revela o
# cadastro de uma empresa — conferir a própria não passa de poucas consultas.
_ENRICH_RATE_IP: Dict[str, List[float]] = {}
_ENRICH_RATE_LIMIT = 10
_ENRICH_RATE_WINDOW_S = 60 * 60

# Faixas públicas da borda Cloudflare (https://www.cloudflare.com/ips/).
_CLOUDFLARE_REDES = tuple(ipaddress.ip_network(r) for r in (
    "173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22",
    "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
    "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13",
    "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22", "2400:cb00::/32",
    "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32",
    "2a06:98c0::/29", "2c0f:f248::/32",
))


def _ip_do_cliente(request: Request) -> str:
    """IP de quem chamou, atrás de Cloudflare → Traefik → uvicorn.

    ``request.client.host`` em produção é o proxy: usá-lo como chave poria todos
    os visitantes no mesmo limite. Cabeçalho só vale quando quem o repassa é
    confiável: ``X-Real-Ip`` se a conexão vem da rede interna, e
    ``CF-Connecting-IP`` se esse IP é da Cloudflare. Sem isso, trocar o
    cabeçalho burlaria o limite.
    """
    def _ip(valor: Optional[str]):
        try:
            return ipaddress.ip_address((valor or "").strip())
        except ValueError:
            return None

    host = request.client.host if request.client else ""
    ip = _ip(host)
    if ip is None:
        return host
    if ip.is_private:
        ip = _ip(request.headers.get("x-real-ip")) or ip
    if any(ip in rede for rede in _CLOUDFLARE_REDES):
        ip = _ip(request.headers.get("cf-connecting-ip")) or ip
    if ip.version == 6:  # um assinante recebe um /64 inteiro
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


@app.get("/projects/enrich/config")
def projects_enrich_config() -> dict:
    """Diz à tela se a consulta externa está ligada."""
    return {"consulta_externa": enrich.consulta_externa_ativa()}


@app.post("/projects/enrich")
def projects_enrich(body: EnrichRequest, request: Request) -> dict:
    """Dados públicos de um CNPJ, para conferência — a tela só chama por clique."""
    doc = documento_fiscal.normalizar(body.cnpj_ou_cpf)
    if len(doc) == 11 and doc.isdigit():
        raise HTTPException(status_code=422, detail="CPF não suportado; informe os dados manualmente.")
    if len(doc) != 14:
        raise HTTPException(status_code=422, detail="CNPJ incompleto — são 14 caracteres.")
    if not documento_fiscal.cnpj_valido(doc):
        raise HTTPException(status_code=422, detail="CNPJ inválido — confira os dígitos verificadores.")
    if doc == documents.CNPJ_PLACEHOLDER_MODELO:
        raise HTTPException(status_code=422, detail="Este é o CNPJ de exemplo do modelo — informe o da sua empresa.")
    if not enrich.consulta_externa_ativa():
        raise HTTPException(status_code=503, detail="A consulta de dados públicos está desligada. Preencha os dados manualmente.")
    if not doc.isdigit():
        raise HTTPException(status_code=422, detail=(
            "CNPJ válido, mas a consulta de dados públicos ainda não atende CNPJ com letras. "
            "Preencha os dados manualmente."))
    if not _rate_hit(_ENRICH_RATE_IP, _ip_do_cliente(request), _ENRICH_RATE_LIMIT, _ENRICH_RATE_WINDOW_S):
        raise HTTPException(status_code=429, detail=(
            "Muitas consultas de CNPJ na última hora. Tente mais tarde ou preencha os dados manualmente."))
    try:
        result = enrich.enrich_from_cnpj(doc)
    except (httpx.HTTPError, ValueError) as exc:
        # Sem str(exc): a mensagem do httpx traz a URL com o CNPJ.
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        logger.warning("consulta de CNPJ falhou — %s status=%s", type(exc).__name__, status)
        if status == 404:
            raise HTTPException(status_code=404, detail=(
                "CNPJ não encontrado na consulta de dados públicos. Empresa recente pode demorar "
                "a aparecer — preencha os dados manualmente.")) from None
        raise HTTPException(status_code=502, detail=(
            "Não foi possível consultar os dados públicos agora. Preencha os dados manualmente "
            "ou tente mais tarde.")) from None
    if body.setor_override:
        result["resolved"]["setor"] = body.setor_override.strip().upper()
    return result


def _format_missing_questions(
    missing: List[Dict[str, str]], project_id: Optional[str] = None
) -> str:
    lines = ["Desenvolve TO - dados pendentes para analise do projeto:"]
    for i, item in enumerate(missing, 1):
        lines.append(f"{i}. {item.get('pergunta_ao_usuario') or item.get('node_id', '')}")
    if project_id:
        # Referência completa: ao responder CITANDO a mensagem, o n8n extrai o
        # UUID do contextInfo.quotedMessage e roteia a resposta ao projeto.
        lines.append(f"Ref.: {project_id}")
    return "\n".join(lines)


# Chaves de controle do endpoint /projects/missing-inputs que NÃO fazem parte
# do snapshot de inputs MVPS (roteamento, notificação e persistência).
_MISSING_INPUTS_CONTROL_KEYS = {
    "inputs",
    "phone",
    "nome",
    "origem",
    "project_id",
    "persist",
}


def _extract_inputs_snapshot(body: Dict[str, Any]) -> Dict[str, Any]:
    """Extrai o snapshot de inputs MVPS do corpo da requisição.

    Aceita o formato plano (campos MVPS + chaves de controle no mesmo nível)
    e o formato aninhado ``{"inputs": {...}, "phone": ..., "project_id": ...}``.
    """
    snapshot = {
        key: value
        for key, value in body.items()
        if key not in _MISSING_INPUTS_CONTROL_KEYS
    }
    nested = body.get("inputs")
    if isinstance(nested, dict):
        snapshot.update(nested)
    return snapshot


def _collection_meta(body: Dict[str, Any]) -> Dict[str, Any]:
    """Metadados da sessão de coleta WhatsApp (permite roteamento por telefone)."""
    meta: Dict[str, Any] = {
        "origem": body.get("origem") or "missing-inputs",
        "coleta_iniciada_em": datetime.now(timezone.utc).isoformat(),
    }
    if body.get("phone"):
        meta["phone"] = body["phone"]
    return meta


def _persist_missing_inputs_project(
    inputs: Dict[str, Any],
    missing: List[Dict[str, str]],
    body: Dict[str, Any],
) -> Optional[str]:
    """Persiste um projeto-stub (coleta em andamento) e retorna o ``id`` gerado."""
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    mvps = dict(inputs)
    coletadas = dict(mvps.get(_COLETA_RAW_KEY) or {})
    coletadas["_meta"] = {**_collection_meta(body), **dict(coletadas.get("_meta") or {})}
    mvps[_COLETA_RAW_KEY] = coletadas
    row: Dict[str, Any] = {
        "razao_social": inputs.get("razao_social") or body.get("nome") or "A definir",
        "municipio": inputs.get("municipio") or "A definir",
        "uf": str(inputs.get("uf") or "TO")[:2].upper(),
        "setor": inputs.get("setor") or "A definir",
        "mvps_inputs": mvps,
        "missing_human_nodes": missing,
        "status": "COLLECTING_INPUTS" if missing else "INPUTS_COMPLETE",
    }
    if inputs.get("cnpj_ou_cpf"):
        row["cnpj_cpf"] = inputs["cnpj_ou_cpf"]
    if inputs.get("vetor_tocantins_2045_code"):
        row["vetor_tocantins_2045_code"] = inputs["vetor_tocantins_2045_code"]
    try:
        rows, _dropped = _insert_project_row(client, row)
    except httpx.HTTPError as exc:
        raise _supabase_persist_error(exc)
    return rows[0].get("id") if rows else None


def _attach_collection_context(
    project_id: str,
    missing: List[Dict[str, str]],
    body: Dict[str, Any],
) -> None:
    """Best-effort: registra no projeto já persistido o contexto da coleta
    (telefone WhatsApp + nós-raiz pendentes), viabilizando o roteamento da
    resposta inbound pelo n8n sem estado local."""
    try:
        client = db.get_client()
        if client is None:
            return
        rows = client.select("projects", {"id": f"eq.{project_id}"})
        if not rows:
            return
        stored = rows[0].get("mvps_inputs")
        merged = dict(stored) if isinstance(stored, dict) else {}
        coletadas = dict(merged.get(_COLETA_RAW_KEY) or {})
        meta = dict(coletadas.get("_meta") or {})
        meta.update(_collection_meta(body))
        coletadas["_meta"] = meta
        merged[_COLETA_RAW_KEY] = coletadas
        client.update(
            "projects",
            {"id": f"eq.{project_id}"},
            {"mvps_inputs": merged, "missing_human_nodes": missing},
        )
    except Exception:
        pass


# --- Rate limit do envio WhatsApp (anti-spam) -------------------------------
# O endpoint é público e dispara mensagens WhatsApp reais para o `phone`
# informado — sem limite, qualquer cliente poderia spamar números arbitrários.
# Janela deslizante em memória (reseta no deploy): 3 envios/telefone/24h e
# 30 envios/IP/hora (cobre rotação de telefones pelo mesmo cliente).
_NOTIFY_RATE_PHONE: Dict[str, List[float]] = {}
_NOTIFY_RATE_IP: Dict[str, List[float]] = {}
_NOTIFY_PHONE_LIMIT = 3
_NOTIFY_PHONE_WINDOW_S = 24 * 60 * 60
_NOTIFY_IP_LIMIT = 30
_NOTIFY_IP_WINDOW_S = 60 * 60
_NOTIFY_RATE_MAX_KEYS = 10_000


def _rate_hit(table: Dict[str, List[float]], key: str, limit: int, window: float) -> bool:
    now = time.monotonic()
    hits = [t for t in table.get(key, []) if now - t < window]
    if len(hits) >= limit:
        table[key] = hits
        return False
    hits.append(now)
    table[key] = hits
    if len(table) > _NOTIFY_RATE_MAX_KEYS:
        for k in [k for k, v in table.items() if not v or now - v[-1] > window]:
            del table[k]
        if len(table) > _NOTIFY_RATE_MAX_KEYS:
            table.clear()
    return True


def _notify_rate_ok(phone: str, client_ip: str) -> bool:
    """True se o envio WhatsApp pode prosseguir.

    Sem telefone no corpo não há alvo de mensagem (o webhook n8n ainda é
    chamado, mas nada é enviado) — o limite só se aplica a chamadas com
    ``phone`` real, para não afetar o uso legítimo da Trilha.
    """
    digits = re.sub(r"\D", "", phone or "")
    if not digits:
        return True
    if not _rate_hit(
        _NOTIFY_RATE_PHONE, digits, _NOTIFY_PHONE_LIMIT, _NOTIFY_PHONE_WINDOW_S
    ):
        return False
    if client_ip and not _rate_hit(
        _NOTIFY_RATE_IP, client_ip, _NOTIFY_IP_LIMIT, _NOTIFY_IP_WINDOW_S
    ):
        return False
    return True


def _notify_missing_inputs(
    missing: List[Dict[str, str]],
    body: Dict[str, Any],
    project_id: Optional[str] = None,
    inputs: Optional[Dict[str, Any]] = None,
    collection: Optional[Dict[str, Any]] = None,
) -> bool:
    """Dispara notificações best-effort (n8n webhook e/ou Evolution WhatsApp).

    O payload carrega ``project_id`` e ``inputs`` (snapshot original) para que o
    fluxo n8n propague a chave de roteamento até o callback inbound
    ``POST /whatsapp/collect/inbound`` (ou o legado
    ``POST /projects/collect-response``). Quando há sessão de coleta aberta
    (``collection``), o payload inclui ``collection.mensagens`` — as
    perguntas já consolidadas em blocos de 3–5 — e o ``session_id``.
    """
    notified = False
    mensagens = (collection or {}).get("mensagens") or []
    payload = {
        "missing": missing,
        "phone": body.get("phone"),
        "nome": body.get("nome"),
        "origem": body.get("origem") or "desenvolveto-api",
        "project_id": project_id,
        "inputs": inputs if inputs is not None else _extract_inputs_snapshot(body),
        "callback_path": "/whatsapp/collect/inbound",
        "collection": collection,
    }
    webhook = os.environ.get("N8N_MISSING_INPUTS_WEBHOOK", "").strip()
    if webhook:
        headers = {}
        webhook_auth = os.environ.get("N8N_WEBHOOK_AUTH_VALUE", "").strip()
        if webhook_auth:
            headers["X-DTO-Webhook-Auth"] = webhook_auth
        try:
            httpx.post(webhook, json=payload, headers=headers, timeout=5)
            notified = True
        except Exception:
            pass
    evo_url = os.environ.get("EVOLUTION_API_URL", "").strip()
    evo_key = os.environ.get("EVOLUTION_API_KEY", "").strip()
    evo_inst = os.environ.get("EVOLUTION_INSTANCE", "").strip()
    phone = body.get("phone")
    if evo_url and evo_key and evo_inst and phone:
        # Sessão aberta → mensagens já consolidadas por bloco; legado →
        # texto único com todas as pendências (comportamento pré-FILA-WA-01).
        textos = mensagens or [
            _format_missing_questions(missing, project_id=project_id)
        ]
        try:
            for texto in textos:
                httpx.post(
                    f"{evo_url.rstrip('/')}/message/sendText/{evo_inst}",
                    headers={
                        "apikey": evo_key,
                        "Authorization": f"Bearer {evo_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "number": phone,
                        "text": texto,
                        "metadata": {
                            "project_id": project_id,
                            "session_id": (collection or {}).get("session_id"),
                            "origem": "desenvolveto-api",
                            "callback_path": "/whatsapp/collect/inbound",
                        },
                    },
                    timeout=5,
                )
            notified = True
        except Exception:
            pass
    return notified


async def _operador_se_grava(
    request: Request, authorization: Optional[str] = Header(None),
) -> None:
    """Sem ``project_id`` nem ``persist`` a rota só pergunta e segue aberta
    para a Trilha. Quando grava em projeto, vale a regra das outras escritas:
    sessão de operador e, em projeto existente, posse dele."""
    body = await request.json()
    if not isinstance(body, dict) or not (body.get("project_id") or body.get("persist")):
        return
    ctx = await auth.require_role("operador")(authorization)
    if body.get("project_id"):
        auth.conferir_posse(str(body["project_id"]), ctx)


@app.post("/projects/missing-inputs", dependencies=[Depends(_operador_se_grava)])
def projects_missing_inputs(body: Dict[str, Any], request: Request) -> dict:
    """OUTBOUND do fluxo human-in-the-loop.

    Retorna os nós-raiz pendentes + ``project_id`` (quando o projeto está
    persistido via ``project_id`` no corpo ou ``persist: true``) + ``inputs``
    (snapshot original) para que a resposta do produtor seja roteada de volta
    a ``POST /projects/collect-response``. Gravar em projeto (``project_id`` ou
    ``persist``) exige sessão de operador (``_operador_se_grava``).

    O envio WhatsApp passa por rate limit em memória (ver ``_notify_rate_ok``);
    quando limitado, ``notified`` é ``False`` e ``notify_rate_limited`` vem
    ``True`` — o restante da resposta segue funcional.
    """
    inputs_snapshot = _extract_inputs_snapshot(body)
    missing = detect_missing_human_inputs(inputs_snapshot)
    project_id = body.get("project_id")
    if project_id:
        _attach_collection_context(project_id, missing, body)
    elif body.get("persist"):
        project_id = _persist_missing_inputs_project(inputs_snapshot, missing, body)
    # FILA-WA-01: sessão de coleta persistida (janela 24h + TTL + blocos 3–5).
    # Best-effort — indisponibilidade do store não impede o envio legado.
    collection = (
        _wa_open_session(project_id, body, missing) if project_id else None
    )
    client_ip = request.client.host if request.client else ""
    rate_ok = _notify_rate_ok(str(body.get("phone") or ""), client_ip)
    if not rate_ok:
        logger.warning(
            "notify WhatsApp rate-limited — ip=%s phone=%s",
            client_ip, re.sub(r"\D", "", str(body.get("phone") or ""))[-4:].rjust(4, "*"),
        )
    notified = rate_ok and _notify_missing_inputs(
        missing, body, project_id=project_id, inputs=inputs_snapshot,
        collection=collection,
    )
    if notified:
        logger.info("notify WhatsApp disparado — project_id=%s", project_id)
    return {
        "missing": missing,
        "complete": not missing,
        "project_id": project_id,
        "inputs": inputs_snapshot,
        "template_defaults": detect_template_default_inheritance(inputs_snapshot),
        "collection": collection,
        "notified": notified,
        "notify_rate_limited": not rate_ok,
    }


# ---------------------------------------------------------------------------
# FASE 1 IA GENERATIVA — scaffold determinístico (Genkit-ready)
# ---------------------------------------------------------------------------


class VoiceExtractRequest(BaseModel):
    transcript: str = ""


class NarrativePreviewRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    kind: str = "carta_consulta"


class NextQuestionRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)


@app.post("/ai/next-question")
def ai_next_question(body: NextQuestionRequest) -> dict:
    """Fatia B — intake contínuo: dado o estado parcial dos inputs, devolve a
    PRÓXIMA pergunta mais valiosa (uma por vez), transformando a coleta em
    conversa. Determinístico — reusa ``detect_missing_human_inputs``."""
    missing = detect_missing_human_inputs(body.inputs or {})
    total = 7
    respondidos = total - len(missing)
    if not missing:
        return {
            "done": True,
            "progresso": f"{total}/{total}",
            "pergunta": None,
            "mensagem": "Todos os dados essenciais foram informados — "
                        "pode avaliar o projeto.",
            "engine": "regra",
        }
    nxt = missing[0]
    return {
        "done": False,
        "progresso": f"{respondidos}/{total}",
        "proximo_no": nxt["node_id"],
        "pergunta": nxt["pergunta_ao_usuario"],
        "faltantes": [m["node_id"] for m in missing],
        "engine": "regra",
    }


def _voice_extraction_payload(transcript: str) -> dict:
    """Pipeline compartilhado dos endpoints de voz: LLM → mock determinístico →
    inputs_parciais / missing_human_nodes / template_defaults."""
    extraction = ai_flows.extract_with_llm(transcript) \
        or ai_flows.extract_mvps_from_transcript(transcript)
    inputs_parciais = {
        n.node_key: n.extracted_value for n in extraction.extracted_nodes
    }
    return {
        "extraction": extraction.model_dump(),
        "ai_status": dict(ai_flows.LLM_STATUS),
        "inputs_parciais": inputs_parciais,
        "missing_human_nodes": detect_missing_human_inputs(inputs_parciais),
        "template_defaults": detect_template_default_inheritance(inputs_parciais),
    }


@app.post("/ai/voice-extract")
def ai_voice_extract(body: VoiceExtractRequest) -> dict:
    """Scaffold do ``voiceToMvpsFlow``: transcrição → nós-raiz MVPS tipados.

    Opera em modo ``mock_deterministic`` até a conexão do backend Genkit
    (Cloud Speech-to-Text v2 + Gemini structured output). Nunca calcula:
    apenas estrutura campos e marca defaults contaminados do caso-base.
    """
    return _voice_extraction_payload(body.transcript)


_AUDIO_MAX_BYTES = 10 * 1024 * 1024
# Content-Length do envelope: base64 infla ~4/3 e multipart adiciona boundary;
# acima disso o áudio decodificado certamente excede o limite → 413 antecipado.
_AUDIO_MAX_ENVELOPE_BYTES = _AUDIO_MAX_BYTES * 3 // 2 + 1024 * 1024


@app.post("/ai/voice-extract-audio")
async def ai_voice_extract_audio(request: Request) -> dict:
    """STT server-side: áudio (multipart ``file`` ou JSON ``audio_base64``) →
    transcrição via modelo omni → mesmo pipeline do ``/ai/voice-extract``.

    Pensado para produtores sem Web Speech API no navegador. Se o STT falhar
    ou não estiver configurado, retorna 501 — o cliente deve transcrever
    localmente e chamar ``POST /ai/voice-extract`` com o texto.
    """
    declared_len = request.headers.get("content-length") or ""
    if declared_len.isdigit() and int(declared_len) > _AUDIO_MAX_ENVELOPE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Áudio excede o limite de {_AUDIO_MAX_BYTES // (1024 * 1024)} MB.",
        )

    content_type = (request.headers.get("content-type") or "").lower()
    if content_type.startswith("multipart/form-data"):
        try:
            form = await request.form()
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Corpo multipart inválido (python-multipart requerido): {exc}",
            )
        upload = form.get("file") or form.get("audio")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(
                status_code=422,
                detail="Envie o arquivo de áudio no campo multipart 'file'.",
            )
        audio_bytes = await upload.read(_AUDIO_MAX_BYTES + 1)
        media_type = str(
            form.get("media_type") or getattr(upload, "content_type", "") or "audio/wav"
        )
    else:
        try:
            body = await _ler_json_limitado(
                request, _AUDIO_MAX_ENVELOPE_BYTES,
                f"Áudio excede o limite de {_AUDIO_MAX_BYTES // (1024 * 1024)} MB.",
            )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Envie multipart com campo 'file' ou JSON "
                    "{'audio_base64', 'media_type'}."
                ),
            )
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=422,
                detail="Envelope JSON inválido — envie um objeto {'audio_base64', ...}.",
            )
        b64 = body.get("audio_base64")
        if not isinstance(b64, str) or not b64.strip():
            raise HTTPException(
                status_code=422, detail="Campo 'audio_base64' ausente ou inválido."
            )
        try:
            audio_bytes = base64.b64decode(b64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(
                status_code=422, detail="'audio_base64' não é base64 válido."
            )
        media_type = str(body.get("media_type") or "audio/wav")

    if audio_transcribe.audio_format_for_media_type(media_type) is None:
        raise HTTPException(
            status_code=415,
            detail=(
                f"Tipo de mídia de áudio não suportado para transcrição: "
                f"{media_type!r}. Envie um de: audio/wav, audio/mpeg, "
                "audio/mp3, audio/webm, audio/ogg."
            ),
        )
    if not audio_bytes:
        raise HTTPException(status_code=422, detail="Payload de áudio vazio.")
    if len(audio_bytes) > _AUDIO_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Áudio excede o limite de {_AUDIO_MAX_BYTES // (1024 * 1024)} MB.",
        )

    # STT sync em threadpool — não bloqueia o event loop (M98).
    transcript = await run_in_threadpool(
        audio_transcribe.transcribe_audio, audio_bytes, media_type)
    if transcript is None:
        raise HTTPException(
            status_code=501,
            detail=(
                "Transcrição de áudio indisponível no servidor (STT não "
                "configurado ou o modelo recusou o formato). Transcreva o "
                "áudio no cliente (ex.: Web Speech API) e envie o texto para "
                "POST /ai/voice-extract."
            ),
        )

    return {
        **_voice_extraction_payload(transcript),
        "transcript": transcript,
        "stt_engine": audio_transcribe.stt_engine_id(),
    }


_CAPEX_MAX_BYTES = 8 * 1024 * 1024
# Content-Length do envelope: base64 infla ~4/3 e multipart adiciona boundary;
# acima de ~12 MB o arquivo decodificado certamente excede 8 MB → 413 antecipado.
_CAPEX_MAX_ENVELOPE_BYTES = 12 * 1024 * 1024


def _sanitizar_nome_arquivo(nome: Any) -> str:
    """Só o basename, cap 120 chars — defesa contra path traversal (``../``,
    ``C:\\fakepath\\``) e log injection (quebras de linha/caracteres de
    controle nunca chegam aos logs nem ao prompt)."""
    base = re.split(r"[\\/]+", str(nome or ""))[-1].strip()
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    return base[:120]


async def _ler_json_limitado(request: Request, limite: int,
                             detalhe_413: str) -> Any:
    """Lê o corpo JSON com cap real de bytes no stream — ``Content-Length``
    ausente ou desonesto não pode contornar o limite do envelope."""
    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > limite:
            raise HTTPException(status_code=413, detail=detalhe_413)
    return json.loads(bytes(buf))


_CAPEX_MIME_PERMITIDOS_EXATOS = {
    "application/pdf",
    "text/plain",
    # binário genérico de clientes que não setam o tipo — o extrator decide
    # pelo conteúdo (mesmo tratamento do mime vazio)
    "application/octet-stream",
}


def _capex_mime_permitido(media_type: str) -> bool:
    """Whitelist honesta: foto/PDF/texto ou mime genérico — demais tipos
    (áudio, vídeo, HTML) são rejeitados com 422 antes de chegar ao extrator."""
    mt = (media_type or "").strip().lower()
    return (
        not mt
        or mt.startswith("image/")
        or mt in _CAPEX_MIME_PERMITIDOS_EXATOS
    )


@app.post("/ai/capex-extract")
async def ai_capex_extract(request: Request) -> dict:
    """Extrai itens ``itens_investimento`` de uma foto/PDF de orçamento.

    Envelope idêntico ao ``/ai/voice-extract-audio``: multipart com campo
    ``file`` (``media_type``/``nome_arquivo`` opcionais) ou JSON
    ``{"file_base64", "media_type", "nome_arquivo"}``. Sempre **preview** —
    nada é persistido nem injetado no evaluate; o produtor revisa os itens
    na UI antes de confirmar. Sem cadeia LLM ou arquivo ilegível → 501
    honesto orientando o preenchimento manual.
    """
    declared_len = request.headers.get("content-length") or ""
    if declared_len.isdigit() and int(declared_len) > _CAPEX_MAX_ENVELOPE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Arquivo do orçamento excede o limite de "
                f"{_CAPEX_MAX_BYTES // (1024 * 1024)} MB — envie uma foto "
                "comprimida ou um PDF menor."
            ),
        )

    content_type = (request.headers.get("content-type") or "").lower()
    if content_type.startswith("multipart/form-data"):
        try:
            form = await request.form()
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Corpo multipart inválido (python-multipart requerido): {exc}",
            )
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(
                status_code=422,
                detail="Envie o arquivo do orçamento no campo multipart 'file' "
                       "(foto ou PDF).",
            )
        file_bytes = await upload.read(_CAPEX_MAX_BYTES + 1)
        media_type = str(
            form.get("media_type") or getattr(upload, "content_type", "") or ""
        )
        nome_arquivo = str(
            form.get("nome_arquivo") or getattr(upload, "filename", "") or ""
        )
    else:
        try:
            body = await _ler_json_limitado(
                request, _CAPEX_MAX_ENVELOPE_BYTES,
                f"Arquivo do orçamento excede o limite de "
                f"{_CAPEX_MAX_BYTES // (1024 * 1024)} MB — envie uma foto "
                "comprimida ou um PDF menor.",
            )
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Envie multipart com campo 'file' ou JSON "
                    "{'file_base64', 'media_type', 'nome_arquivo'}."
                ),
            )
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=422,
                detail="Envelope JSON inválido — envie um objeto {'file_base64', ...}.",
            )
        b64 = body.get("file_base64")
        if not isinstance(b64, str) or not b64.strip():
            raise HTTPException(
                status_code=422, detail="Campo 'file_base64' ausente ou inválido."
            )
        try:
            file_bytes = base64.b64decode(b64, validate=True)
        except (binascii.Error, ValueError):
            raise HTTPException(
                status_code=422, detail="'file_base64' não é base64 válido."
            )
        media_type = str(body.get("media_type") or "")
        nome_arquivo = str(body.get("nome_arquivo") or "")

    if not _capex_mime_permitido(media_type):
        raise HTTPException(
            status_code=422,
            detail=(
                "Tipo de arquivo não aceito — envie foto (imagem), PDF ou "
                "texto do orçamento."
            ),
        )
    if not file_bytes:
        raise HTTPException(
            status_code=422, detail="Arquivo do orçamento vazio."
        )
    if len(file_bytes) > _CAPEX_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Arquivo do orçamento excede o limite de "
                f"{_CAPEX_MAX_BYTES // (1024 * 1024)} MB — envie uma foto "
                "comprimida ou um PDF menor."
            ),
        )

    # Extração LLM sync em threadpool — não bloqueia o event loop (M98).
    resultado = await run_in_threadpool(
        capex_extract.extrair_itens_capex,
        file_bytes, media_type, _sanitizar_nome_arquivo(nome_arquivo))
    if not resultado.get("disponivel"):
        motivo = "; ".join(str(a) for a in resultado.get("avisos") or [])
        if not motivo:
            motivo = "serviço de leitura por IA indisponível no momento."
        raise HTTPException(
            status_code=501,
            detail=(
                "Extração de orçamento indisponível — preencha os itens "
                f"manualmente. Motivo: {motivo}"
            ),
        )
    return resultado


@app.post("/ai/narrative-preview")
def ai_narrative_preview(body: NarrativePreviewRequest) -> dict:
    """Scaffold do ``narrativeComposerFlow``: narrativa em tokens + render.

    Demonstra o Token Binding ponta a ponta: seções com ``{{NODE:}}/{{KPI:}}``
    são resolvidas contra o resultado real do DAG; ``leaks`` deve ser zero
    (Numeric Leak Detector), e ``bindings`` alimenta o lineage manifest.
    """
    if body.kind not in ("carta_consulta", "definitivo"):
        raise HTTPException(422, "kind deve ser 'carta_consulta' ou 'definitivo'")
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    try:
        result = dag.evaluate()
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    bundle = ai_flows.compose_narrative_tokens(kind=body.kind)
    bundle = ai_flows.polish_narrative_llm(bundle) or bundle
    rendered = ai_flows.render_narrative(bundle, result, dataclasses.asdict(inp), regime=regimes.declaracao(result, inp))
    return {
        "engine": bundle.engine,
        "kind": body.kind,
        "secoes_tokens": [s.model_dump() for s in bundle.secoes],
        "leaks": bundle.leaks,
        **rendered,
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
    """Valida/coage um valor isolado contra o campo da dataclass MVPS.

    Campos desconhecidos (pydantic descarta extras) também devolvem
    ``(False, None)`` — sem o ``hasattr``, um ``getattr`` direto quebrava
    com ``AttributeError`` quando o produtor enviava chave inválida dentro
    de um dict de nó lógico (ex.: ``coeficientes_insumos.foo``)."""
    try:
        validated = _INPUTS_ADAPTER.validate_python({name: value})
    except ValidationError:
        return False, None
    if not hasattr(validated, name):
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
def projects_collect_response(body: CollectResponseRequest, request: Request) -> dict:
    """
    INBOUND do fluxo human-in-the-loop: o n8n devolve as respostas que o
    produtor enviou pelo WhatsApp; a plataforma mescla nos inputs MVPS do
    projeto persistido e recalcula os nós-raiz ainda pendentes.

    Quando ``COLLECT_RESPONSE_TOKEN`` está configurado, exige o header
    ``X-Collect-Token`` correspondente — sem ele, qualquer cliente poderia
    injetar respostas arbitrárias em qualquer ``project_id`` conhecido.
    """
    token = os.environ.get("COLLECT_RESPONSE_TOKEN", "").strip()
    if token and request.headers.get("X-Collect-Token", "") != token:
        logger.warning(
            "collect-response rejeitado — project_id=%s", body.project_id,
        )
        raise HTTPException(status_code=403, detail="X-Collect-Token inválido ou ausente")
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
        "inputs": inputs,
        "respostas_aplicadas": [node_id for node_id, _ in recebidos],
        "respostas_para_revisao": list(dict.fromkeys(revisao)),
        "missing_restante": missing_restante,
        "resposta_whatsapp": _build_resposta_whatsapp(recebidos, revisao, missing_restante),
    }


# ---------------------------------------------------------------------------
# FILA-WA-01 — Sessão de coleta WhatsApp (máquina de estados no Postgres)
# ---------------------------------------------------------------------------


def _wa_phone_digits(phone: Any) -> str:
    return re.sub(r"\D", "", str(phone or ""))


def _wa_operador_vinculado(store: Any, client: Any, project_id: str) -> Optional[bool]:
    """Reconciliação project_id × project_operadores (gate de anexos).

    Preferência: RPC ``wa_project_operador_count`` (migration 018) — funciona
    com a chave anon atual porque a função é SECURITY DEFINER e só devolve a
    contagem. Fallback: select direto (funciona com service_role). Falha de
    leitura → ``None`` (indeterminado) e o gate bloqueia (fail-closed:
    anexos são superfície nova — nada aceitava anexo antes desta tarefa)."""
    try:
        if hasattr(store, "operador_count"):
            return store.operador_count(project_id) > 0
    except Exception:
        pass
    try:
        rows = client.select(
            "project_operadores", {"project_id": f"eq.{project_id}", "limit": "1"}
        )
        return bool(rows)
    except Exception:
        return None


def _wa_open_session(
    project_id: str,
    body: Dict[str, Any],
    missing: List[Dict[str, str]],
) -> Optional[Dict[str, Any]]:
    """Best-effort: abre/retoma a sessão de coleta (nunca derruba o endpoint)."""
    phone = _wa_phone_digits(body.get("phone"))
    if not phone:
        return None
    try:
        client = db.get_client()
        store = whatsapp_collection.resolve_session_store(client)
        meta = {"origem": body.get("origem") or "missing-inputs"}
        if body.get("nome"):
            meta["nome"] = body["nome"]
        blocks = [
            [m["node_id"] for m in blk]
            for blk in whatsapp_collection.plan_question_blocks(missing)
        ]
        session = store.open_session(
            project_id,
            phone,
            [m["node_id"] for m in missing],
            blocks,
            whatsapp_collection.WINDOW_S,
            whatsapp_collection.TTL_S,
            meta,
            _wa_operador_vinculado(store, client, project_id),
        )
        mensagens = whatsapp_collection.build_open_messages(
            session, missing, nome=str(body.get("nome") or "")
        )
        if mensagens and int(session.get("mensagens_enviadas") or 0) == 0:
            session["mensagens_enviadas"] = len(mensagens)
            session = store.save_session(session)
        return {
            "session_id": session.get("id"),
            "mensagens": mensagens,
            "flow": whatsapp_collection.build_flow_payload(session, missing),
            "session": whatsapp_collection.session_summary(session),
            "store": getattr(store, "name", "unknown"),
        }
    except Exception as exc:
        logger.warning("wa session open falhou — project_id=%s (%s)", project_id, type(exc).__name__)
        return None


def _wa_find_project_row(client: Any, body: "WhatsAppInboundRequest") -> Optional[Dict[str, Any]]:
    """Localiza o projeto da mensagem inbound: ``project_id`` direto ou o
    mais recente vinculado ao telefone em ``_respostas_coletadas._meta.phone``
    (mesmo caminho JSONB que o workflow n8n consultava)."""
    params: Optional[Dict[str, str]] = None
    if body.project_id:
        params = {"id": f"eq.{body.project_id}", "limit": "1"}
    else:
        digits = _wa_phone_digits(body.phone)
        if len(digits) >= 8:
            params = {
                "select": "id,mvps_inputs,missing_human_nodes",
                "order": "created_at.desc",
                "limit": "1",
                "mvps_inputs->_respostas_coletadas->_meta->>phone": f"eq.{digits}",
            }
    if params is None:
        return None
    try:
        rows = client.select("projects", params)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    return rows[0] if rows else None


def _wa_gate_attachments(
    session: Optional[Dict[str, Any]],
    body: "WhatsAppInboundRequest",
    store: Any,
    client: Any,
    project_id: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[str]]:
    """Gate de anexos: só vínculo quando o projeto tem operador responsável
    em ``project_operadores`` (reconciliação) — sem vínculo (ou vínculo
    indeterminado), o anexo é bloqueado e registrado na sessão."""
    recebidos: List[Dict[str, Any]] = []
    bloqueados: List[Dict[str, Any]] = []
    note: Optional[str] = None
    if not body.attachments:
        return recebidos, bloqueados, note
    vinculo = (
        session.get("operador_vinculado")
        if session is not None and session.get("operador_vinculado") is not None
        else _wa_operador_vinculado(store, client, project_id)
    )
    if session is not None and session.get("operador_vinculado") is None:
        session["operador_vinculado"] = vinculo
    for anexo in body.attachments:
        item = {
            "kind": (anexo or {}).get("kind") or "document",
            "mime": (anexo or {}).get("mime"),
            "file_name": (anexo or {}).get("file_name"),
            "key_id": body.key_id,
            "received_at": datetime.now(timezone.utc).isoformat(),
        }
        (recebidos if vinculo else bloqueados).append(item)
    if bloqueados:
        note = (
            "Não consegui vincular seu anexo: o projeto ainda não tem um "
            "responsável da equipe designado. Envie apenas texto por aqui — "
            "quando a equipe assumir o projeto, os documentos serão recebidos."
        )
    return recebidos, bloqueados, note


def _wa_normalize_respostas(respostas: Dict[str, Any]) -> Dict[str, Any]:
    """Segunda chance numérica pt-BR para valores monetários informais.

    Só coage strings que já FALHARAM a validação pydantic direta do campo
    (``"30,50"`` → ``30.5``); strings válidas como estão (``"queijo"`` em
    campo texto, CNPJ, UF) nunca passam pelo parser. Dicts de nós lógicos
    (``coeficientes_insumos`` etc.) coagem componente a componente.
    """
    def _coerce(node: str, valor: Any) -> Any:
        if not isinstance(valor, str):
            return valor
        ok, _ = _validate_input_field(node, valor)
        if ok:
            return valor
        try:
            return numparse.parse_number(valor, us_thousands=True)
        except (ValueError, TypeError):
            return valor

    out: Dict[str, Any] = {}
    for node_id, valor in respostas.items():
        if isinstance(valor, dict):
            out[node_id] = {k: _coerce(k, v) for k, v in valor.items()}
        else:
            out[node_id] = _coerce(node_id, valor)
    return out


class WhatsAppInboundRequest(BaseModel):
    """Payload inbound consolidado do workflow n8n (Evolution webhook).

    ``key_id`` = ``data.key.id`` do MESSAGES_UPSERT (idempotência);
    ``text`` = mensagem crua (o parse chave:valor / numerado é feito
    server-side — o n8n vira tubo burro); ``attachments`` = metadados de
    mídia (documentos/fotos passam pelo gate de vínculo project_operadores)."""
    project_id: Optional[str] = None
    phone: Optional[str] = None
    key_id: Optional[str] = None
    text: Optional[str] = None
    respostas: Dict[str, Any] = Field(default_factory=dict)
    attachments: List[Dict[str, Any]] = Field(default_factory=list)
    origem: Optional[str] = None
    nome: Optional[str] = None


@app.post("/whatsapp/collect/inbound")
def whatsapp_collect_inbound(body: WhatsAppInboundRequest, request: Request) -> dict:
    """INBOUND consolidado da coleta WhatsApp (FILA-WA-01).

    Um único endpoint para o workflow n8n: idempotência por ``key.id``,
    máquina de estados da sessão (janela Meta 24h + TTL + reengajamento),
    gate de anexos por ``project_operadores``, parse server-side do texto,
    mescla MVPS (reusa ``_merge_respostas``) e UMA ``resposta_whatsapp``
    consolidada — confirmação por extenso + próximo bloco — em vez de um
    reply por mensagem solta.

    Quando ``COLLECT_RESPONSE_TOKEN`` está configurado, exige o header
    ``X-Collect-Token`` (mesmo credencial do ``/projects/collect-response``).
    """
    token = os.environ.get("COLLECT_RESPONSE_TOKEN", "").strip()
    if token and request.headers.get("X-Collect-Token", "") != token:
        logger.warning(
            "wa/collect inbound rejeitado — ip=%s project_id=%s",
            request.client.host if request.client else "", body.project_id,
        )
        raise HTTPException(status_code=403, detail="X-Collect-Token inválido ou ausente")
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    store = whatsapp_collection.resolve_session_store(client)

    # 1) Idempotência — claim atômico do key.id antes de qualquer trabalho.
    kind = "attachment" if body.attachments else "text"
    if body.key_id and not store.inbound_claim(
        body.key_id,
        project_id=body.project_id,
        phone=_wa_phone_digits(body.phone) or None,
        kind=kind,
        payload={"origem": body.origem},
    ):
        logger.info("wa inbound duplicado — key_id=%s", body.key_id[:40])
        return {
            "duplicate": True,
            "found": True,
            "resposta_whatsapp": "",
            "mensagens": [],
            "session": None,
            "store": getattr(store, "name", "unknown"),
        }

    # 2) Projeto — por id direto ou pelo telefone gravado na coleta.
    project_row = _wa_find_project_row(client, body)
    if project_row is None:
        return {
            "duplicate": False,
            "found": False,
            "resposta_whatsapp": (
                "Não localizei um projeto em coleta para este número. "
                "Responda CITANDO a mensagem com as perguntas (Ref.) ou fale "
                "com a equipe Desenvolve TO."
            ),
            "mensagens": [],
            "session": None,
            "store": getattr(store, "name", "unknown"),
        }

    project_id = str(project_row.get("id"))
    stored = project_row.get("mvps_inputs")
    inputs = dict(stored) if isinstance(stored, dict) else {}

    # 3) Sessão — retoma a viva ou abre uma implícita (inbound sem open).
    #    Os pendentes vêm de detect_missing_human_inputs(inputs) — mais
    #    fresco que missing_human_nodes persistido no projeto.
    phone = _wa_phone_digits(body.phone)
    missing_atual = detect_missing_human_inputs(inputs)
    session = store.find_active(project_id=project_id, phone=phone or None)
    if session is None and phone:
        session = store.open_session(
            project_id,
            phone,
            [m["node_id"] for m in missing_atual],
            [[m["node_id"] for m in b] for b in whatsapp_collection.plan_question_blocks(missing_atual)],
            whatsapp_collection.WINDOW_S,
            whatsapp_collection.TTL_S,
            {"origem": body.origem or "inbound", **({"nome": body.nome} if body.nome else {})},
            _wa_operador_vinculado(store, client, project_id),
        )
    if session is not None:
        whatsapp_collection.touch_inbound(session)
        if body.key_id:
            session["last_inbound_key_id"] = body.key_id

    # 4) Anexos — gate por vínculo project_operadores.
    anexos_ok, anexos_blk, anexos_note = _wa_gate_attachments(
        session, body, store, client, project_id
    )
    if session is not None:
        if anexos_ok:
            session["anexos_recebidos"] = list(session.get("anexos_recebidos") or []) + anexos_ok
        if anexos_blk:
            session["anexos_bloqueados"] = list(session.get("anexos_bloqueados") or []) + anexos_blk

    # 5) Respostas — dict pronto do n8n ou parse server-side do texto.
    respostas = dict(body.respostas or {})
    parsed_count = len(respostas)
    if not respostas and body.text:
        pending_ids = (
            list(session.get("pending_node_ids") or [])
            if session is not None
            else [m["node_id"] for m in missing_atual]
        )
        respostas, parsed_count = whatsapp_collection.parse_respostas_texto(body.text, pending_ids)
    respostas = _wa_normalize_respostas(respostas)

    recebidos, revisao, coletadas = _merge_respostas(inputs, respostas)
    if phone or body.origem:
        meta = dict(coletadas.get("_meta") or {})
        if phone:
            meta["phone"] = phone
        if body.origem:
            meta["origem"] = body.origem
        meta["ultima_resposta_em"] = datetime.now(timezone.utc).isoformat()
        coletadas["_meta"] = meta
    if coletadas:
        inputs[_COLETA_RAW_KEY] = coletadas
    else:
        inputs.pop(_COLETA_RAW_KEY, None)

    missing_restante = detect_missing_human_inputs(inputs)
    if session is not None:
        whatsapp_collection.advance_after_merge(session, missing_restante)

    # 6) Persistência do projeto (mesma regra do collect-response legado).
    atualizado = False
    if respostas:
        patch: Dict[str, Any] = {
            "mvps_inputs": inputs,
            "missing_human_nodes": missing_restante,
        }
        if not missing_restante:
            patch["status"] = "INPUTS_COMPLETE"
        try:
            client.update("projects", {"id": f"eq.{project_id}"}, patch)
            atualizado = True
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Falha ao atualizar o projeto no Supabase: {exc}",
            )

    # 7) Confirmação por extenso (valores monetários/numéricos mesclados).
    extenso: List[str] = []
    for node_id, _display in recebidos:
        valor = inputs.get(node_id)
        if valor is None and node_id in _MVPS_COMPONENTS:
            extenso.append(_short_label(node_id))
            continue
        extenso.append(whatsapp_collection.confirmacao_valor(_short_label(node_id), node_id, valor))
    revisao_labels = [_short_label(n) for n in dict.fromkeys(revisao)]

    # 8) Resposta consolidada — uma mensagem por evento (anexo bloqueado
    # também nota; sessão completada + anexo → sem texto adicional de faltam).
    reply = whatsapp_collection.build_collect_reply(
        recebidos_extenso=extenso,
        revisao_labels=revisao_labels,
        missing_restante=missing_restante,
        session=session,
        anexos_note=anexos_note,
    )

    if session is not None:
        session["mensagens_enviadas"] = int(session.get("mensagens_enviadas") or 0) + (1 if reply else 0)
        try:
            session = store.save_session(session)
        except whatsapp_collection.SessionStoreError as exc:
            logger.warning("wa session save falhou — %s", exc)

    logger.info(
        "wa inbound ok — project_id=%s session=%s parsed=%d anexos=%d blk=%d",
        project_id, (session or {}).get("id"), parsed_count,
        len(anexos_ok), len(anexos_blk),
    )
    return {
        "duplicate": False,
        "found": True,
        "atualizado": atualizado,
        "project_id": project_id,
        "inputs": inputs,
        "respostas_aplicadas": [node_id for node_id, _ in recebidos],
        "respostas_para_revisao": list(dict.fromkeys(revisao)),
        "missing_restante": missing_restante,
        "resposta_whatsapp": reply,
        "mensagens": [reply] if reply else [],
        "anexos_recebidos": len(anexos_ok),
        "anexos_bloqueados": len(anexos_blk),
        "session": whatsapp_collection.session_summary(session) if session else None,
        "store": getattr(store, "name", "unknown"),
    }


@app.get("/whatsapp/collect/sessions/{session_id}")
def whatsapp_collect_session_get(session_id: str, request: Request) -> dict:
    """Estado da sessão de coleta (inspeção operacional via n8n/suporte)."""
    token = os.environ.get("COLLECT_RESPONSE_TOKEN", "").strip()
    if token and request.headers.get("X-Collect-Token", "") != token:
        raise HTTPException(status_code=403, detail="X-Collect-Token inválido ou ausente")
    store = whatsapp_collection.resolve_session_store(db.get_client())
    session = store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Sessão não encontrada.")
    return {"session": whatsapp_collection.session_summary(session), "store": getattr(store, "name", "unknown")}


@app.post("/whatsapp/collect/reengagement-due")
def whatsapp_collect_reengagement_due(request: Request, limit: int = Query(50)) -> dict:
    """Sessões vivas fora da janela de 24h (precisam de template pago).

    Marca ``reengagement_attempts += 1`` nas devolvidas (claim — o caller
    deve enviar o template; idempotente por chamada, teto
    ``REENGAGEMENT_MAX``). Também expira sessões cujo TTL passou."""
    token = os.environ.get("COLLECT_RESPONSE_TOKEN", "").strip()
    if token and request.headers.get("X-Collect-Token", "") != token:
        raise HTTPException(status_code=403, detail="X-Collect-Token inválido ou ausente")
    store = whatsapp_collection.resolve_session_store(db.get_client())
    expired = store.expire_stale()
    due = store.due_reengagement(limit=max(1, min(limit, 200)))
    claimed: List[Dict[str, Any]] = []
    for s in due:
        s["reengagement_attempts"] = int(s.get("reengagement_attempts") or 0) + 1
        s["mensagens_enviadas"] = int(s.get("mensagens_enviadas") or 0) + 1
        try:
            store.save_session(s)
        except whatsapp_collection.SessionStoreError:
            continue
        missing_hint = [
            {"node_id": n, "pergunta_ao_usuario": n.replace("_", " ")}
            for n in whatsapp_collection.current_block(s)
        ]
        claimed.append(
            {
                "session": whatsapp_collection.session_summary(s),
                "phone": s.get("phone"),
                "template_text": whatsapp_collection.build_reengagement_text(s, missing_hint),
            }
        )
    return {
        "expired": int(expired),
        "due": claimed,
        "count": len(claimed),
        "store": getattr(store, "name", "unknown"),
    }


@app.get("/projects/context-by-phone")
def projects_context_by_phone(
    request: Request,
    phone: str = Query(""),
    project_id: str = Query(""),
) -> dict:
    """Contexto determinístico do projeto para o bot RAG (UX-5, Camada B).

    Localiza o projeto mais recente vinculado ao ``phone`` (gravado em
    ``mvps_inputs._respostas_coletadas._meta.phone`` pelo collect-response)
    ou a ``project_id`` direto, e devolve um resumo livre de PII para o
    worker n8n injetar na pergunta do AnythingLLM — o bot passa a responder
    "em que pé está meu projeto" com dados reais em vez de texto genérico.

    Quando ``COLLECT_RESPONSE_TOKEN`` está configurado, exige o header
    ``X-Collect-Token`` (mesmo credencial do inbound — sem ele, qualquer
    cliente poderia sondar pendências por número de telefone).
    """
    token = os.environ.get("COLLECT_RESPONSE_TOKEN", "").strip()
    if token and request.headers.get("X-Collect-Token", "") != token:
        raise HTTPException(status_code=403, detail="X-Collect-Token inválido ou ausente")
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)

    if project_id:
        params: Optional[Dict[str, str]] = {
            "id": f"eq.{project_id}",
            "select": "id,municipio,uf,setor,porte_enquadrado,fundo_competente,status,missing_human_nodes",
            "limit": "1",
        }
    else:
        params = rag_context.params_busca_por_telefone(phone)
        if params is None:
            raise HTTPException(
                status_code=422,
                detail="Informe phone com ao menos 8 dígitos ou project_id.",
            )
    try:
        rows = client.select("projects", params)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")

    if not rows:
        return {"found": False, "version": rag_context.RAG_CONTEXT_VERSION}
    ctx = rag_context.build_project_context(rows[0])
    return {"found": True, **ctx}


def _bot_contexto_lookup(phone: str, project_id: str) -> str:
    """Best-effort do contexto de projeto para o bot — nunca derruba a resposta.

    Reusa ``rag_context`` (lookup por ``_meta.phone`` ou ``project_id``) quando
    há Supabase; em qualquer falha devolve ``""`` e o bot segue sem contexto.
    """
    client = db.get_client()
    if client is None:
        return ""
    if project_id:
        params: Optional[Dict[str, str]] = {
            "id": f"eq.{project_id}",
            "select": "id,municipio,uf,setor,porte_enquadrado,fundo_competente,status,missing_human_nodes",
            "limit": "1",
        }
    else:
        params = rag_context.params_busca_por_telefone(phone)
        if params is None:
            return ""
    try:
        rows = client.select("projects", params)
    except Exception as exc:
        logger.warning("bot/reply: lookup de contexto falhou (%s)", type(exc).__name__)
        return ""
    if not rows:
        return ""
    return str(rag_context.build_project_context(rows[0]).get("contexto") or "")


@app.post("/bot/reply")
def bot_reply(body: BotReplyRequest, request: Request) -> dict:
    """Cérebro do bot WhatsApp — UX-6 (Camada B): RAG próprio + Bedrock.

    Substitui a chamada ao AnythingLLM no worker ``tds-rag-worker``: respostas
    ancoradas nas fontes da plataforma (normas de fomento, glossário, ajuda
    contextual e coach), com fonte citada, grounding numérico (cifra só se
    constar na fonte), escalonamento humano por gatilhos determinísticos e
    sanitização LGPD em camadas.

    Quando ``COLLECT_RESPONSE_TOKEN`` está configurado, exige o header
    ``X-Collect-Token`` (mesma credencial interna do collect-response — sem
    ela, o endpoint seria um LLM pago aberto a qualquer cliente).
    """
    token = os.environ.get("COLLECT_RESPONSE_TOKEN", "").strip()
    if token and request.headers.get("X-Collect-Token", "") != token:
        raise HTTPException(status_code=403, detail="X-Collect-Token inválido ou ausente")

    contexto = (body.contexto or "").strip()
    if not contexto and (body.phone or body.project_id):
        contexto = _bot_contexto_lookup(body.phone or "", body.project_id or "")

    result = bot_brain.responder(
        body.text,
        contexto=contexto,
        channel=body.channel,
        session_id=body.session_id or "",
    )
    result["project_context_used"] = bool(contexto)
    logger.info(
        "bot/reply ok=%s engine=%s escalate=%s pii=%s chars_in=%d",
        result.get("ok"), result.get("engine"), result.get("escalate"),
        ",".join(result.get("pii_detected") or []) or "none", len(body.text),
    )
    return result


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


@app.post("/projects/graph/trace")
def projects_graph_trace(body: GraphTraceRequest) -> dict:
    """Subgrafo ancestral de ``node_key`` (FILA-CYTO-01 — modo 'explique este
    número'): o próprio nó + todos os antecessores transitivos e as arestas
    internas. Nó inexistente no grafo → 404."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    payload = dag.build_graph_payload(result)
    node_key = body.node_key.strip()
    if node_key not in {n["node_key"] for n in payload["nodes"]}:
        raise HTTPException(
            status_code=404,
            detail=f"Nó '{node_key}' não existe no grafo do projeto.",
        )
    sub = upstream_subgraph(payload, node_key)
    return {
        "node_key": node_key,
        "summary": {
            "ancestor_nodes": len(sub["nodes"]),
            "ancestor_edges": len(sub["edges"]),
            "total_nodes": len(payload["nodes"]),
            "total_edges": len(payload["edges"]),
        },
        "graph": sub,
    }


@app.post("/projects/sensitivity")
def projects_sensitivity(body: SensitivityRequest) -> dict:
    """Sensibilidade global por índices de Sobol (FILA-QMC-01) + Tornado."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    return dag.sensitivity_analysis(
        variations=body.variations,
        parameters=body.parameters,
        sobol_n=body.amostras_sobol,
        seed=body.seed,
    )


@app.post("/projects/monte-carlo")
def projects_monte_carlo(body: MonteCarloRequest) -> dict:
    """Simulação de risco Quasi-Monte Carlo — Sobol scramble + antitéticas (FILA-QMC-01)."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    return dag.monte_carlo_simulation(iterations=body.iterations, seed=body.seed)


def _efno_422(exc: documents.EFNOPendenciaCadastral) -> HTTPException:
    """422 estruturado do gate cadastral (UXF-9): a UI exibe as pendências
    e reenvia com ``?confirmar_sem_cnpj=true`` após confirmação expressa."""
    return HTTPException(status_code=422, detail={
        "code": "EFNO_CNPJ_PENDENTE",
        "mensagem": (
            "Documento do proponente ausente ou inválido — um payload e-FNO "
            "assim é recusado pelo Banco da Amazônia no protocolo."
        ),
        "pendencias": exc.pendencias,
        "como_gerar_mesmo_assim": (
            "Reenvie com ?confirmar_sem_cnpj=true — o payload sairá marcado "
            "em validacao_cadastral.apto_protocolo=false (uso p/ conferência)."
        ),
    })


@app.get("/projects/{project_id}/export/e-fno", dependencies=[Depends(auth.require_project("leitor"))])
def project_export_efno(project_id: str, confirmar_sem_cnpj: bool = False) -> dict:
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    try:
        return documents.generate_efno_payload(
            kpis, inp, confirmar_pendencia_cnpj=confirmar_sem_cnpj)
    except documents.EFNOPendenciaCadastral as exc:
        raise _efno_422(exc)


@app.post("/projects/export/e-fno")
def projects_export_efno_direct(body: EvaluateRequest, confirmar_sem_cnpj: bool = False) -> dict:
    """Exportador oficial compatível com e-FNO do Banco da Amazônia a partir de inputs diretos (Milestone M14)."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    try:
        return documents.generate_efno_payload(
            result, inp, confirmar_pendencia_cnpj=confirmar_sem_cnpj)
    except documents.EFNOPendenciaCadastral as exc:
        raise _efno_422(exc)


@app.post("/projects/export/e-fno/campos")
def projects_export_efno_campos_direct(body: EvaluateRequest, confirmar_sem_cnpj: bool = False) -> dict:
    """Mapa campo-a-campo do portal e-FNO + checklist de protocolo (FILA-EFNO-01).

    Sem API pública e-FNO no BASA, o preenchimento é assistido: a resposta
    traz ``campos`` (valor pt-BR pronto para colar, agrupado pelas abas do
    portal) e ``checklist`` (pré-requisitos verificados + etapas manuais).
    Mesmo gate cadastral do payload: 422 ``EFNO_CNPJ_PENDENTE`` sem
    ``?confirmar_sem_cnpj=true`` quando o documento tem pendência."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    try:
        payload = documents.generate_efno_payload(
            result, inp, confirmar_pendencia_cnpj=confirmar_sem_cnpj)
    except documents.EFNOPendenciaCadastral as exc:
        raise _efno_422(exc)
    return efno_campos.build_mapa_campos(payload)


@app.get("/projects/{project_id}/export/e-fno/campos", dependencies=[Depends(auth.require_project("leitor"))])
def project_export_efno_campos(project_id: str, confirmar_sem_cnpj: bool = False) -> dict:
    """Mapa campo-a-campo + checklist e-FNO de projeto persistido (FILA-EFNO-01)."""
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    try:
        payload = documents.generate_efno_payload(
            kpis, inp, confirmar_pendencia_cnpj=confirmar_sem_cnpj)
    except documents.EFNOPendenciaCadastral as exc:
        raise _efno_422(exc)
    return efno_campos.build_mapa_campos(payload)


@app.get("/projects/{project_id}/export/xlsx", dependencies=[Depends(auth.require_project("leitor"))])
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    output = export_xlsx.generate_viability_xlsx(kpis, inp)
    filename = f"Viabilidade_{re.sub(r'[^a-zA-Z0-9_-]', '_', inp.razao_social or 'Projeto')}_{project_id[:8]}.xlsx"
    return Response(
        content=output.getvalue(),
        media_type=_XLSX,
        headers={"Content-Disposition": f'attachment; filename="{filename}"',
                 **_guarda_arquivo(row, "planilha", "planilha.xlsx", _XLSX, output.getvalue(), kpis, inp)},
    )


@app.get("/projects/{project_id}/export/pacote", dependencies=[Depends(auth.require_project("leitor"))])
def project_export_pacote(project_id: str):
    """Pacote completo de export (ZIP): workbook .xlsx + deck .pptx +
    Projeto Definitivo/Carta Consulta .pdf + Carta Consulta .html +
    payload e-FNO .json + manifesto. Registra a geração no histórico dos
    processos vinculados (pipeline projeto → vault)."""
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    procs: List[Dict[str, Any]] = []
    try:
        procs = client.select("processos", {"project_id": f"eq.{project_id}",
                                            "order": "updated_at.desc", "limit": "5"})
    except Exception:
        procs = []
    blob = export_pacote.build_pacote_zip(
        kpis, inp,
        meta={"project_id": project_id,
              "numero_processo": procs[0]["numero"] if procs else None})
    for proc in procs:
        try:
            processos.registrar_exportacao(
                client, proc["id"],
                "Pacote de export gerado (xlsx + pptx + pdf + html + efno + manifesto)",
                metadata={"artefato": "pacote_export", "destino": "vault_fomento"})
        except Exception:
            pass
    safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', inp.razao_social or 'Projeto')
    filename = f"Dossie_Eletronico_{safe_name}_{project_id[:8]}.zip"
    return Response(
        content=blob, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"',
                 **_guarda_arquivo(row, "pacote", "pacote.zip", "application/zip", blob, kpis, inp)},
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
    run_id = arquivos.registra_sem_login(
        "planilha", "planilha.xlsx", _XLSX, lambda r, i: export_xlsx.generate_viability_xlsx(r, i).getvalue(),
        {**result, "regime_tributario": regimes.bloco(inp, body.inputs)}, inp,
        _o_que_falta(body.inputs, inp))
    return Response(
        content=output.getvalue(),
        media_type=_XLSX,
        headers={"Content-Disposition": f'attachment; filename="{filename}"', **({"X-Arquivo-Run-Id": run_id} if run_id else {})},
    )


_GDOC_KINDS = ("carta_consulta", "definitivo")


def _gdoc_html_and_titulo(kpis: Dict[str, Any], inp: Any, kind: str,
                          projeto_ref: Optional[str] = None) -> Tuple[str, str]:
    """HTML oficial do documento + título amigável do arquivo no Drive."""
    definitivo = kind == "definitivo"
    html = (
        documents.render_projeto_definitivo(kpis, inp)
        if definitivo
        else documents.render_carta_consulta(kpis, inp)
    )
    label = "Projeto Definitivo" if definitivo else "Carta Consulta"
    titulo = f"{label} — {inp.razao_social} ({inp.municipio}/{inp.uf})"
    if projeto_ref:
        titulo += f" — {projeto_ref[:8]}"
    titulo += f" — {datas.agora().strftime('%d/%m/%Y')}"
    return html, titulo


@app.post("/projects/export/google-doc")
def projects_export_google_doc_direct(
    body: EvaluateRequest,
    kind: Literal["carta_consulta", "definitivo"] = Query("definitivo"),
    share: Literal["anyone_writer", "anyone_reader", "restricted"] = Query("restricted"),
) -> dict:
    """Gera a Carta Consulta ou o Projeto Definitivo como Google Doc,
    a partir de inputs diretos do simulador. Compartilhamento padrão:
    ``restricted``; ``anyone_writer`` somente por opt-in explícito
    (AUD-CONF-04).

    Registrado antes de ``/projects/{project_id}/export/google-doc`` para que
    o segmento fixo ``export`` não seja capturado como project_id.
    """
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()
    html, titulo = _gdoc_html_and_titulo(result, inp, kind)
    exp = gdocs_export.export_html_to_google_doc(titulo, html, share=share)
    if not exp.get("ok"):
        raise HTTPException(status_code=int(exp.get("status") or 502), detail=exp.get("erro"))
    arquivos.registra_sem_login(
        f"google-doc-{_TIPO_DOCUMENTO[kind][0]}", f"{_TIPO_DOCUMENTO[kind][1]}.html", "text/html; charset=utf-8",
        lambda r, i: _gdoc_html_and_titulo(r, i, kind)[0].encode("utf-8"),
        {**result, "regime_tributario": regimes.bloco(inp, body.inputs)}, inp,
        _o_que_falta(body.inputs, inp))
    exp["kind"] = kind
    exp["titulo"] = titulo
    return exp


@app.post("/projects/{project_id}/export/google-doc", dependencies=[Depends(auth.require_project("operador"))])
def project_export_google_doc(
    project_id: str,
    kind: Literal["carta_consulta", "definitivo"] = Query("definitivo"),
    share: Literal["anyone_writer", "anyone_reader", "restricted"] = Query("restricted"),
) -> dict:
    """Gera a Carta Consulta ou o Projeto Definitivo de um projeto persistido
    como Google Doc (pipeline projeto → Drive). Compartilhamento padrão:
    ``restricted``; ``anyone_writer`` somente por opt-in explícito
    (AUD-CONF-04)."""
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    html, titulo = _gdoc_html_and_titulo(kpis, inp, kind, projeto_ref=project_id)
    exp = gdocs_export.export_html_to_google_doc(titulo, html, share=share)
    if not exp.get("ok"):
        raise HTTPException(status_code=int(exp.get("status") or 502), detail=exp.get("erro"))
    exp["kind"] = kind
    exp["titulo"] = titulo
    exp["project_id"] = project_id
    _guarda_arquivo(row, f"google-doc-{_TIPO_DOCUMENTO[kind][0]}", f"{_TIPO_DOCUMENTO[kind][1]}.html",
                    "text/html; charset=utf-8", html, kpis, inp)
    try:
        procs = client.select("processos", {"project_id": f"eq.{project_id}",
                                            "order": "updated_at.desc", "limit": "5"})
    except Exception:
        procs = []
    for proc in procs:
        try:
            processos.registrar_exportacao(
                client, proc["id"],
                f"Google Doc editável gerado ({kind})",
                metadata={"artefato": "google_doc", "kind": kind,
                          "document_id": exp.get("document_id"),
                          "share": exp.get("share")},
            )
        except Exception:
            pass
    return exp


@app.post("/projects/credit-review")
def projects_credit_review_direct(
    body: EvaluateRequest,
    formato: Literal["json", "md"] = Query("json"),
):
    """Parecer pré-protocolo de due diligence de crédito a partir de inputs diretos.

    Consistente com ``/projects/evaluate`` (decisão registrada no M91): um
    projeto matematicamente quebrado não é revisável — ZeroDivisionError no
    DAG retorna 422 em vez de emitir parecer sobre resultado inexistente.
    ``?formato=md`` devolve o parecer renderizado em markdown.
    """
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    try:
        # include_stress=False: o bloco de estresse não é consumido por
        # build_credit_review e este endpoint dispara a cada evaluate da UI.
        result = dag.evaluate(include_stress=False)
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    review = credit_review.build_credit_review(result, inp)
    if formato == "md":
        return PlainTextResponse(
            credit_review.render_parecer_markdown(review, inp),
            media_type="text/markdown; charset=utf-8",
        )
    return review


@app.get("/projects/{project_id}/credit-review", dependencies=[Depends(auth.require_project("leitor"))])
def project_credit_review(project_id: str, formato: Literal["json", "md"] = Query("json")):
    """Parecer pré-protocolo de due diligence de crédito para projeto persistido.

    Consome ``calculated_kpis`` + ``mvps_inputs`` da linha em ``projects``
    (mesmo padrão de fetch do ``/projects/{id}/export/xlsx``);
    ``?formato=md`` devolve o parecer renderizado em markdown.
    """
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    review = credit_review.build_credit_review(kpis, inp)
    if formato == "md":
        return PlainTextResponse(
            credit_review.render_parecer_markdown(review, inp),
            media_type="text/markdown; charset=utf-8",
        )
    return review


@app.post("/projects/socioambiental-pre-check")
def projects_socioambiental_pre_check_direct(
    body: Optional[SocioambientalPreCheckRequest] = None,
    formato: Literal["json", "md"] = Query("json"),
):
    """Pré-checklist socioambiental (BASA Ambiental, CMN 4.327/2014) a
    partir de inputs diretos — mesmo shape do ``/projects/evaluate``
    (``{"inputs": {...}}``) com bloco opcional ``socioambiental`` de
    autodeclaração dentro de ``inputs``.

    Não chama o motor financeiro: o pré-check é determinístico sobre
    cnae/produto/setor + autodeclarações. Payload ausente ou malformado
    degrada honestamente — packet com pendente/nao_verificado, nunca
    ``ok`` fabricado e nunca 5xx. ``?formato=md`` devolve o pré-check
    renderizado em markdown.
    """
    payload = body.inputs if body is not None else None
    try:
        packet = socioambiental.build_pre_check_socioambiental(payload)
    except Exception:
        # Cinto e suspensório: o builder é defensivo por contrato, mas o
        # endpoint nunca devolve 5xx por payload ruim — degrada para o
        # packet honesto construído a partir de payload vazio.
        packet = socioambiental.build_pre_check_socioambiental({})
    if formato == "md":
        return PlainTextResponse(
            socioambiental.render_socioambiental_md(packet),
            media_type="text/markdown; charset=utf-8",
        )
    return packet


@app.get("/projects/{project_id}/socioambiental-pre-check", dependencies=[Depends(auth.require_project("leitor"))])
def project_socioambiental_pre_check(project_id: str, formato: Literal["json", "md"] = Query("json")):
    """Pré-checklist socioambiental para projeto persistido.

    Lê ``mvps_inputs`` da linha em ``projects`` (mesmo lookup do
    credit-review GET) — o bloco ``socioambiental`` de autodeclaração
    viaja no payload e persiste no JSONB. Sem o bloco, o packet degrada
    para pendente/nao_verificado — nunca ``ok`` fabricado.
    ``?formato=md`` devolve o pré-check renderizado em markdown.
    """
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    mvps = rows[0].get("mvps_inputs") or {}
    try:
        packet = socioambiental.build_pre_check_socioambiental(mvps)
    except Exception:
        packet = socioambiental.build_pre_check_socioambiental({})
    if formato == "md":
        return PlainTextResponse(
            socioambiental.render_socioambiental_md(packet),
            media_type="text/markdown; charset=utf-8",
        )
    return packet


@app.get("/aws/governance-status")
def aws_governance_status() -> dict:
    """Diagnóstico completo do Agent Toolkit for AWS, status do Amazon Bedrock
    (com Guardrails LGPD/DAG) e plano FinOps de alocação dos US$ 200 de créditos
    da conta/projeto AWS."""
    return aws_bedrock.build_aws_governance_status()


class E2ECycleRequest(BaseModel):
    transcript: Optional[str] = Field(
        default=None,
        description="Relato livre opcional do produtor para extração automática via Bedrock Frontier (Tier extraction)",
    )
    inputs: Dict[str, Any] = Field(
        default_factory=dict,
        description="Inputs MVPS do projeto (mesclados com os nós extraídos do transcript quando presentes)",
    )
    archive_s3: bool = Field(
        default=True,
        description="Quando True e AWS_S3_DOSSIE_BUCKET configurado, arquiva o Dossiê Eletrônico ZIP no Cofre S3 sa-east-1",
    )


@app.post("/projects/run-e2e-cycle")
def projects_run_e2e_cycle(body: E2ECycleRequest) -> dict:
    """Orquestrador Ponta a Ponta de Alta Velocidade (M115):
    1. Extrai nós MVPS do relato (quando presente) via Bedrock Frontier (`deepseek.v3.2` / `mistral-large-3-675b`);
    2. Executa o motor determinístico `FinancialViabilityDAG`;
    3. Em paralelo (`ThreadPoolExecutor`), gera:
       - Pacote de Revisão Trabalhista, Simulador CLT, Cofre de Arquivos Obrigatórios e 4 Minutas de Despacho por Entidade;
       - Parecer de Revisão Bancária Pré-Protocolo;
       - Memorial Técnico Polido Token-Bound via Bedrock Frontier (`mistral.mistral-large-3-675b-instruct`);
       - Dossiê Eletrônico Completo (`.zip` com 10 artefatos em paralelo) + Arquivamento no Cofre S3 (`sa-east-1`).
    """
    from concurrent.futures import ThreadPoolExecutor
    import uuid as _uuid

    t_start = time.perf_counter()
    timings_ms: Dict[str, int] = {}
    models_used: Dict[str, str] = {}

    merged_inputs = dict(body.inputs or {})
    extraction_result = None
    if body.transcript and body.transcript.strip():
        t0 = time.perf_counter()
        ext = ai_flows.extract_with_llm(body.transcript) or ai_flows.extract_mvps_from_transcript(body.transcript)
        timings_ms["1_voice_extract_mvps_ms"] = int((time.perf_counter() - t0) * 1000)
        models_used["extraction"] = ext.engine
        extraction_result = ext.model_dump()
        for node in ext.extracted_nodes:
            if node.requer_confirmacao:
                continue  # valor sem lastro no relato — não entra no motor sem confirmação
            if node.node_key not in merged_inputs or merged_inputs.get(node.node_key) in (None, ""):
                merged_inputs[node.node_key] = node.extracted_value
        if ext.detected_sector and "setor" not in merged_inputs:
            merged_inputs["setor"] = ext.detected_sector

    preset_anchoring = {"matched": False, "preset_id": None}
    if merged_inputs.get("produto_principal"):
        merged_inputs, preset_anchoring = presets_to_lib.match_and_scale_preset_to_inputs(merged_inputs)

    t_dag = time.perf_counter()
    inp = _parse_inputs(merged_inputs)
    try:
        kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    timings_ms["2_dag_engine_ms"] = int((time.perf_counter() - t_dag) * 1000)
    models_used["dag_numeric_core"] = "FinancialViabilityDAG (Usos == Fontes)"

    cycle_id = f"e2e-{_uuid.uuid4().hex[:8]}"

    def _task_dispatch():
        t0 = time.perf_counter()
        pkg = despacho_agencia.build_agency_dispatch_package(kpis, inp, project_id=cycle_id)
        return pkg, int((time.perf_counter() - t0) * 1000)

    def _task_credit():
        t0 = time.perf_counter()
        rev = credit_review.build_credit_review(kpis, inp)
        return rev, int((time.perf_counter() - t0) * 1000)

    def _task_memorial():
        t0 = time.perf_counter()
        bundle = ai_flows.compose_narrative_tokens(kind="definitivo")
        polished = ai_flows.polish_narrative_llm(bundle) or bundle
        rendered = ai_flows.render_narrative(polished, kpis, dataclasses.asdict(inp), regime=regimes.declaracao(kpis, inp))
        return {
            "engine": polished.engine,
            "secoes_renderizadas": rendered["secoes_renderizadas"],
            "bindings_count": len(rendered["bindings"]),
            "leaks_count": len(polished.leaks),
        }, int((time.perf_counter() - t0) * 1000)

    def _task_zip_and_s3():
        t0 = time.perf_counter()
        zbytes = export_pacote.build_pacote_zip(kpis, inp, meta={"project_id": cycle_id})
        zip_ms = int((time.perf_counter() - t0) * 1000)
        s3_uri = None
        s3_ms = 0
        if body.archive_s3:
            ts3 = time.perf_counter()
            s3_uri = aws_bedrock.s3_put_dossie_object(
                f"dossies/{cycle_id}/Dossie_Eletronico_Completo.zip",
                zbytes,
                "application/zip",
            )
            s3_ms = int((time.perf_counter() - ts3) * 1000)
        return len(zbytes), s3_uri, zip_ms, s3_ms

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_disp = pool.submit(_task_dispatch)
        f_cred = pool.submit(_task_credit)
        f_mem = pool.submit(_task_memorial)
        f_zip = pool.submit(_task_zip_and_s3)

        agency_pkg, ms_disp = f_disp.result()
        cred_rev, ms_cred = f_cred.result()
        mem_res, ms_mem = f_mem.result()
        zip_size, s3_uri, ms_zip, ms_s3 = f_zip.result()

    timings_ms["3_agency_dispatch_and_labor_ms"] = ms_disp
    timings_ms["4_credit_review_ms"] = ms_cred
    timings_ms["5_memorial_narrative_polish_ms"] = ms_mem
    timings_ms["6_dossie_zip_parallel_ms"] = ms_zip
    timings_ms["7_s3_vault_archive_ms"] = ms_s3
    timings_ms["total_wall_clock_ms"] = int((time.perf_counter() - t_start) * 1000)
    models_used["narrative_reasoning"] = mem_res["engine"]

    return {
        "cycle_id": cycle_id,
        "status": "COMPLETED_E2E",
        "timings_ms": timings_ms,
        "models_used": models_used,
        "s3_vault_uri": s3_uri,
        "dossie_zip_size_bytes": zip_size,
        "preset_anchoring": preset_anchoring,
        "extraction": extraction_result,
        "resumo_projeto": agency_pkg["resumo_projeto"],
        "parecer_revisao_bancaria": cred_rev["parecer"],
        "revisao_plano_e_processos_trabalhistas": agency_pkg["revisao_plano_e_processos_trabalhistas"],
        "cofre_acumulo_arquivos_obrigatorios": agency_pkg["cofre_acumulo_arquivos_obrigatorios"],
        "roteiro_agencias_competentes": agency_pkg["roteiro_agencias_competentes"],
        "despachos_por_entidade": agency_pkg["despachos_por_entidade"],
        "fechamento_ciclo_tabela_inicial": agency_pkg["fechamento_ciclo_tabela_inicial"],
        "resumo_whatsapp_portador": agency_pkg["resumo_whatsapp_portador"],
        "memorial_ia": mem_res,
    }


@app.post("/projects/agency-dispatch")
def projects_agency_dispatch_direct(
    body: EvaluateRequest,
    formato: Literal["json", "md", "whatsapp"] = Query("json"),
):
    """Gera o pacote de Revisão do Plano e Conformidade Trabalhista + Cofre de
    Acúmulo de Arquivos Obrigatórios + Roteiro de Agências Competentes +
    Fechamento do Ciclo da Tabela Inicial + Minuta de Despacho pronta para
    impressão e protocolo presencial."""
    inp = _parse_inputs(body.inputs)
    dag = FinancialViabilityDAG(inp)
    try:
        result = dag.evaluate(include_stress=False)
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    pkg = despacho_agencia.build_agency_dispatch_package(result, inp)
    if formato == "md":
        return PlainTextResponse(
            pkg["minuta_despacho_agencia_md"],
            media_type="text/markdown; charset=utf-8",
        )
    if formato == "whatsapp":
        return PlainTextResponse(
            pkg["resumo_whatsapp_portador"],
            media_type="text/plain; charset=utf-8",
        )
    return pkg


@app.get("/projects/{project_id}/agency-dispatch", dependencies=[Depends(auth.require_project("leitor"))])
def project_agency_dispatch(
    project_id: str,
    formato: Literal["json", "md", "whatsapp"] = Query("json"),
):
    """Despacho preparado para agência competente + revisão trabalhista e cofre
    documental a partir de projeto persistido."""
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
    inp = _hydrate_stored_inputs(row.get("mvps_inputs"))
    pkg = despacho_agencia.build_agency_dispatch_package(
        kpis, inp, project_id=project_id
    )
    if formato == "md":
        return PlainTextResponse(
            pkg["minuta_despacho_agencia_md"],
            media_type="text/markdown; charset=utf-8",
        )
    if formato == "whatsapp":
        return PlainTextResponse(
            pkg["resumo_whatsapp_portador"],
            media_type="text/plain; charset=utf-8",
        )
    return pkg


@app.get("/processos/{processo_id}/despacho-preparado")
def processo_despacho_preparado(
    processo_id: str,
    formato: Literal["json", "md", "whatsapp"] = Query("json"),
    ctx: auth.AuthCtx = Depends(auth.require_role("leitor")),
):
    """Despacho preparado para agência competente enriquecido com os anexos
    reais já acumulados no processo (`processo_anexos`) e status documental."""
    try:
        proc = _detalhar_processo_visivel(processo_id, ctx)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar: {exc}")
    if proc is None:
        raise HTTPException(status_code=404, detail="Processo não encontrado.")
    proj = proc.get("projeto") or {}
    kpis = proj.get("calculated_kpis") or {}
    inputs = proj.get("mvps_inputs") or {}
    try:
        inp = _parse_inputs(inputs, armazenado=True)
        if not kpis:
            kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    except ZeroDivisionError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Divisão por zero durante a avaliação do DAG: {exc}",
        )
    pkg = despacho_agencia.build_agency_dispatch_package(
        kpis, inp, proc=proc, project_id=proj.get("id")
    )
    if formato == "md":
        return PlainTextResponse(
            pkg["minuta_despacho_agencia_md"],
            media_type="text/markdown; charset=utf-8",
        )
    if formato == "whatsapp":
        return PlainTextResponse(
            pkg["resumo_whatsapp_portador"],
            media_type="text/plain; charset=utf-8",
        )
    return pkg


@app.get("/territorial/municipalities")
def territorial_municipalities(
    region: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    vocacao_tag: Optional[str] = Query(None),
) -> dict:
    """Observatório Territorial dos 139 municípios do Tocantins (Milestone M16)."""
    items = territorial.get_municipalities(
        region=region, search=search, vocacao_tag=vocacao_tag
    )
    return {
        "total": len(items),
        "cobertura": territorial.get_municipalities_coverage(),
        "region_filter": region,
        "search_filter": search,
        "vocacao_tag_filter": vocacao_tag,
        "vocacao_taxonomia": territorial.list_vocacao_taxonomia(),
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


@app.get("/plain-language")
def get_plain_language_glossary() -> dict:
    """Glossário auditável jargão técnico → linguagem do produtor (UX-1).

    Cada entrada traz ``termo`` (nome técnico), ``rotulo`` (linguagem
    simples aplicada nos labels da UI) e ``tooltip`` (1 frase). Entradas
    ``critico=True`` têm cobertura obrigatória em ``static_index.html``,
    auditada pela suíte de testes.
    """
    items = plain_language.glossary()
    return {
        "version": plain_language.PLAIN_LANGUAGE_VERSION,
        "total": len(items),
        "glossary": items,
    }


@app.get("/contextual-help")
def get_contextual_help() -> dict:
    """Ajuda contextual inline — UX-3.

    ``cards``: blocos "por que pedimos isso" dos campos sensíveis
    (faturamento, dívidas, garantias, sócios) com ``por_que``,
    ``onde_encontrar`` e ``exemplo``. ``exercises``: exercício de
    pensamento de cada uma das 6 etapas do wizard. Entradas
    ``critico=True`` têm cobertura obrigatória em ``static_index.html``,
    auditada pela suíte de testes.
    """
    return contextual_help.payload()


class CoachInsightsRequest(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    result: Optional[Dict[str, Any]] = None


@app.post("/coach/insights")
def coach_insights(body: CoachInsightsRequest) -> dict:
    """Coach contextual determinístico — UX-4 (Camada A do Agente Companheiro).

    Recebe o mesmo ``inputs`` de ``/projects/evaluate`` (mais, opcionalmente,
    o último ``result`` avaliado para insights de KPI) e devolve, sem LLM:

    - ``insights``: template por nó-raiz pendente do DAG (o que fazer, por
      que, qual documento ajuda e em que etapa do wizard se resolve);
    - ``alertas_integridade``: campos ``REQUIRES_CONFIRMATION`` herdados do
      caso-base (o mesmo guard de ``avisos_contaminacao_template``) com a
      etapa e o rótulo amigável de cada um;
    - ``insights_kpi``: alertas determinísticos lidos do resultado do motor
      (política DSCR, VPL, invariante usos×fontes e estresse de receita);
    - ``progresso`` / ``proxima_acao`` / ``resumo``.
    """
    return coach.build_insights(body.inputs, body.result)


@app.get("/coach/templates")
def coach_templates() -> dict:
    """Mapa estático auditável dos templates do coach (UX-4): 7 nós-raiz,
    etapas do wizard e o mapa campo→etapa dos alertas de integridade."""
    return coach.templates_payload()


@app.get("/territorial/opportunities")
def territorial_opportunities(
    categoria: Optional[str] = Query(None),
    regiao: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    vocacao_tag: Optional[str] = Query(None),
) -> dict:
    """Oportunidades Municipais, Orçamentárias (Senado/Transferegov), Regulatórias e Fomento 2026."""
    items = opportunities.list_opportunities(
        categoria=categoria,
        regiao=regiao,
        search=search,
        vocacao_tag=vocacao_tag,
    )
    return {
        "total": len(items),
        "categoria_filter": categoria,
        "regiao_filter": regiao,
        "search_filter": search,
        "vocacao_tag_filter": vocacao_tag,
        "feed": opportunities_feed.get_feed_status(),
        "opportunities": items,
    }


@app.get("/territorial/fontes/saude")
def territorial_fontes_saude(exigir: bool = False) -> JSONResponse:
    """Situação de cada fonte pública. Com ``?exigir=true``, responde 503 se houver problema,
    para um monitor externo avisar. Desligado por padrão."""
    dados = fontes_saude.saude()
    ruim = exigir and dados["ativa"] and not dados["em_ordem"]
    return JSONResponse(dados, status_code=503 if ruim else 200, headers={"Cache-Control": "no-store"})


@app.get("/territorial/fontes/painel")
def territorial_fontes_painel() -> JSONResponse:
    """Serviços e fontes, com última leitura válida, versão e histórico curto (docs/OBSERVABILIDADE_FONTES.md)."""
    return JSONResponse(painel_servicos.painel(), headers={"Cache-Control": "no-store"})


@app.get("/territorial/opportunities/status")
def territorial_opportunities_status() -> dict:
    """Status das fontes live de oportunidades (Transferegov, Portal da
    Transparência, DOE-TO) — ingestão M85."""
    return opportunities_feed.get_feed_status()


@app.post("/territorial/opportunities/refresh")
def territorial_opportunities_refresh(request: Request) -> dict:
    """Força recoleta das fontes live de oportunidades (cache ~24h ignorado).

    Chamado pelo workflow n8n `desenvolveto-opportunities-refresh` (diário)
    e disponível para operação manual. Apenas URLs fixas/oficiais são
    consultadas — nenhuma URL controlada pelo cliente é usada.

    Quando ``OPPS_REFRESH_TOKEN`` está configurado, exige o header
    ``X-Refresh-Token`` correspondente — a recoleta é cara (~60-90s de
    chamadas upstream) e não pode ser um alvo de abuso anônimo.
    """
    token = os.environ.get("OPPS_REFRESH_TOKEN", "").strip()
    if token and request.headers.get("X-Refresh-Token", "") != token:
        logger.warning(
            "refresh oportunidades rejeitado — ip=%s",
            request.client.host if request.client else "",
        )
        raise HTTPException(status_code=403, detail="X-Refresh-Token inválido ou ausente")
    opportunities_feed.reset_oportunidades_cache()
    items = opportunities.list_opportunities()
    return {
        "total": len(items),
        "feed": opportunities_feed.get_feed_status(),
        "fontes": opportunities_feed.get_feed_status()["fontes"],
    }


@app.get("/territorial/municipalities/{name}/opportunities")
def territorial_municipality_opportunities(name: str) -> dict:
    """Perfil socioeconômico com oportunidades orçamentárias, fomento roteado e pendências do município."""
    profile = territorial.get_municipality_profile(name)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    opps = opportunities.get_opportunities_for_municipality(name)
    return {
        "municipio": profile,
        "vocacao_tags": list(profile.get("vocacao_tags") or []),
        "total_oportunidades": len(opps),
        "oportunidades": opps,
        "fomento_roteado": opportunities.get_fomento_routed_for_municipality(name),
        "pendencias_verificacao": fomento_sources.list_pendencias_verificacao(),
    }


@app.get("/territorial/fomento")
def territorial_fomento_sources(
    vocacao_tag: Optional[str] = Query(None),
    tipo_fomento: Optional[str] = Query(None),
    esfera: Optional[str] = Query(None),
    live: bool = Query(False),
) -> dict:
    """Tabela estática versionada de fontes de fomento + FAPTO vs FAPT-TO + pendências (FILA-FOM-05)."""
    programas = fomento_sources.list_fomento_programs(
        vocacao_tag=vocacao_tag,
        tipo_fomento=tipo_fomento,
        esfera=esfera,
    )
    coleta = (
        fomento_sources.collect_fomento_sources()
        if live
        else fomento_sources.get_fomento_collect_status()
    )
    return {
        "versao_tabela": fomento_sources.FOMENTO_TABLE_VERSION,
        "atualizado_em": fomento_sources.FOMENTO_TABLE_UPDATED_AT,
        "total": len(programas),
        "vocacao_tag_filter": vocacao_tag,
        "tipo_fomento_filter": tipo_fomento,
        "esfera_filter": esfera,
        "fapto_vs_fapt_to": fomento_sources.get_fapto_vs_fapt_to(),
        "programas": programas,
        "pendencias_verificacao": fomento_sources.list_pendencias_verificacao(),
        "coleta": coleta,
    }


@app.get("/territorial/codevasf")
def territorial_codevasf() -> dict:
    """Obras ligadas à CODEVASF no Tocantins (Obrasgov.br). Só lê a cópia guardada."""
    return codevasf_obras.consultar()


@app.get("/territorial/compras-abertas")
def territorial_compras_abertas() -> dict:
    """Compras públicas do Tocantins que ainda recebem proposta (PNCP). Só lê a cópia guardada."""
    return pncp_compras.consultar()


@app.get("/territorial/compras-abertas/detalhe")
def territorial_compra_detalhe(id: str = Query(max_length=40)) -> dict:
    """Itens, arquivos, resultados, contratos e termos de uma compra aberta, lidos do PNCP na hora."""
    detalhe = pncp_detalhe.consultar(id)
    if detalhe is None:
        raise HTTPException(status_code=404, detail="Compra não encontrada entre as que recebem proposta.")
    return detalhe
@app.get("/territorial/geo/camadas")
def territorial_geo_camadas() -> dict:
    """Camadas do mapa em blocos: origem, licença, situação e endereço. Desligado por padrão."""
    return geo_camadas.catalogo()


@app.get("/territorial/geo/{camada}/{z}/{x}/{y}.mvt")
def territorial_geo_bloco(request: Request, camada: str, z: int, x: int, y: int, v: str = "") -> Response:
    try:
        corpo, cabecalhos = geo_camadas.bloco(camada, z, x, y, v)
    except geo_camadas.SemCamada:
        raise HTTPException(status_code=404, detail="Camada não encontrada.")
    except geo_camadas.SemDado:
        raise HTTPException(status_code=503, detail="Camada sem leitura disponível no momento.",
                            headers={"Retry-After": "300", "Cache-Control": "no-store"})
    except geo_camadas.BlocoGrande:
        raise HTTPException(status_code=413, detail="Aproxime o mapa para ver esta camada.")
    if cabecalhos["ETag"] in request.headers.get("if-none-match", ""):
        return Response(status_code=304, headers=cabecalhos)
    return Response(corpo, status_code=200 if corpo else 204, media_type=geo_camadas.TIPO, headers=cabecalhos)


@app.get("/territorial/municipalities/{name}/credito-rural")
def territorial_municipality_credito_rural(
    name: str,
    ano: Optional[int] = Query(None, ge=2013, le=2030),
    refresh: bool = Query(False),
) -> dict:
    """Indicador de crédito rural realizado por município via BCB MDCR/SICOR OData (FILA-FOM-05)."""
    profile = territorial.get_municipality_profile(name)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    try:
        return fomento_sources.get_credito_rural_municipio(
            profile["nome"],
            ano=ano,
            force_refresh=refresh,
        )
    except Exception as exc:  # noqa: BLE001 - falha upstream BCB nunca gera 5xx
        return {
            "municipio": profile["nome"],
            "codigo_ibge": profile.get("codigo_ibge"),
            "uf": "TO",
            "ano_referencia": str(ano) if ano else None,
            "disponivel": False,
            "fonte": "BCB MDCR/SICOR (API OData)",
            "dataset_url": fomento_sources.BCB_MDCR_DATASET_URL,
            "total_custeio_rs": None,
            "total_investimento_rs": None,
            "total_credito_rural_rs": None,
            "area_financiada_ha": None,
            "qtd_registros_custeio": 0,
            "qtd_registros_investimento": 0,
            "principais_produtos": [],
            "por_programa": [],
            "stale_cache": False,
            "erro": str(exc),
        }


@app.get("/territorial/municipalities/{name}/conab")
def territorial_municipality_conab(name: str) -> dict:
    """Preço ao produtor, custo de produção e safra da CONAB (docs/CONAB_FONTES.md)."""
    profile = territorial.get_municipality_profile(name)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    return {"municipio": profile["nome"], **conab_referencias.consultar(profile.get("codigo_ibge"))}


@app.get("/territorial/municipalities/{name}/transparencia")
def territorial_municipality_transparencia(name: str) -> dict:
    """Portal da prefeitura e o último retrato lido dele (docs/TRANSPARENCIA_MUNICIPAL.md). Não consulta portal."""
    profile = territorial.get_municipality_profile(name)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Município '{name}' não encontrado no Tocantins.")
    return {"municipio": profile["nome"], **leituras.consultar(profile.get("codigo_ibge"))}


@app.get("/territorial/planos-acao/{id_plano_acao}/execucao")
def territorial_plano_acao_execucao(id_plano_acao: int) -> dict:
    """Execução financeira lazy de um plano de ação do Transferegov (M92).

    Enriquecimento sob demanda, por plano — nunca em lote: consulta
    ``empenhos-especiais`` e ``planos-trabalho-especiais`` da API pública
    de Transferências Especiais e devolve o dict honesto do feed
    (``disponivel``, ``empenhos``, ``plano_trabalho``, ``fonte_url``,
    ``erro``). ``disponivel: false`` é um estado legítimo (fonte fora do
    ar ou plano sem execução) e volta com HTTP 200 — indisponibilidade de
    fonte upstream nunca é 5xx nosso. O try/except é cinto e suspensório:
    ``get_execucao_plano_acao`` já não levanta exceção por contrato.
    """
    try:
        return opportunities_feed.get_execucao_plano_acao(id_plano_acao)
    except Exception as exc:  # noqa: BLE001 - feed nunca deve quebrar o endpoint
        return {
            "disponivel": False,
            "empenhos": {
                "total_empenhado_rs": 0.0,
                "quantidade": 0,
                "ultima_emissao": None,
                "situacoes": [],
            },
            "plano_trabalho": {
                "situacao": None,
                "inicio_execucao": None,
                "fim_execucao": None,
                "prazo_meses": None,
            },
            "fonte_url": opportunities_feed.TRANSFEREGOV_PORTAL_URL,
            "erro": str(exc),
        }





# ---------------------------------------------------------------------------
# Oficina de Projetos — intake, propostas e checklist documental (E0/E1/E3)
# ---------------------------------------------------------------------------


class IntakeRequest(BaseModel):
    """Recepção de proposta para a oficina (single-tenant)."""
    titulo: str = Field(..., min_length=3, max_length=300)
    tipo: Optional[str] = None
    descricao: Optional[str] = None
    cnpj_cpf: Optional[str] = None
    responsavel: Optional[str] = None
    telefone: Optional[str] = None
    origem: Optional[str] = "api"
    municipio: Optional[str] = None
    uf: Optional[str] = None
    setor: Optional[str] = None
    cnae: Optional[str] = None
    porte: Optional[str] = None
    receita_bruta_anual: Optional[float] = None
    inputs: Optional[Dict[str, Any]] = None


def _proposal_row(body: IntakeRequest) -> Dict[str, Any]:
    return {
        "titulo": body.titulo.strip(),
        "tipo": body.tipo or "outro",
        "descricao": body.descricao,
        "cnpj_cpf": body.cnpj_cpf,
        "responsavel": body.responsavel,
        "telefone": body.telefone,
        "origem": body.origem or "api",
        "municipio": body.municipio,
        "status": "RECEBIDO",
    }


def _persist_proposal(client, body: IntakeRequest) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Insere proposal + proposal_documents previstos e retorna (row, docs)."""
    payload = body.model_dump(exclude={"inputs"})
    classificacao = proposals.classify_proposal(payload)
    row = _proposal_row(body)
    row["tipo"] = classificacao["tipo"]
    row["classificacao"] = classificacao
    rows = client.insert("proposals", row)
    proposal = rows[0] if rows else {}
    proposal_id = proposal.get("id")
    docs = proposals.build_proposal_documents(classificacao)
    if proposal_id and docs:
        for d in docs:
            d["proposal_id"] = proposal_id
        try:
            client.insert("proposal_documents", docs)
        except Exception:
            pass
    return proposal, docs


@app.post("/intake")
def intake(
    body: IntakeRequest,
    ctx: auth.AuthCtx = Depends(auth.require_role("operador")),
) -> dict:
    """E0/E1 — recebe uma proposta, classifica (E1) e gera o checklist documental.

    Exige sessão de operador (decisão Rafael 2026-12-25): grava proposta com
    CNPJ/CPF e, com ``inputs`` (snapshot MVPS), também persiste o projeto de
    viabilidade, vincula ``project_id`` à proposta e dá a quem criou acesso ao
    projeto (``acesso_ao_projeto`` diz se deu certo). Sem login, 401 e nada
    é gravado — mesma guarda das leituras ``/proposals*`` (#135), um papel
    acima porque é escrita.
    """
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    payload = body.model_dump(exclude={"inputs"})
    classificacao = proposals.classify_proposal(payload)

    project_id = None
    if body.inputs:
        try:
            inp = _parse_inputs(body.inputs)
            dag = FinancialViabilityDAG(inp)
            result = dag.evaluate()
            enquadramento = result["enquadramento_e_financiadores"]
            project_row = {
                "razao_social": inp.razao_social,
                "municipio": inp.municipio,
                "uf": inp.uf,
                "setor": inp.setor,
                "porte_enquadrado": enquadramento["enquadramento_societario_tributario"],
                "fundo_competente": enquadramento["fundo_constitucional_competente"],
                "vetor_tocantins_2045_code": inp.vetor_tocantins_2045_code,
                "mvps_inputs": dataclasses.asdict(inp),
                "calculated_kpis": result,
                "missing_human_nodes": detect_missing_human_inputs(dataclasses.asdict(inp)),
                "status": "EVALUATED",
            }
            prows = client.insert("projects", project_row)
            project_id = prows[0].get("id") if prows else None
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Falha ao avaliar inputs: {exc}")

    # Fora do bloco acima: o projeto já existe, e falhar aqui o deixaria sem proposta.
    acesso_ao_projeto = (
        processos.registrar_posse_do_criador(project_id, ctx.operador, ctx.nome or "intake")
        if project_id else None
    )

    row = _proposal_row(body)
    row["tipo"] = classificacao["tipo"]
    row["classificacao"] = classificacao
    if project_id:
        row["project_id"] = project_id
    try:
        rows = client.insert("proposals", row)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao persistir proposta: {exc}")
    proposal = rows[0] if rows else {}
    proposal_id = proposal.get("id")

    docs = proposals.build_proposal_documents(classificacao)
    persisted_docs = 0
    if proposal_id and docs:
        for d in docs:
            d["proposal_id"] = proposal_id
        try:
            client.insert("proposal_documents", docs)
            persisted_docs = len(docs)
        except Exception:
            pass

    return {
        "proposal_id": proposal_id,
        "project_id": project_id,
        "acesso_ao_projeto": acesso_ao_projeto,
        "status": "CLASSIFICADO" if classificacao["campos_faltantes_classificacao"] == [] else "RECEBIDO",
        "classificacao": classificacao,
        "documents_gerados": persisted_docs,
    }


def _projetos_do_leitor(ctx: auth.AuthCtx) -> Optional[set]:
    """Projetos próprios do leitor; ``None`` = papel sem esse recorte.

    ``proposals`` só é legível pelo backend (service_role, migration 020),
    então a posse é conferida aqui com a membership do JWT do leitor
    (``project_operadores``, migration 021). Falha de consulta nega tudo.
    """
    if not _e_leitor(ctx):
        return None
    try:
        rows = ctx.client.select("project_operadores", {"select": "project_id"})
    except Exception:
        return set()
    return {str(r.get("project_id")) for r in rows if r.get("project_id")}

@app.get("/proposals")
def list_proposals(
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    ctx: auth.AuthCtx = Depends(auth.require_role("leitor")),
) -> dict:
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    proprios = _projetos_do_leitor(ctx)
    if proprios is not None and not proprios:
        return {"total": 0, "proposals": []}
    params: Dict[str, Any] = {"order": "created_at.desc", "limit": str(limit)}
    if proprios is not None:
        params["project_id"] = f"in.({','.join(sorted(proprios))})"
    if status:
        params["status"] = f"eq.{status}"
    try:
        rows = client.select("proposals", params)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    return {"total": len(rows), "proposals": rows}


@app.get("/proposals/{proposal_id}")
def get_proposal(proposal_id: str,
                 ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))) -> dict:
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("proposals", {"id": f"eq.{proposal_id}"})
        docs = client.select(
            "proposal_documents", {"proposal_id": f"eq.{proposal_id}"}
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    proprios = _projetos_do_leitor(ctx)
    if not rows or (proprios is not None
                    and str(rows[0].get("project_id") or "") not in proprios):
        raise HTTPException(status_code=404, detail="Proposta não encontrada.")
    return {"proposal": rows[0], "documents": docs}


@app.get("/proposals/{proposal_id}/checklist")
def proposal_checklist(proposal_id: str,
                       ctx: auth.AuthCtx = Depends(auth.require_role("leitor"))) -> dict:
    """E3 — checklist documental da proposta (classificação persistida + catálogo)."""
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("proposals", {"id": f"eq.{proposal_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    proprios = _projetos_do_leitor(ctx)
    if not rows or (proprios is not None
                    and str(rows[0].get("project_id") or "") not in proprios):
        raise HTTPException(status_code=404, detail="Proposta não encontrada.")
    row = rows[0]
    stored = row.get("classificacao") or {}
    payload = {
        "tipo": row.get("tipo"),
        "descricao": row.get("descricao") or row.get("titulo"),
        "cnpj_cpf": row.get("cnpj_cpf"),
        **{k: v for k, v in stored.items() if k in ("setor", "porte", "uf", "municipio", "cnae")},
    }
    classificacao = proposals.classify_proposal(payload)
    return {
        "proposal_id": proposal_id,
        "classificacao": classificacao,
        "editais_candidatos": classificacao["editais_candidatos"],
        "campos_faltantes": classificacao["campos_faltantes_classificacao"],
    }


# ---------------------------------------------------------------------------
# Mercado Pago — checkout da taxa de elaboração do projeto
# (nó ``custo_projeto_total`` do DAG = taxa_elaboracao_projeto_pct_fin × fin.)
# ---------------------------------------------------------------------------


class TaxaCheckoutRequest(BaseModel):
    """Pedido de checkout da taxa de elaboração.

    Dois modos: ``inputs`` direto (avaliação anônima — reusa o MVPS) ou
    ``project_id`` de projeto já persistido (reusa ``mvps_inputs``).
    """

    inputs: Optional[Dict[str, Any]] = None
    project_id: Optional[str] = None
    payer_email: Optional[str] = None


_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def _custo_projeto_total_rs(inp: MinimumViableProjectInputs) -> float:
    """Lê o nó ``custo_projeto_total`` do DAG após evaluate.

    É a taxa de elaboração cobrada do proponente — fórmula única do motor
    (``taxa_elaboracao_projeto_pct_fin`` × financiamento base), idêntica no
    Java Core; ler o nó evita duplicar a fórmula aqui.
    """
    dag = FinancialViabilityDAG(inp)
    dag.evaluate(include_stress=False)
    return round(float(dag.nodes.get("custo_projeto_total") or 0.0), 2)


@app.post("/pagamentos/taxa-elaboracao/preferencia")
def pagamento_preferencia(body: TaxaCheckoutRequest, request: Request) -> dict:
    """Cria a preferência do Checkout Pro para a taxa de elaboração.

    Devolve ``init_point`` (redirecionar o proponente) e registra o link
    em ``calculated_kpis.pagamento_taxa_elaboracao`` quando ``project_id``
    aponta para um projeto persistido.
    """
    if not mercadopago_checkout.is_configured():
        raise HTTPException(
            status_code=503,
            detail="MERCADOPAGO_ACCESS_TOKEN não configurado; checkout indisponível.",
        )

    project_row: Optional[dict] = None
    client = db.get_client()
    if body.project_id:
        if client is None:
            raise HTTPException(status_code=503, detail=_PERSIST_503)
        try:
            rows = client.select("projects", {"id": f"eq.{body.project_id}"})
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
        if not rows:
            raise HTTPException(status_code=404, detail="Projeto não encontrado.")
        project_row = rows[0]
        inp = _hydrate_stored_inputs(
            project_row.get("mvps_inputs"),
            invalid_status=422,
        )
    elif isinstance(body.inputs, dict):
        inp = _parse_inputs(body.inputs)
    else:
        raise HTTPException(
            status_code=422,
            detail="Informe 'inputs' (MVPS) ou 'project_id' de projeto persistido.",
        )

    valor = _custo_projeto_total_rs(inp)
    if valor <= 0:
        raise HTTPException(
            status_code=422,
            detail=(
                "custo_projeto_total = R$ 0,00 — a taxa de elaboração só é "
                "cobrada quando há financiamento de fomento simulado."
            ),
        )

    external_reference = (
        body.project_id if body.project_id else f"DTO-TAXA-{uuid.uuid4().hex[:12].upper()}"
    )
    base_url = str(request.base_url).rstrip("/")
    notification_url = (
        f"{base_url}/pagamentos/mercadopago/webhook"
        if base_url.startswith("https://")
        else None
    )
    back_urls = (
        {"success": base_url, "failure": base_url, "pending": base_url}
        if base_url.startswith("https://")
        else None
    )
    resultado = mercadopago_checkout.create_preference(
        valor_rs=valor,
        external_reference=external_reference,
        titulo=(
            f"Taxa de elaboração — {inp.razao_social or 'projeto empresarial'} "
            f"({inp.municipio or 'TO'}/TO)"
        )[:256],
        notification_url=notification_url,
        payer_email=body.payer_email,
        back_urls=back_urls,
        metadata={"project_id": body.project_id or "", "origem": "desenvolve-to"},
    )
    if not resultado.get("ok"):
        raise HTTPException(
            status_code=502,
            detail=f"Falha ao criar a preferência no Mercado Pago: {resultado.get('erro')}",
        )

    if project_row is not None and client is not None:
        kpis = dict(project_row.get("calculated_kpis") or {})
        kpis["pagamento_taxa_elaboracao"] = {
            "status": "checkout_criado",
            "valor_cobrado_rs": valor,
            "preference_id": resultado["preference_id"],
            "external_reference": external_reference,
            "criado_em": datetime.now(timezone.utc).isoformat(),
        }
        try:
            client.update(
                "projects", {"id": f"eq.{body.project_id}"},
                {"calculated_kpis": kpis},
            )
        except Exception:
            logger.warning(
                "preferência criada mas não registrada no projeto %s",
                body.project_id,
            )

    return {
        "preference_id": resultado["preference_id"],
        "init_point": resultado["init_point"],
        "sandbox_init_point": resultado["sandbox_init_point"],
        "valor_cobrado_rs": valor,
        "external_reference": external_reference,
        "project_id": body.project_id,
    }


@app.post("/pagamentos/mercadopago/webhook")
async def pagamento_mercadopago_webhook(request: Request) -> dict:
    """Recebe notificações do Mercado Pago (payment.* / IPN legado).

    Com ``MERCADOPAGO_WEBHOOK_SECRET`` configurado, exige assinatura
    ``x-signature`` válida (HMAC-SHA256 do manifest oficial). O status do
    pagamento é sempre reconsultado na API do MP — o corpo do webhook
    nunca é a fonte de verdade.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    notif = mercadopago_checkout.parse_webhook_notification(
        dict(request.query_params), body
    )
    if notif["tipo"] != "payment":
        return {"received": True, "processed": False, "tipo": notif["tipo"]}

    secret_configurado = bool(mercadopago_checkout.get_webhook_secret())
    assinatura_ok = mercadopago_checkout.verify_webhook_signature(
        request.headers.get("x-signature"),
        request.headers.get("x-request-id"),
        notif["data_id"],
    )
    if secret_configurado and not assinatura_ok:
        logger.warning(
            "webhook MP rejeitado — assinatura inválida (data.id=%s ip=%s)",
            notif["data_id"], request.client.host if request.client else "",
        )
        raise HTTPException(status_code=401, detail="Assinatura do webhook inválida.")
    if not secret_configurado:
        logger.warning(
            "MERCADOPAGO_WEBHOOK_SECRET ausente — notificação aceita sem "
            "validação de assinatura (status será reconsultado na API do MP)."
        )

    payment = mercadopago_checkout.fetch_payment(notif["data_id"])
    if payment is None:
        return {
            "received": True,
            "processed": False,
            "motivo": "pagamento não consultado na API do Mercado Pago",
        }
    resumo = mercadopago_checkout.resumo_pagamento(payment)

    project_updated = False
    ext_ref = resumo.get("external_reference") or ""
    client = db.get_client()
    if client is not None and _UUID_RE.match(ext_ref):
        try:
            rows = client.select("projects", {"id": f"eq.{ext_ref}"})
        except httpx.HTTPError:
            rows = []
        if rows:
            kpis = dict(rows[0].get("calculated_kpis") or {})
            kpis["pagamento_taxa_elaboracao"] = {
                **resumo,
                "assinatura_validada": assinatura_ok,
                "atualizado_em": datetime.now(timezone.utc).isoformat(),
            }
            patch: Dict[str, Any] = {"calculated_kpis": kpis}
            if resumo.get("status") == "approved":
                patch["status"] = "TAXA_ELABORACAO_PAGA"
            try:
                client.update("projects", {"id": f"eq.{ext_ref}"}, patch)
                project_updated = True
            except Exception:
                logger.warning(
                    "pagamento %s confirmado mas não gravado no projeto %s",
                    resumo.get("payment_id"), ext_ref,
                )

    return {
        "received": True,
        "processed": True,
        "payment_status": resumo.get("status"),
        "project_updated": project_updated,
    }


@app.get("/pagamentos/taxa-elaboracao/{project_id}")
def pagamento_taxa_status(project_id: str) -> dict:
    """Status da cobrança da taxa de elaboração gravado no projeto."""
    client = db.get_client()
    if client is None:
        raise HTTPException(status_code=503, detail=_PERSIST_503)
    try:
        rows = client.select("projects", {"id": f"eq.{project_id}"})
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Falha ao consultar o Supabase: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    kpis = rows[0].get("calculated_kpis") or {}
    pagamento = kpis.get("pagamento_taxa_elaboracao")
    return {
        "project_id": project_id,
        "pagamento": pagamento or {"status": "nao_iniciado"},
    }
