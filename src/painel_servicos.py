"""Como estão os serviços e a captação de cada fonte, com prova: última leitura válida, versão e histórico.

Abre junto com a saúde das fontes (``FONTES_SAUDE_ATIVO=true``). Nunca vai à fonte: lê o que o servidor já guarda.
Só o banco e o bucket são consultados, com prazo curto e no máximo uma vez por minuto, por mais gente que abra a tela.

Regra da tela: o que não foi medido não ganha selo bom. Desligado, velho e falhando aparecem com esse nome.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Optional

import httpx

from src import (
    __version__,
    commit_publicado,
    conab_referencias,
    db,
    fomento_sources,
    fontes_oficiais,
    fontes_saude,
    opportunities_feed,
    r2,
    tesouro_capag,
    transferegov_convenios,
)
from src.transparencia import leituras

logger = logging.getLogger(__name__)

GUARDA_S = 60
PRAZO_S = 4.0
EVENTOS = 5
PASTA_PADRAO = Path("/app/estado")   # volume que sobrevive à publicação
INICIO = datetime.now(timezone.utc)
SEM_AGENDA = "Sem leitura automática: entra por atualização do sistema."

_trava = threading.Lock()
_grupo = ThreadPoolExecutor(max_workers=4, thread_name_prefix="painel")
_pronto: dict[str, Any] = {"em": 0.0, "dados": None}
_memoria: dict[str, Any] = {}

_ERROS = {
    "ConnectError": "a fonte não respondeu", "ConnectTimeout": "a fonte demorou demais", "ReadTimeout": "a fonte demorou demais",
    "ReadError": "a conexão caiu no meio da leitura", "RemoteProtocolError": "a conexão caiu no meio da leitura",
    "OSError": "não foi possível guardar o arquivo",
}


def _iso(quando: datetime) -> str:
    return quando.astimezone(timezone.utc).isoformat(timespec="seconds")


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def traduzir(erro: Optional[str]) -> str:
    """Erro técnico em português simples. O que não conhecemos não é copiado: pode trazer endereço."""
    erro = erro or ""
    if erro.startswith("HTTP "):
        codigo = erro[5:8]
        return (f"a fonte recusou a leitura (código {codigo})" if codigo in {"401", "403", "429"}
                else f"a fonte está com erro (código {codigo})" if codigo.startswith("5")
                else f"o endereço da fonte mudou ou saiu do ar (código {codigo})")
    return _ERROS.get(erro, "a resposta da fonte veio diferente do esperado" if erro else "a fonte não respondeu ou recusou a leitura")


def _sha(dados: Any) -> str:
    return hashlib.sha256(json.dumps(dados, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:12]


def _fonte(ident: str, nome: str, estado: str, **mais: Any) -> dict[str, Any]:
    vazio = {"titulo": "", "lida_em": None, "proxima": None, "proxima_texto": "", "registros": None, "unidade": "",
             "versao": "", "base": "", "erro": "", "aviso": ""}
    return {"id": ident, "nome": nome, "estado": estado, **vazio, **mais}


# --- Fontes --------------------------------------------------------------------

_versao_feed: dict[str, tuple[str, str]] = {}


def _radar() -> list[dict[str, Any]]:
    nomes = {"transferegov": "Transferegov", "transferegov_programas": "Programas do Transferegov",
             "portal_transparencia": "Portal da Transparência", "doe_to": "Diário Oficial do Estado"}
    c = opportunities_feed._oportunidades_cache
    fontes = opportunities_feed.get_feed_status()["fontes"]
    partes, saida = c["partes"] or {}, []
    for ident, nome in nomes.items():
        f = fontes.get(ident)
        if f is None:
            saida.append(_fonte(ident, nome, "sem_leitura", aviso="O app acabou de subir e ainda não terminou a primeira leitura."))
            continue
        if f["status"] in {"sem_chave", "nao_configurado"}:
            saida.append(_fonte(ident, nome, "desligada", aviso="Leitura não configurada neste servidor."))
            continue
        falhou = f["status"] != "ok"
        prazo = c["reler_em"] if falhou else c["expires_at"]
        proxima = _agora() + timedelta(seconds=max(0.0, prazo - time.monotonic()))
        comum = {"proxima": _iso(proxima), "proxima_texto": "Conferida de hora em hora, ou quando alguém abre o Radar."}
        if falhou:
            # A hora guardada é a da tentativa. A última boa sai do histórico, se houver.
            saida.append(_fonte(ident, nome, "falhando", erro=traduzir(None), **comum))
            continue
        lida = f["atualizado_em"]
        velha = _agora() - datetime.fromisoformat(lida) > timedelta(seconds=fontes_saude.FEED_VALIDADE_S)
        if ident in partes and _versao_feed.get(ident, ("",))[0] != lida:
            _versao_feed[ident] = (lida, _sha(partes[ident][1]))
        saida.append(_fonte(ident, nome, "desatualizada" if velha else "em_dia", lida_em=lida, registros=f["itens"],
                            unidade="itens na tela", versao=_versao_feed.get(ident, ("", ""))[1], **comum))
    return saida


@lru_cache(maxsize=None)
def _sha_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()[:12]


def _gravadas() -> list[dict[str, Any]]:
    """Fontes que vêm em arquivo dentro do sistema. Desligada também entra, sem número."""
    ligadas, saida = {d["id"] for d in fontes_oficiais.ligadas()}, []
    for caminho in sorted(fontes_oficiais.PASTA.glob("*.json")):
        d = fontes_oficiais._ler(caminho)
        if d is None:
            continue
        ident, titulo = d["id"], d["titulo"]
        if ident not in ligadas:
            saida.append(_fonte(ident, d["nome"], "desligada", titulo=titulo, aviso="Não ligada neste servidor."))
            continue
        if d["situacao"] != "lida":
            saida.append(_fonte(ident, d["nome"], "sem_leitura", titulo=titulo, erro=d["motivo"], proxima_texto=SEM_AGENDA))
            continue
        vence = datetime.fromisoformat(d["lido_em"]) + timedelta(days=int(d["validade_dias"]))
        antiga = d.get("base_antiga") is True
        saida.append(_fonte(
            ident, d["nome"], "desatualizada" if antiga or _agora() > vence else "em_dia", titulo=titulo, lida_em=d["lido_em"],
            proxima_texto=SEM_AGENDA, registros=sum(1 for v in d["municipios"].values() if v), unidade="municípios com registro",
            versao=_sha_arquivo(caminho), base=d["base"],
            aviso="A própria fonte não publica base mais nova por este caminho." if antiga
            else f"Vale até {vence:%d/%m/%Y}; depois disso aparece como desatualizada."))
    return saida


def _capag() -> dict[str, Any]:
    if not tesouro_capag.ativa():
        return _fonte("capag", "CAPAG", "desligada", aviso="Não ligada neste servidor.")
    d = tesouro_capag.consultar()
    return _fonte("capag", "CAPAG", "desatualizada" if d["pode_haver_mais_nova"] else "em_dia", proxima_texto=SEM_AGENDA,
                  registros=len(d["municipios"]), unidade="municípios", versao=tesouro_capag._dados()["sha256"][:12],
                  base=f"Posição de {datetime.fromisoformat(d['posicao']):%d/%m/%Y}",
                  aviso="O arquivo guarda a data da posição, não a hora da leitura.")


def _conab() -> list[dict[str, Any]]:
    saida = []
    manifesto = conab_referencias._manifesto()["fontes"] if conab_referencias.ativa() else {}
    for ident, f in conab_referencias.FONTES.items():
        comum = {"titulo": f.titulo}
        if not conab_referencias.ativa():
            saida.append(_fonte(f"conab_{ident}", "CONAB", "desligada", aviso="Não ligada neste servidor.", **comum))
            continue
        e = manifesto.get(ident, {})
        verificado, falhou = e.get("verificado_em"), bool(e.get("falhou_em"))
        if verificado:
            vence = datetime.fromisoformat(verificado) + timedelta(seconds=f.intervalo_s)
            comum.update(lida_em=verificado, registros=e.get("registros"), unidade="registros", versao=e.get("sha256", "")[:12],
                         base=f"Dado até {e['data_base']}" if e.get("data_base") else "")
            # O ciclo passa a cada 6 h: só depois de uma volta inteira perdida a leitura está atrasada.
            estado = "falhando" if falhou else "desatualizada" if _agora() > vence + timedelta(hours=6) else "em_dia"
            if not falhou:
                comum["proxima"] = _iso(max(vence, _agora()))
        else:
            estado = "falhando" if falhou else "sem_leitura"
        saida.append(_fonte(f"conab_{ident}", "CONAB", estado, erro=traduzir(e.get("erro")) if falhou else "",
                            proxima_texto="O sistema confere a cada 6 horas; depois de falha, antes disso.", **comum))
    return saida


def _copias() -> list[dict[str, Any]]:
    nomes = {"obras CODEVASF": ("Obras da CODEVASF", "obras"), "compras PNCP": ("Compras abertas do PNCP", "compras")}
    saida = []
    for c in fontes_saude.COPIAS:
        nome, unidade = nomes.get(c.nome, (c.nome, "registros"))
        titulo = "Só na tela da equipe"
        if not c.ativa():
            saida.append(_fonte(c.nome, nome, "desligada", titulo=titulo, aviso="Não ligada neste servidor."))
            continue
        d = c.ler()
        velha = d is not None and c.idade_s(d) > c.validade_s
        estado = "falhando" if c.falhou_em else "sem_leitura" if d is None else "desatualizada" if velha else "em_dia"
        listas = [v for v in (d or {}).values() if isinstance(v, list)]
        saida.append(_fonte(
            c.nome, nome, estado, titulo=titulo, lida_em=_iso(datetime.fromisoformat(d["coletado_em"])) if d else None,
            proxima=_iso(datetime.fromtimestamp(c.falhou_em + c.espera_s, timezone.utc)) if c.falhou_em else None,
            proxima_texto="Só lê quando alguém da equipe abre a tela dela.", registros=max(map(len, listas), default=None),
            unidade=unidade, versao=_sha(d) if d else "", erro=traduzir(c.motivo) if c.falhou_em else ""))
    return saida


def _sob_pedido() -> list[dict[str, Any]]:
    """Fontes lidas na hora em que alguém abre a ficha. Sem pedido, não há o que afirmar."""
    pedidos = [v["payload"] for v in list(fomento_sources._bcb_sicor_cache.values())]
    boas = [p for p in pedidos if p.get("disponivel") and not p.get("stale_cache")]
    texto = "Lê quando alguém abre a ficha do município."
    sicor = _fonte("sicor", "Banco Central (SICOR)", "sem_pedido" if not pedidos else "em_dia" if len(boas) == len(pedidos) else "falhando",
                   proxima_texto=texto, registros=len(boas) if pedidos else None, unidade="municípios lidos nas últimas 24 h",
                   lida_em=max((p["atualizado_em"] for p in boas if p.get("atualizado_em")), default=None),
                   erro=f"{len(pedidos) - len(boas)} de {len(pedidos)} municípios sem resposta na última leitura"
                   if len(boas) < len(pedidos) else "",
                   aviso="" if pedidos else "Ninguém abriu uma ficha desde que o app subiu.")
    if not transferegov_convenios.ativo():
        return [sicor, _fonte("convenios", "Convênios do Transferegov", "desligada", aviso="Não ligada neste servidor.")]
    lidos = [p.stat().st_mtime for p in transferegov_convenios._arquivo("x").parent.glob("*.json")]
    falhas = len(transferegov_convenios._falhou_em)
    return [sicor, _fonte(
        "convenios", "Convênios do Transferegov", "falhando" if falhas else "em_dia" if lidos else "sem_pedido", proxima_texto=texto,
        lida_em=_iso(datetime.fromtimestamp(max(lidos), timezone.utc)) if lidos else None, registros=len(lidos) or None,
        unidade="municípios guardados", erro=f"{falhas} município(s) sem resposta na última leitura" if falhas else "",
        aviso="" if lidos or falhas else "Ninguém abriu uma ficha desde que o app subiu.")]


def _prefeituras() -> dict[str, Any]:
    """Os portais das prefeituras, como uma fonte só: o retrato mostrado na ficha e quando ele será relido."""
    ident, nome, titulo = "prefeituras", "Portais das prefeituras", "Licitações e transparência, na ficha do município"
    if not leituras.ativa():
        return _fonte(ident, nome, "desligada", titulo=titulo, aviso="Não ligada neste servidor.")
    d, sozinha = leituras.atual(), leituras.atualiza_sozinha()
    if not d["lido_em"]:
        return _fonte(ident, nome, "sem_leitura", titulo=titulo)
    lido, recursos = datetime.fromisoformat(d["lido_em"]), [r for m in d["municipios"].values() for r in m.values()]
    com_dado = sum(1 for m in d["municipios"].values() if any(r.get("total") for r in m.values()))
    falhas = sum(1 for m in d["municipios"].values() if any(r["erro"] for r in m.values()))
    # Um portal fora do ar não derruba os outros: só vira "falhando" se a rodada inteira falhou.
    tudo_falhou = bool(recursos) and all(r["erro"] for r in recursos)
    # O servidor confere de hora em hora: a leitura do dia pode sair até uma hora depois.
    prazo = timedelta(hours=26) if sozinha else leituras.VALIDADE
    proxima = lido + timedelta(seconds=leituras.DIA_S)
    return _fonte(
        ident, nome, "falhando" if tudo_falhou else "desatualizada" if _agora() - lido > prazo else "em_dia", titulo=titulo,
        lida_em=None if tudo_falhou else d["lido_em"], registros=com_dado, unidade=f"de {len(d['municipios'])} municípios com dado",
        versao=_sha({i: {r: [x.get("total"), x.get("abertas"), x.get("sessoes")] for r, x in m.items()} for i, m in d["municipios"].items()}),
        proxima=_iso(max(proxima, _agora())) if sozinha else None,
        proxima_texto="Uma vez por dia, em segundo plano." if sozinha else SEM_AGENDA,
        erro=f"{falhas} município(s) com parte sem resposta na última leitura" if falhas else "")


# --- Serviços ------------------------------------------------------------------

def _servico(ident: str, nome: str, estado: str, detalhe: str, **mais: Any) -> dict[str, Any]:
    return {"id": ident, "nome": nome, "estado": estado, "detalhe": detalhe, "ms": None, **mais}


def _app() -> dict[str, Any]:
    commit = commit_publicado.atual() or ""
    return _servico("app", "Aplicativo", "no_ar", f"Versão {__version__}" + (f", publicação {commit[:7]}." if commit else "."),
                    desde=_iso(INICIO))


def _medir(ident: str, nome: str, pede: Callable[[], Any], bom: str, ruim: str) -> dict[str, Any]:
    """Uma ida e volta de verdade, com prazo. O erro técnico só diz o tipo no registro."""
    inicio = time.monotonic()
    pedido = _grupo.submit(pede)
    try:
        detalhe = pedido.result(timeout=PRAZO_S)
        return _servico(ident, nome, "no_ar", detalhe if isinstance(detalhe, str) else bom, ms=round((time.monotonic() - inicio) * 1000))
    except Exception as exc:  # noqa: BLE001 - serviço fora do ar é resposta, não erro da tela
        pedido.cancel()
        logger.warning("painel: %s fora (%s)", ident, type(exc).__name__)
        return _servico(ident, nome, "fora", ruim)


def _banco() -> dict[str, Any]:
    cliente = db.get_client()
    if cliente is None:
        return _servico("banco", "Banco de dados", "desligada", "Não configurado neste servidor.")
    return _medir("banco", "Banco de dados", lambda: cliente.select("projects", {"select": "id", "limit": "1"}) and None,
                  "Respondeu a uma leitura de teste.", "Não respondeu. Salvar e abrir projeto podem falhar.")


def _bucket() -> dict[str, Any]:
    balde = r2.do_ambiente()
    if balde is None:
        return _servico("arquivos", "Guarda de arquivos", "desligada", "Não configurada neste servidor.")
    return _medir("arquivos", "Guarda de arquivos", lambda: balde.lista("painel/") and None,
                  "Respondeu a uma leitura de teste.", "Não respondeu. Os documentos ainda são gerados, mas a cópia guardada pode faltar.")


def _fila() -> dict[str, Any]:
    ident, nome = "filas", "Fila de captação"
    if os.environ.get("CAPTACAO_ATIVA", "").strip().lower() not in {"1", "true", "yes", "on"}:
        return _servico(ident, nome, "desligada", "Não ligada. Hoje cada fonte é lida pelo próprio aplicativo, sem fila.")
    banco = db.get_service_role_client()
    if banco is None:
        return _servico(ident, nome, "fora", "Ligada, mas sem acesso ao banco.")

    def pede() -> str:
        s = banco.rpc("captacao_situacao")
        return f"{int(s['na_fila'])} na fila; {int(s['desistiu'])} pararam depois de cinco falhas."
    return _medir(ident, nome, pede, "", "Ligada, mas a fila não respondeu.")


# --- Histórico -----------------------------------------------------------------

def _caminho() -> Optional[Path]:
    pedido = os.environ.get("PAINEL_HISTORICO_PATH", "").strip()
    if pedido:
        return Path(pedido)
    return PASTA_PADRAO / "painel.json" if PASTA_PADRAO.is_dir() else None


def _abrir() -> dict[str, Any]:
    arq = _caminho()
    if arq is None:
        return _memoria.setdefault("h", {"versao": 1, "desde": _iso(_agora()), "itens": {}})
    try:
        h = json.loads(arq.read_text(encoding="utf-8"))
        if h["versao"] == 1 and isinstance(h["itens"], dict):
            return h
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"versao": 1, "desde": _iso(_agora()), "itens": {}}


def _anotar(h: dict[str, Any], item: dict[str, Any]) -> None:
    """Uma linha nova só quando muda a leitura, a versão ou o estado. Sem mudança, nada cresce."""
    chaves = ("estado", "lida_em", "registros", "versao", "erro") if "lida_em" in item else ("estado", "desde")
    novo = {k: item.get(k) for k in chaves if item.get(k) not in (None, "")}
    guardado = h["itens"].setdefault(item["id"], {"boa": None, "eventos": []})
    # O que muda a cada consulta (contagem de vencidos, erro contado) não abre linha.
    marca = [novo.get(k) for k in ("estado", "lida_em", "versao", "desde")]
    ultimo = guardado["eventos"][0] if guardado["eventos"] else None
    if ultimo is None or [ultimo.get(k) for k in ("estado", "lida_em", "versao", "desde")] != marca:
        guardado["eventos"] = [{"em": _iso(_agora()), **novo}, *guardado["eventos"]][:EVENTOS]
        h["mudou"] = True
    if item.get("lida_em"):
        guardado["boa"] = {k: item.get(k) for k in ("lida_em", "registros", "versao")}
    elif guardado["boa"] and item["estado"] in {"falhando", "sem_leitura"} and "lida_em" in item:
        item["lida_em"] = guardado["boa"]["lida_em"]
        item["aviso"] = item["aviso"] or "A última leitura válida é a que está escrita aqui; a tentativa mais nova falhou."
    item["historico"] = guardado["eventos"]


def _historico(itens: list[dict[str, Any]]) -> str:
    h = _abrir()
    for i in itens:
        _anotar(h, i)
    mudou, arq = h.pop("mudou", False), _caminho()
    if mudou and arq is not None:
        try:
            provisorio = arq.with_name(f"{arq.name}.{os.getpid()}.novo")
            provisorio.write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
            os.replace(provisorio, arq)
        except OSError as exc:
            logger.warning("painel: histórico não gravado (%s)", type(exc).__name__)
    return h["desde"]


# --- Painel --------------------------------------------------------------------

def _seguro(monta: Callable[[], Any], nome: str) -> list[dict[str, Any]]:
    """Uma parte com erro não derruba as outras nem some: aparece sem leitura."""
    try:
        r = monta()
        return r if isinstance(r, list) else [r]
    except Exception as exc:  # noqa: BLE001
        logger.warning("painel: %s não montou (%s)", nome, type(exc).__name__)
        return [_fonte(nome.lower(), nome, "sem_leitura", aviso="O painel não conseguiu ler a situação desta fonte.")]


def painel() -> dict[str, Any]:
    if not fontes_saude.ativo():
        return {"ativa": False}
    with _trava:
        if _pronto["dados"] is None or time.monotonic() - _pronto["em"] > GUARDA_S:
            fontes = [f for monta, nome in ((_radar, "Radar"), (_conab, "CONAB"), (_gravadas, "Fontes oficiais"), (_capag, "CAPAG"),
                                            (_sob_pedido, "Banco Central (SICOR)"),
                                            (_prefeituras, "Portais das prefeituras"), (_copias, "Cópias da equipe")) for f in _seguro(monta, nome)]
            servicos = [_app(), *(p.result() for p in [_medidores.submit(f) for f in (_banco, _bucket, _fila)])]
            desde = _historico([*servicos, *fontes])
            contagem: dict[str, int] = {}
            for f in fontes:
                contagem[f["estado"]] = contagem.get(f["estado"], 0) + 1
            _pronto.update(em=time.monotonic(), dados={
                "ativa": True, "conferido_em": _iso(_agora()), "historico_desde": desde,
                "historico_guardado": _caminho() is not None, "servicos": servicos, "contagem": contagem, "fontes": fontes})
        return _pronto["dados"]


# Separado de _grupo: quem mede espera por uma tarefa de lá, e no mesmo grupo poderia travar.
_medidores = ThreadPoolExecutor(max_workers=3, thread_name_prefix="painel-mede")


def registrar() -> None:
    """Chamado de hora em hora: o histórico não depende de alguém abrir a tela."""
    try:
        painel()
    except Exception as exc:  # noqa: BLE001
        logger.warning("painel: registro não feito (%s)", type(exc).__name__)
