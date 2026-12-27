"""Camadas do mapa em blocos (vector tiles), com cache e aviso de dado antigo. Protótipo.

Desligado por padrão: só GEO_CAMADAS_ATIVO=true liga. Nenhuma tela usa ainda e nenhuma
camada busca nada fora: a única registrada é a malha do IBGE que já está no projeto.
Desenho, limites e quando vale a pena: docs/GEO_CACHE_TILES.md.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

logger = logging.getLogger(__name__)

EXTENSAO = 4096          # unidades por bloco, padrão do formato
FOLGA = 64               # sobra em volta, para a borda não aparecer na emenda
CACHE_BYTES = 32 * 1024 * 1024
BLOCO_MAX_BYTES = 500 * 1024
TIPO = "application/vnd.mapbox-vector-tile"

Ponto = tuple[float, float]


class SemCamada(LookupError):
    """Desligado, camada desconhecida ou zoom fora do limite."""


class SemDado(RuntimeError):
    """A camada existe, mas ainda não há leitura boa."""


class BlocoGrande(RuntimeError):
    """O bloco passou do limite de tamanho."""


def ativo() -> bool:
    return os.environ.get("GEO_CAMADAS_ATIVO", "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Leitura:
    geojson: dict
    coletada_em: str
    data_base: Optional[str] = None   # None quando a fonte não informa
    antiga: bool = False              # a própria cópia já avisa que venceu


@dataclass
class Camada:
    id: str
    nome: str
    credito: str
    licenca: str
    pagina: str
    campos: tuple[str, ...]           # só estes saem no bloco
    chave: str                        # campo inteiro que identifica o registro
    ler: Callable[[], Leitura]
    validade_s: Optional[int] = None  # None: arquivo do projeto, muda só com publicação
    espera_s: int = 3600              # depois de falha
    zoom: tuple[int, int] = (4, 12)
    _trava: threading.Lock = field(default_factory=threading.Lock, repr=False)
    _pronta: Optional["_Pronta"] = field(default=None, repr=False)
    _lida_em: float = 0.0
    _falhou_em: Optional[float] = None

    def pronta(self) -> "_Pronta":
        """Última leitura boa. Relê quando vence; se falhar, segue com a anterior.

        ``ler`` tem de ser rápido (arquivo ou cópia local): quem pede o bloco espera por ele.
        """
        with self._trava:
            agora = time.time()
            vencida = self._pronta is None or (self.validade_s is not None and agora - self._lida_em > self.validade_s)
            segurar = self._falhou_em is not None and agora - self._falhou_em < self.espera_s
            if vencida and not segurar:
                try:
                    self._pronta, self._lida_em, self._falhou_em = _preparar(self, self.ler()), agora, None
                except Exception as exc:
                    self._falhou_em = agora
                    logger.warning("camada %s: leitura falhou (%s)", self.id, type(exc).__name__)
            if self._pronta is None:
                raise SemDado(self.id)
            return self._pronta

    def desatualizada(self) -> bool:
        return self._falhou_em is not None or (self._pronta is not None and self._pronta.antiga)


@dataclass(frozen=True)
class _Pronta:
    versao: str
    feicoes: list[tuple[int, dict[str, Any], list[list[list[Ponto]]], tuple[float, float, float, float]]]
    coletada_em: str
    data_base: Optional[str]
    antiga: bool


# --- Geometria -----------------------------------------------------------------

def _mercator(lon: float, lat: float) -> Ponto:
    """Posição no mundo, de 0 a 1."""
    s = math.sin(math.radians(max(-85.0511, min(85.0511, lat))))
    return lon / 360 + 0.5, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)


def _preparar(camada: Camada, leitura: Leitura) -> _Pronta:
    feicoes = []
    for f in leitura.geojson["features"]:
        g = f["geometry"]
        partes = {"Polygon": lambda: [g["coordinates"]], "MultiPolygon": lambda: g["coordinates"]}[g["type"]]()
        aneis = [[[_mercator(p[0], p[1]) for p in anel] for anel in parte] for parte in partes]
        xs = [p[0] for parte in aneis for p in parte[0]]
        ys = [p[1] for parte in aneis for p in parte[0]]
        props = {c: f["properties"][c] for c in camada.campos if f["properties"].get(c) is not None}
        feicoes.append((int(f["properties"][camada.chave]), props, aneis, (min(xs), min(ys), max(xs), max(ys))))
    if not feicoes:
        raise ValueError("camada vazia")
    corpo = json.dumps([camada.campos, leitura.data_base, leitura.geojson["features"]], sort_keys=True).encode()
    return _Pronta(hashlib.sha256(corpo).hexdigest()[:16], feicoes, leitura.coletada_em, leitura.data_base,
                   leitura.antiga)


def _recortar(anel: list[Ponto], menor: float, maior: float) -> list[Ponto]:
    """Sutherland-Hodgman nos quatro lados do quadrado [menor, maior]."""
    for eixo, limite, sinal in ((0, menor, 1), (0, maior, -1), (1, menor, 1), (1, maior, -1)):
        saida: list[Ponto] = []
        for i, b in enumerate(anel):
            a = anel[i - 1]
            dentro_a, dentro_b = (a[eixo] - limite) * sinal >= 0, (b[eixo] - limite) * sinal >= 0
            if dentro_a != dentro_b:
                t = (limite - a[eixo]) / (b[eixo] - a[eixo])
                saida.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if dentro_b:
                saida.append(b)
        anel = saida
        if not anel:
            break
    return anel


def _no_bloco(anel: list[Ponto], z: int, x: int, y: int, externo: bool) -> list[tuple[int, int]]:
    escala = 2 ** z * EXTENSAO
    pontos = [(p[0] * escala - x * EXTENSAO, p[1] * escala - y * EXTENSAO) for p in anel[:-1]]
    grade: list[tuple[int, int]] = []
    for p in _recortar(pontos, -FOLGA, EXTENSAO + FOLGA):
        q = (round(p[0]), round(p[1]))
        if not grade or grade[-1] != q:
            grade.append(q)
    while len(grade) > 1 and grade[0] == grade[-1]:
        grade.pop()
    area = sum(grade[i - 1][0] * q[1] - q[0] * grade[i - 1][1] for i, q in enumerate(grade))
    if len(grade) < 3 or area == 0:
        return []
    # O formato separa contorno (área positiva) de furo (negativa) pelo sentido.
    return grade if (area > 0) == externo else grade[::-1]


# --- Formato Mapbox Vector Tile 2.1 (protobuf) ---------------------------------

def _varint(n: int) -> bytes:
    saida = bytearray()
    while n > 0x7F:
        saida.append(n & 0x7F | 0x80)
        n >>= 7
    return bytes((*saida, n))


def _campo(numero: int, valor: int | bytes) -> bytes:
    if isinstance(valor, int):
        return _varint(numero << 3) + _varint(valor)
    return _varint(numero << 3 | 2) + _varint(len(valor)) + valor


def _zigzag(n: int) -> int:
    return n * 2 if n >= 0 else -n * 2 - 1


def _valor(v: Any) -> bytes:
    if isinstance(v, bool):
        return _campo(7, int(v))
    if isinstance(v, int):
        return _campo(6, _zigzag(v))
    return _campo(1, str(v).encode())


def _comandos(aneis: list[list[tuple[int, int]]]) -> Iterator[int]:
    cx = cy = 0
    for anel in aneis:
        for i, (px, py) in enumerate(anel):
            if i < 2:
                yield 1 << 3 | 1 if i == 0 else (len(anel) - 1) << 3 | 2
            yield _zigzag(px - cx)
            yield _zigzag(py - cy)
            cx, cy = px, py
        yield 1 << 3 | 7


def desenhar(camada: Camada, pronta: _Pronta, z: int, x: int, y: int) -> bytes:
    n, sobra = 2 ** z, FOLGA / EXTENSAO
    esq, topo, dir_, base = (x - sobra) / n, (y - sobra) / n, (x + 1 + sobra) / n, (y + 1 + sobra) / n
    chaves: dict[str, int] = {}
    valores: dict[bytes, int] = {}
    feicoes = b""
    for ident, props, partes, (x0, y0, x1, y1) in pronta.feicoes:
        if x1 < esq or x0 > dir_ or y1 < topo or y0 > base:
            continue
        aneis = []
        for parte in partes:
            externo = _no_bloco(parte[0], z, x, y, True)
            if externo:
                aneis += [externo, *filter(None, (_no_bloco(a, z, x, y, False) for a in parte[1:]))]
        if not aneis:
            continue
        marcas = b"".join(_varint(chaves.setdefault(k, len(chaves))) + _varint(valores.setdefault(_valor(v), len(valores)))
                          for k, v in props.items())
        feicoes += _campo(2, _campo(1, ident) + _campo(2, marcas) + _campo(3, 3)
                          + _campo(4, b"".join(map(_varint, _comandos(aneis)))))
    if not feicoes:
        return b""
    return _campo(3, _campo(15, 2) + _campo(1, camada.id.encode()) + feicoes
                  + b"".join(_campo(3, k.encode()) for k in chaves) + b"".join(_campo(4, v) for v in valores)
                  + _campo(5, EXTENSAO))


# --- Cache ---------------------------------------------------------------------

class Cache:
    """Guarda os blocos mais usados até um total de bytes. A versão faz parte da chave."""

    def __init__(self, limite: int) -> None:
        self.limite, self.usado, self.acertos, self.gerados = limite, 0, 0, 0
        self._itens: OrderedDict[tuple, bytes] = OrderedDict()
        self._trava = threading.Lock()

    def obter(self, chave: tuple, gerar: Callable[[], bytes]) -> bytes:
        # Uma geração por vez: pedidos em rajada não multiplicam o uso de processador.
        with self._trava:
            if chave in self._itens:
                self._itens.move_to_end(chave)
                self.acertos += 1
                return self._itens[chave]
            corpo = gerar()
            self.gerados += 1
            self._itens[chave] = corpo
            self.usado += len(corpo) + 200
            while self.usado > self.limite:
                self.usado -= len(self._itens.popitem(last=False)[1]) + 200
            return corpo


cache = Cache(CACHE_BYTES)


# --- Catálogo ------------------------------------------------------------------

def _ler_municipios() -> Leitura:
    dados = json.loads((Path(__file__).parent / "static/geo/to_municipios.geojson").read_text(encoding="utf-8"))
    return Leitura(dados, dados["_meta"]["gerado_em"])


CAMADAS = {c.id: c for c in (
    Camada(id="municipios", nome="Municípios do Tocantins", credito="IBGE, malha municipal",
           licenca="Termos do IBGE não lidos: a página responde 403",
           pagina="https://servicodados.ibge.gov.br/api/docs/malhas?versao=3",
           campos=("codigo_ibge", "nome"), chave="codigo_ibge", ler=_ler_municipios),
)}


def catalogo() -> dict[str, Any]:
    if not ativo():
        return {"ativa": False}
    saida = []
    for c in CAMADAS.values():
        item = {"id": c.id, "nome": c.nome, "credito": c.credito, "licenca": c.licenca, "pagina": c.pagina,
                "zoom_minimo": c.zoom[0], "zoom_maximo": c.zoom[1]}
        try:
            p = c.pronta()
        except SemDado:
            saida.append({**item, "situacao": "indisponivel"})
            continue
        saida.append({**item, "situacao": "desatualizada" if c.desatualizada() else "pronta",
                      "coletada_em": p.coletada_em, "data_base": p.data_base,
                      "blocos": f"/territorial/geo/{c.id}/{{z}}/{{x}}/{{y}}.mvt?v={p.versao}"})
    return {"ativa": True, "camadas": saida}


def bloco(ident: str, z: int, x: int, y: int, versao_pedida: str = "") -> tuple[bytes, dict[str, str]]:
    """(corpo, cabeçalhos). Corpo vazio: não há nada naquele pedaço do mapa."""
    camada = CAMADAS.get(ident) if ativo() else None
    if camada is None or not camada.zoom[0] <= z <= camada.zoom[1] or not (0 <= x < 2 ** z and 0 <= y < 2 ** z):
        raise SemCamada(ident)
    p = camada.pronta()
    corpo = cache.obter((ident, p.versao, z, x, y), lambda: desenhar(camada, p, z, x, y))
    if len(corpo) > BLOCO_MAX_BYTES:
        raise BlocoGrande(f"{ident}/{z}/{x}/{y}")
    antiga = camada.desatualizada()
    if antiga:
        guarda = "public, max-age=300"
    elif versao_pedida == p.versao:
        guarda = "public, max-age=31536000, immutable"
    else:
        guarda = "public, max-age=3600, stale-while-revalidate=86400, stale-if-error=604800"
    return corpo, {"Cache-Control": guarda, "ETag": f'"{p.versao}-{z}-{x}-{y}"',
                   "X-Camada-Situacao": "desatualizada" if antiga else "pronta", "X-Camada-Coletada-Em": p.coletada_em}
