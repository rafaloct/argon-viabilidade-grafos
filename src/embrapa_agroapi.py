"""Cliente da Embrapa AgroAPI: ZARC (Agritec v2) e previsão do tempo (ClimAPI v1).

O plano gratuito dá 1.000 requisições OU um mês, o que vier primeiro, e depois
o acesso é cortado; não há renovação mensal. Por isso:

- toda ida à Embrapa, inclusive a do token, reserva uma unidade do orçamento
  ANTES de sair, e a reserva não volta se a chamada falhar;
- o contador e o cache ficam em SQLite num volume persistente. Sem volume o
  serviço não liga, porque um redeploy zeraria a contagem;
- só entram municípios do Tocantins e culturas da lista da própria Embrapa.

Desligado por padrão (``EMBRAPA_AGROAPI_ATIVA``). Credenciais só por ambiente;
nem elas nem o token aparecem em log, erro, cache ou resposta.
Contrato, configuração e limites: ``docs/EMBRAPA_AGROAPI.md``.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple

import httpx

from src import territorial

logger = logging.getLogger("desenvolveto")

BASE_URL = "https://api.cnptia.embrapa.br"
TIMEOUT_S = 10.0

QUOTA_PLANO = 1000          # teto do plano gratuito; a configuração nunca passa disto
ORCAMENTO_PADRAO = 900      # reserva 10% para testes manuais no portal
TETO_DIARIO_PADRAO = 60

HORA = 3600
DIA = 24 * HORA
# (fresco por, aproveitável em caso de falha até)
TTL_CULTURAS = (90 * DIA, 365 * DIA)
TTL_ZARC = (30 * DIA, 180 * DIA)
TTL_CLIMA_RODADAS = (12 * HORA, 48 * HORA)
TTL_CLIMA_SERIE = (10 * DIA, 10 * DIA)   # a chave já leva a data da rodada

FALHAS_PARA_ABRIR = 3
PAUSA_INICIAL_S = 15 * 60
PAUSA_MAXIMA_S = DIA

# Variáveis usadas, com a unidade da ficha oficial da ClimAPI.
VARIAVEIS_CLIMA = {
    "apcpsfc": ("Precipitação total", "kg/m²"),
    "tmax2m": ("Temperatura máxima a 2 m", "°C"),
    "tmin2m": ("Temperatura mínima a 2 m", "°C"),
}

_agora: Callable[[], float] = time.time
_transporte: Optional[httpx.BaseTransport] = None   # só os testes trocam
_trava = threading.Lock()
_token: Dict[str, Any] = {}


class AgroIndisponivel(RuntimeError):
    """Sem resposta possível agora. A mensagem pode ser mostrada à pessoa."""

    def __init__(self, motivo: str, mensagem: str) -> None:
        super().__init__(mensagem)
        self.motivo = motivo


class AgroGastariaQuota(RuntimeError):
    """Pedido só com o que está guardado, e a resposta não está: ``custo`` = idas à Embrapa."""

    def __init__(self, custo: int) -> None:
        super().__init__("A resposta não está guardada. Buscar na Embrapa gasta consultas do limite.")
        self.custo = custo


class AgroEntradaInvalida(ValueError):
    """Município, cultura ou data fora do que o serviço atende."""


# --- Configuração ------------------------------------------------------------

def _env(nome: str) -> str:
    return os.environ.get(nome, "").strip()


def _limite(nome: str, padrao: int, maximo: int) -> int:
    """Valor ilegível vira 0: configuração errada bloqueia, não libera."""
    bruto = _env(nome)
    if not bruto:
        return padrao
    try:
        return max(0, min(int(bruto), maximo))
    except ValueError:
        return 0


def orcamento() -> int:
    return _limite("EMBRAPA_AGROAPI_ORCAMENTO", ORCAMENTO_PADRAO, QUOTA_PLANO)


def teto_diario() -> int:
    return _limite("EMBRAPA_AGROAPI_TETO_DIARIO", TETO_DIARIO_PADRAO, QUOTA_PLANO)


def _ciclo() -> str:
    return _env("EMBRAPA_AGROAPI_CICLO") or "gratuito-1"


def _credenciais() -> Tuple[str, str]:
    return (_env("EMBRAPA_AGROAPI_DESENVOLVE_CLIENT_ID"),
            _env("EMBRAPA_AGROAPI_DESENVOLVE_CLIENT_SECRET"))


def _em_volume(caminho: Path) -> bool:
    """O arquivo está num ponto de montagem próprio, e não no disco do contêiner?"""
    return any(os.path.ismount(p) for p in caminho.absolute().parents if str(p) != "/")


def motivo_desligada() -> Optional[str]:
    """``None`` quando pode consultar; senão, um código do que falta."""
    if _env("EMBRAPA_AGROAPI_ATIVA").lower() not in {"1", "true", "yes", "on"}:
        return "desligada"
    if not all(_credenciais()):
        return "sem_credenciais"
    caminho = _env("EMBRAPA_AGROAPI_ESTADO_PATH")
    if not caminho:
        return "sem_arquivo_de_estado"
    if not _em_volume(Path(caminho)):
        return "estado_fora_de_volume_persistente"
    return None


# --- Estado persistente: orçamento, cache e disjuntor ------------------------

@contextmanager
def _estado() -> Iterator[sqlite3.Connection]:
    """Transação exclusiva. Estado inacessível bloqueia a consulta."""
    con = None
    try:
        con = sqlite3.connect(_env("EMBRAPA_AGROAPI_ESTADO_PATH"), timeout=10, isolation_level=None)
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TABLE IF NOT EXISTS uso (ciclo TEXT, dia TEXT, api TEXT, n INTEGER, "
                    "PRIMARY KEY (ciclo, dia, api))")
        con.execute("CREATE TABLE IF NOT EXISTS cache (chave TEXT PRIMARY KEY, corpo TEXT, obtido_em REAL)")
        con.execute("CREATE TABLE IF NOT EXISTS disjuntor (api TEXT PRIMARY KEY, falhas INTEGER, aberto_ate REAL)")
        yield con
        con.execute("COMMIT")
    except sqlite3.Error as exc:
        logger.error("AgroAPI: estado inacessível (%s)", type(exc).__name__)
        raise AgroIndisponivel("estado_inacessivel", "Consulta à Embrapa indisponível no momento.") from None
    finally:
        if con is not None:
            con.close()   # sem COMMIT, o SQLite desfaz a transação


def _dia() -> str:
    return datetime.fromtimestamp(_agora(), timezone.utc).date().isoformat()


def _reservar(api: str) -> None:
    """Gasta uma unidade do orçamento, ou recusa. Atômico entre processos."""
    with _estado() as con:
        aberto = con.execute("SELECT aberto_ate FROM disjuntor WHERE api = ?", (api,)).fetchone()
        if aberto and aberto[0] > _agora():
            raise AgroIndisponivel("em_pausa", "A Embrapa não respondeu bem há pouco. Tente mais tarde.")
        total = con.execute("SELECT COALESCE(SUM(n), 0) FROM uso WHERE ciclo = ?", (_ciclo(),)).fetchone()[0]
        if total >= orcamento():
            raise AgroIndisponivel("orcamento_esgotado", "O limite de consultas à Embrapa foi atingido.")
        # O teto diário soma todos os ciclos: trocar o ciclo não o contorna.
        hoje = con.execute("SELECT COALESCE(SUM(n), 0) FROM uso WHERE dia = ?", (_dia(),)).fetchone()[0]
        if hoje >= teto_diario():
            raise AgroIndisponivel("teto_diario", "O limite de consultas de hoje foi atingido. Tente amanhã.")
        con.execute("INSERT INTO uso VALUES (?, ?, ?, 1) ON CONFLICT (ciclo, dia, api) DO UPDATE SET n = n + 1",
                    (_ciclo(), _dia(), api))


def _registrar(api: str, ok: bool, minimo: int = 1) -> None:
    """Alimenta o disjuntor. A pausa dobra a cada nova falha, até um dia."""
    with _estado() as con:
        if ok:
            con.execute("DELETE FROM disjuntor WHERE api = ?", (api,))
            return
        linha = con.execute("SELECT falhas FROM disjuntor WHERE api = ?", (api,)).fetchone()
        falhas = max(minimo, (linha[0] if linha else 0) + 1)
        aberto_ate = 0.0
        if falhas >= FALHAS_PARA_ABRIR:
            aberto_ate = _agora() + min(PAUSA_INICIAL_S * 2 ** min(falhas - FALHAS_PARA_ABRIR, 10), PAUSA_MAXIMA_S)
        con.execute("INSERT OR REPLACE INTO disjuntor VALUES (?, ?, ?)", (api, falhas, aberto_ate))


def _ler_cache(chave: str) -> Optional[Tuple[Any, float]]:
    with _estado() as con:
        linha = con.execute("SELECT corpo, obtido_em FROM cache WHERE chave = ?", (chave,)).fetchone()
    return (json.loads(linha[0]), linha[1]) if linha else None


def _gravar_cache(chave: str, corpo: Any) -> None:
    with _estado() as con:
        con.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?)",
                    (chave, json.dumps(corpo, ensure_ascii=False), _agora()))


# --- Rede --------------------------------------------------------------------

def _falhou(api: str, detalhe: str, minimo: int = 1) -> AgroIndisponivel:
    # ``detalhe`` é sempre status HTTP ou nome de exceção: nunca corpo ou cabeçalho.
    logger.warning("AgroAPI: falha em %s (%s)", api, detalhe)
    _registrar(api, ok=False, minimo=minimo)
    return AgroIndisponivel("falha_na_embrapa", "A Embrapa não respondeu como esperado. Tente mais tarde.")


def _enviar(api: str, metodo: str, caminho: str, **kwargs: Any) -> httpx.Response:
    _reservar(api)
    try:
        with httpx.Client(base_url=BASE_URL, timeout=TIMEOUT_S, transport=_transporte) as cliente:
            return cliente.request(metodo, caminho, **kwargs)
    except httpx.HTTPError as exc:
        raise _falhou(api, type(exc).__name__) from None


def _token_valido() -> bool:
    return _token.get("de") == _credenciais() and _token.get("expira", 0) > _agora()


def _obter_token() -> str:
    credenciais = _credenciais()
    if _token_valido():
        return _token["valor"]
    _token.clear()
    resp = _enviar("token", "POST", "/token", auth=credenciais, data={"grant_type": "client_credentials"})
    if resp.status_code != 200:
        raise _falhou("token", f"HTTP {resp.status_code}")
    try:
        corpo = resp.json()
        valor, validade = str(corpo["access_token"]), float(corpo.get("expires_in", HORA))
    except (ValueError, KeyError, TypeError, AttributeError):
        raise _falhou("token", "resposta inesperada") from None
    _registrar("token", ok=True)
    # A Embrapa permite token sem validade (-1); aqui ele é renovado a cada hora.
    validade = validade if 0 < validade <= HORA else HORA
    _token.update(valor=valor, de=credenciais, expira=_agora() + validade - min(60, validade / 2))
    return valor


def _buscar(api: str, caminho: str, params: Optional[dict], extrair: Callable[[Any], list],
            vazio_se_404: bool) -> list:
    for tentativa in (1, 2):
        resp = _enviar(api, "GET", caminho, params=params, headers={
            "Authorization": f"Bearer {_obter_token()}", "Accept": "application/json"})
        if resp.status_code != 401:
            break
        _token.clear()   # token recusado antes da hora: renova uma única vez
    if resp.status_code == 404 and vazio_se_404:
        _registrar(api, ok=True)
        return []
    if resp.status_code != 200:
        # 429 abre a pausa na hora, já começando em uma hora.
        raise _falhou(api, f"HTTP {resp.status_code}", minimo=5 if resp.status_code == 429 else 1)
    try:
        dados = extrair(resp.json())
    except (ValueError, KeyError, TypeError, AttributeError):
        raise _falhou(api, "resposta inesperada") from None
    _registrar(api, ok=True)
    return dados


def _fresco(guardado: Optional[Tuple[Any, float]], ttl: Tuple[int, int]) -> bool:
    # Lista vazia também fica guardada, para não repetir a pergunta, mas só por um dia.
    return guardado is not None and _agora() - guardado[1] < (ttl[0] if guardado[0] else min(ttl[0], DIA))


def _custo(*itens: Tuple[str, Tuple[int, int]]) -> int:
    """Idas à Embrapa para ter estes itens em dia, contando o token se ele não estiver na memória."""
    idas = sum(not _fresco(_ler_cache(chave), ttl) for chave, ttl in itens)
    return idas + (1 if idas and not _token_valido() else 0)


def _consultar(api: str, chave: str, ttl: Tuple[int, int], caminho: str,
               params: Optional[dict], extrair: Callable[[Any], list],
               vazio_se_404: bool = False, somente_cache: bool = False) -> Dict[str, Any]:
    """Cache fresco → Embrapa → cache vencido (marcado) → indisponível.

    Com ``somente_cache`` nunca sai chamada: devolve o guardado ou ``AgroGastariaQuota``.
    """
    motivo = motivo_desligada()
    if motivo:
        raise AgroIndisponivel(motivo, "A consulta à Embrapa está desligada neste ambiente.")
    aproveitavel = ttl[1]

    def resposta(guardado: Tuple[Any, float], desatualizado: bool) -> Dict[str, Any]:
        quando = datetime.fromtimestamp(guardado[1], timezone.utc).isoformat(timespec="seconds")
        return {"dados": guardado[0], "consultado_em": quando, "desatualizado": desatualizado}

    guardado = _ler_cache(chave)
    if _fresco(guardado, ttl):
        return resposta(guardado, False)
    if somente_cache:
        if guardado and _agora() - guardado[1] < aproveitavel:
            return resposta(guardado, True)
        raise AgroGastariaQuota(_custo((chave, ttl)))
    # Uma ida por vez: pedidos iguais simultâneos esperam e leem o cache.
    if not _trava.acquire(timeout=2 * TIMEOUT_S):
        raise AgroIndisponivel("ocupada", "Há outra consulta à Embrapa em andamento. Tente de novo.")
    try:
        guardado = _ler_cache(chave)
        if _fresco(guardado, ttl):
            return resposta(guardado, False)
        try:
            dados = _buscar(api, caminho, params, extrair, vazio_se_404)
        except AgroIndisponivel:
            if guardado and _agora() - guardado[1] < aproveitavel:
                return resposta(guardado, True)
            raise
        _gravar_cache(chave, dados)
        return resposta((dados, _agora()), False)
    finally:
        _trava.release()


# --- Consultas ---------------------------------------------------------------

def _municipio(nome_ou_codigo: str) -> dict:
    texto = str(nome_ou_codigo or "").strip()
    geo = territorial.get_municipality_geo(int(texto) if texto.isdecimal() else texto) if texto else None
    if not geo:
        raise AgroEntradaInvalida("Município não encontrado no Tocantins.")
    return geo


def _extrair_culturas(corpo: Any) -> list:
    return [{"id": int(c["id"]), "nome": str(c["nome"]), "safra": c.get("safra"), "cultivo": c.get("cultivo")}
            for c in corpo["data"] if c.get("hasZoneamento")]


def _extrair_zarc(corpo: Any) -> list:
    return [{
        "ciclo": str(j["ciclo"]), "solo": str(j["solo"]), "risco_pct": int(j["risco"]),
        "inicio": [int(j["mesIni"]), int(j["diaIni"])], "fim": [int(j["mesFim"]), int(j["diaFim"])],
        "safra": [int(j["safraIni"]), int(j["safraFim"])], "portaria": j.get("portaria"),
    } for j in corpo["data"]]


def _extrair_rodadas(corpo: Any) -> list:
    return sorted((date.fromisoformat(d).isoformat() for d in corpo), reverse=True)


def _extrair_serie(corpo: Any) -> list:
    return [{"horas": int(p["horas"]), "valor": float(p["valor"])} for p in corpo]


def culturas(somente_cache: bool = False) -> Dict[str, Any]:
    """Culturas com zoneamento, da lista da própria Embrapa."""
    return _consultar("agritec", "culturas", TTL_CULTURAS, "/agritec/v2/culturas", None, _extrair_culturas,
                      somente_cache=somente_cache)


def _na_safra(plantio: date, safra: List[int]) -> bool:
    """Safra 2026/2027 = julho de 2026 a junho de 2027."""
    inicio, fim = safra
    if inicio == fim:
        return plantio.year == inicio
    return date(inicio, 7, 1) <= plantio <= date(fim, 6, 30)


def _na_janela(plantio: date, janela: dict) -> bool:
    dia, inicio, fim = [plantio.month, plantio.day], janela["inicio"], janela["fim"]
    # Janela que vira o ano (ex.: 21/11 a 10/01) tem início maior que o fim.
    return inicio <= dia <= fim if inicio <= fim else dia >= inicio or dia <= fim


def _riscos_na_data(plantio: date, janelas: List[dict]) -> List[dict]:
    """Menor risco publicado para a data, por ciclo e solo. ``None`` = fora da janela."""
    menor: Dict[Tuple[str, str], Optional[int]] = {}
    for j in janelas:
        if not _na_safra(plantio, j["safra"]):
            continue
        chave = (j["ciclo"], j["solo"])
        atual = menor.setdefault(chave, None)
        if _na_janela(plantio, j) and (atual is None or j["risco_pct"] < atual):
            menor[chave] = j["risco_pct"]
    return [{"ciclo": c, "solo": s, "menor_risco_pct": r} for (c, s), r in sorted(menor.items())]


def zarc(municipio: str, cultura_id: int, plantio: Optional[date] = None,
         somente_cache: bool = False) -> Dict[str, Any]:
    """Janelas de plantio do ZARC. Data, solo e ciclo são filtrados aqui, sem nova ida à Embrapa."""
    geo = _municipio(municipio)
    codigo = int(geo["codigo_ibge"])
    chave = f"zarc:{codigo}:{cultura_id}"
    itens = (("culturas", TTL_CULTURAS), (chave, TTL_ZARC))
    try:
        cultura = next((c for c in culturas(somente_cache)["dados"] if c["id"] == cultura_id), None)
        if cultura is None:
            raise AgroEntradaInvalida("Cultura não encontrada na lista de zoneamento da Embrapa.")
        r = _consultar("agritec", chave, TTL_ZARC, "/agritec/v2/zoneamento",
                       {"idCultura": cultura_id, "codigoIBGE": codigo, "risco": "todos"}, _extrair_zarc,
                       vazio_se_404=True, somente_cache=somente_cache)
    except AgroGastariaQuota:
        raise AgroGastariaQuota(_custo(*itens)) from None
    saida = {
        "municipio": geo["nome"], "codigo_ibge": codigo, "cultura": cultura,
        "janelas": r["dados"], "consultado_em": r["consultado_em"], "desatualizado": r["desatualizado"],
        "fonte": "Embrapa Agritec — Zoneamento Agrícola de Risco Climático (ZARC/MAPA)",
    }
    if r["desatualizado"]:
        saida["custo_atualizar"] = _custo(*itens)
    if plantio:
        riscos = _riscos_na_data(plantio, r["dados"])
        saida["plantio"] = {"data": plantio.isoformat(), "riscos": riscos,
                            "sem_dado_para_a_safra": not riscos}
    return saida


def clima(municipio: str) -> Dict[str, Any]:
    """Previsão da rodada mais recente, no ponto da grade de 0,25° mais próximo do município."""
    geo = _municipio(municipio)
    lon, lat = (round(v * 4) / 4 for v in geo["label_point"])
    # A lista de rodadas vale para todos os municípios: uma ida a cada 12 h.
    rodadas = _consultar("climapi", "clima:rodadas", TTL_CLIMA_RODADAS, "/climapi/v1/ncep-gfs/apcpsfc",
                         None, _extrair_rodadas)
    if not rodadas["dados"]:
        raise AgroIndisponivel("sem_rodada", "A Embrapa não tem previsão disponível agora.")
    rodada = rodadas["dados"][0]
    series = []
    for var, (nome, unidade) in VARIAVEIS_CLIMA.items():
        r = _consultar("climapi", f"clima:{var}:{rodada}:{lon}:{lat}", TTL_CLIMA_SERIE,
                       f"/climapi/v1/ncep-gfs/{var}/{rodada}/{lon}/{lat}", None, _extrair_serie)
        series.append({"variavel": var, "nome": nome, "unidade": unidade, "pontos": r["dados"]})
    return {
        "municipio": geo["nome"], "codigo_ibge": int(geo["codigo_ibge"]),
        "ponto": {"longitude": lon, "latitude": lat}, "rodada": rodada, "series": series,
        "consultado_em": rodadas["consultado_em"], "desatualizado": rodadas["desatualizado"],
        "fonte": "Embrapa ClimAPI, a partir do modelo GFS (NOAA). Não é informação oficial da NOAA.",
    }


def situacao() -> Dict[str, Any]:
    """Medição para a equipe. Diz se há credencial, nunca qual."""
    motivo = motivo_desligada()
    saida: Dict[str, Any] = {"ativa": motivo is None, "motivo": motivo, "ciclo": _ciclo(),
                             "orcamento": orcamento(), "teto_diario": teto_diario()}
    if motivo is None:
        with _estado() as con:
            por_api = dict(con.execute("SELECT api, SUM(n) FROM uso WHERE ciclo = ? GROUP BY api", (_ciclo(),)))
            hoje = con.execute("SELECT COALESCE(SUM(n), 0) FROM uso WHERE dia = ?", (_dia(),)).fetchone()[0]
            pausas = [a for (a,) in con.execute("SELECT api FROM disjuntor WHERE aberto_ate > ?", (_agora(),))]
            guardadas, ultima = con.execute("SELECT COUNT(*), MAX(obtido_em) FROM cache").fetchone()
        usadas = sum(por_api.values())
        saida.update(usadas=usadas, restantes=max(0, orcamento() - usadas), usadas_hoje=hoje,
                     por_api=por_api, em_pausa=pausas, respostas_guardadas=guardadas,
                     ultima_resposta_em=ultima and datetime.fromtimestamp(ultima, timezone.utc).isoformat(
                         timespec="seconds"))
    return saida
