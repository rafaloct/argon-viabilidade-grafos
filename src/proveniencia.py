"""Grava camada pública com a origem de cada registro (proposta 023, não aplicada).

Nenhuma rota usa este módulo. Ele recebe a conexão pronta e não lê variável de ambiente:
quem quiser gravar precisa abrir a conexão de propósito. Desenho: docs/GEO_PROVENIENCIA.md.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Iterable, Optional

SRID = 4674  # SIRGAS 2000


@dataclass(frozen=True)
class Registro:
    chave: str
    propriedades: dict[str, Any]
    geometria: Optional[dict] = None   # GeoJSON, em SIRGAS 2000
    codigo_ibge: Optional[int] = None


@dataclass(frozen=True)
class Coleta:
    fonte_id: str
    url: str
    coletada_em: datetime
    arquivo: bytes = field(repr=False)
    data_base: Optional[date] = None

    def __post_init__(self) -> None:
        if self.coletada_em.tzinfo is None:
            raise ValueError("hora da coleta sem fuso")


def impressao(r: Registro) -> str:
    """Mesma informação, mesmo código, em qualquer ordem de campos."""
    corpo = {"chave": r.chave, "ibge": r.codigo_ibge, "geometria": r.geometria, "propriedades": r.propriedades}
    texto = json.dumps(corpo, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(texto.encode()).hexdigest()


def gravar(conn, coleta: Coleta, registros: Iterable[Registro], *, queda_maxima: float = 0.2) -> dict[str, int]:
    """Grava uma coleta completa, tudo ou nada. Repetir a mesma coleta não duplica registro.

    Registro que sumiu da fonte é encerrado, não apagado. Se sumirem mais que ``queda_maxima``
    dos vigentes, nada é gravado: costuma ser arquivo cortado, e não mudança real.
    """
    lista = list(registros)
    if not lista:
        raise ValueError("coleta sem registro: use registrar_falha")
    if len({r.chave for r in lista}) != len(lista):
        raise ValueError("chave repetida na mesma coleta")
    with conn.transaction():
        # A trava na fonte faz duas gravações da mesma camada esperarem a vez.
        fonte = conn.execute("SELECT campos_permitidos FROM fontes_publicas.fonte WHERE id = %s FOR UPDATE",
                             (coleta.fonte_id,)).fetchone()
        if fonte is None:
            raise ValueError(f"fonte sem cadastro: {coleta.fonte_id}")
        extras = {c for r in lista for c in r.propriedades} - set(fonte[0])
        if extras:
            raise ValueError(f"campo não permitido para a fonte: {sorted(extras)}")
        vigentes = dict(conn.execute(
            "SELECT chave_na_fonte, sha256_registro FROM fontes_publicas.feicao"
            " WHERE fonte_id = %s AND encerrada_por IS NULL", (coleta.fonte_id,)).fetchall())
        novos = {r.chave: impressao(r) for r in lista}
        sumiram = vigentes.keys() - novos.keys()
        if len(sumiram) > queda_maxima * len(vigentes):
            raise ValueError(f"sumiram {len(sumiram)} de {len(vigentes)} registros: conferir a fonte")
        cid = conn.execute(
            "INSERT INTO fontes_publicas.coleta (fonte_id, url, coletada_em, data_base, sha256_arquivo,"
            " tamanho_bytes, registros, situacao) VALUES (%s, %s, %s, %s, %s, %s, %s, 'completa') RETURNING id",
            (coleta.fonte_id, coleta.url, coleta.coletada_em, coleta.data_base,
             hashlib.sha256(coleta.arquivo).hexdigest(), len(coleta.arquivo), len(lista))).fetchone()[0]
        iguais = [k for k, h in novos.items() if vigentes.get(k) == h]
        mudaram = [k for k, h in novos.items() if k in vigentes and vigentes[k] != h]
        conn.execute("UPDATE fontes_publicas.feicao SET ultima_coleta_id = %s"
                     " WHERE fonte_id = %s AND encerrada_por IS NULL AND chave_na_fonte = ANY(%s)",
                     (cid, coleta.fonte_id, iguais))
        conn.execute("UPDATE fontes_publicas.feicao SET encerrada_por = %s"
                     " WHERE fonte_id = %s AND encerrada_por IS NULL AND chave_na_fonte = ANY(%s)",
                     (cid, coleta.fonte_id, [*mudaram, *sumiram]))
        pular = set(iguais)
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO fontes_publicas.feicao (fonte_id, chave_na_fonte, coleta_id, ultima_coleta_id,"
                " codigo_ibge, propriedades, sha256_registro, geom) VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s,"
                f" extensions.ST_SetSRID(extensions.ST_GeomFromGeoJSON(%s), {SRID}))",
                [(coleta.fonte_id, r.chave, cid, cid, r.codigo_ibge, json.dumps(r.propriedades, ensure_ascii=False),
                  novos[r.chave], json.dumps(r.geometria) if r.geometria else None)
                 for r in lista if r.chave not in pular])
    return {"coleta": cid, "iguais": len(iguais), "mudaram": len(mudaram),
            "novos": len(lista) - len(iguais) - len(mudaram), "encerrados": len(sumiram)}


def registrar_falha(conn, fonte_id: str, url: str, em: datetime, erro: BaseException) -> int:
    """Guarda só o tipo do erro: a mensagem pode trazer endereço com chave."""
    with conn.transaction():
        return conn.execute(
            "INSERT INTO fontes_publicas.coleta (fonte_id, url, coletada_em, situacao, motivo)"
            " VALUES (%s, %s, %s, 'falhou', %s) RETURNING id", (fonte_id, url, em, type(erro).__name__)).fetchone()[0]
