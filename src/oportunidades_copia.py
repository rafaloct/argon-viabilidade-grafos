"""Cópia em disco da lista de oportunidades, com apagamento automático.

A lista traz nome e CNPJ de quem recebeu emenda ou convênio, como publicados pelas
fontes. Por isso a cópia tem prazo: **30 dias** a contar da leitura de cada fonte
(decisão do Rafael, 28/12/2026). A configuração pode encurtar o prazo, nunca esticar.

Serve para o servidor voltar de uma publicação já com a lista, sem esperar as fontes.
O vencido é apagado ao iniciar, a cada gravação e de hora em hora, mesmo sem visita e
mesmo com as fontes fora do ar.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

RETENCAO_DIAS = 30
PASTA_PADRAO = Path("/app/estado")   # volume que sobrevive à publicação
VERSAO = 1
_trava = threading.Lock()


def caminho() -> Optional[Path]:
    """Onde fica a cópia. Sem volume e sem caminho configurado, não há cópia."""
    pedido = os.environ.get("OPORTUNIDADES_COPIA_PATH", "").strip()
    if pedido:
        return Path(pedido)
    return PASTA_PADRAO / "oportunidades.json" if PASTA_PADRAO.is_dir() else None


def ativa() -> bool:
    desligada = os.environ.get("OPORTUNIDADES_COPIA_ATIVA", "1").strip().lower() in {"0", "false", "no", "off"}
    return not desligada and caminho() is not None


def retencao() -> timedelta:
    """Prazo em vigor: o configurado, entre 1 e 30 dias."""
    try:
        dias = int(os.environ.get("OPORTUNIDADES_COPIA_RETENCAO_DIAS", "") or RETENCAO_DIAS)
    except ValueError:
        dias = RETENCAO_DIAS
    return timedelta(days=min(max(dias, 1), RETENCAO_DIAS))


def _no_prazo(lido_em: str) -> bool:
    idade = datetime.now(timezone.utc) - datetime.fromisoformat(lido_em)
    # Data no futuro não tem prazo confiável: conta como vencida.
    return timedelta(days=-1) < idade < retencao()


def _abrir(arq: Path) -> dict:
    """Leituras guardadas por fonte. Arquivo ilegível ou de outra versão é erro."""
    d = json.loads(arq.read_text(encoding="utf-8"))
    if d["versao"] != VERSAO:
        raise ValueError("versão desconhecida")
    return {o: (p["status"], p["itens"], p["lido_em"]) for o, p in d["partes"].items()}


def _escrever(arq: Path, partes: dict) -> None:
    provisorio = arq.with_name(arq.name + ".novo")
    corpo = {"versao": VERSAO, "retencao_dias": retencao().days,
             "partes": {o: {"status": s, "itens": i, "lido_em": ts} for o, (s, i, ts) in partes.items()}}
    with open(os.open(provisorio, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(corpo, f, ensure_ascii=False)
    os.replace(provisorio, arq)


def _apagar(arq: Path) -> None:
    arq.unlink(missing_ok=True)
    arq.with_name(arq.name + ".novo").unlink(missing_ok=True)


def gravar(partes: dict) -> None:
    """Guarda as leituras no prazo. Falha ao gravar nunca derruba a lista."""
    if not ativa():
        return
    arq = caminho()
    with _trava:
        try:
            boas = {o: p for o, p in partes.items() if _no_prazo(p[2])}
            _escrever(arq, boas) if any(p[1] for p in boas.values()) else _apagar(arq)
        except (OSError, TypeError, ValueError) as exc:
            logger.warning("cópia das oportunidades não foi gravada (%s)", type(exc).__name__)


def apagar_vencidas() -> int:
    """Apaga do disco as leituras fora do prazo; devolve quantas. Desligada, apaga tudo."""
    arq = caminho()
    if arq is None:
        return 0
    with _trava:
        try:
            arq.with_name(arq.name + ".novo").unlink(missing_ok=True)
            if not arq.exists():
                return 0
            try:
                partes = _abrir(arq)
                boas = {o: p for o, p in partes.items() if ativa() and _no_prazo(p[2])}
            except (ValueError, KeyError, TypeError, AttributeError):
                partes, boas = {"ilegivel": None}, {}   # sem data legível não dá para provar o prazo
            if not any(p[1] for p in boas.values()):
                _apagar(arq)
            elif len(boas) < len(partes):
                _escrever(arq, boas)
            n = len(partes) - len(boas)
            if n:
                logger.info("cópia das oportunidades: %d leitura(s) vencida(s) apagada(s)", n)
            return n
        except OSError as exc:
            logger.error("cópia vencida das oportunidades não foi apagada (%s)", type(exc).__name__)
            return 0


def ler() -> dict:
    """Leituras guardadas e ainda no prazo, por fonte. Apaga antes o que venceu."""
    apagar_vencidas()
    if not ativa():
        return {}
    try:
        return {o: p for o, p in _abrir(caminho()).items() if _no_prazo(p[2])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def situacao() -> dict:
    """Prazo e datas, sem nenhum item: para conferir de fora que o apagamento vale."""
    dias = retencao().days
    datas = [p[2] for p in ler().values() if p[1]]
    apaga = (datetime.fromisoformat(min(datas)) + retencao()).isoformat(timespec="seconds") if datas else None
    return {"ativa": ativa(), "retencao_dias": dias, "leituras": len(datas), "proximo_apagamento": apaga}
