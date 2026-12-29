"""As quatro consultas que o MCP e o resto do sistema usam. Toda resposta diz a situação; leitura traz a origem."""

from __future__ import annotations

from typing import Any, Optional

from src.transparencia import CONFIRMADA, SISTEMAS, SITUACOES, achar, norm, registro
from src.transparencia.adaptadores import ADAPTADORES, POR_PAGINA_MAX, RECURSOS, limpar
from src.transparencia.cliente import Cliente, FalhaPortal

_NAO_ACHADO = {"situacao": "municipio_desconhecido", "motivo": "Não é o nome nem o código do IBGE de um dos 139 municípios do Tocantins."}


def _resumo(ibge: object, m: dict) -> dict[str, Any]:
    return {"codigo_ibge": int(str(ibge)), "nome": m["nome"], "situacao": m["situacao"], "sistemas": [SISTEMAS[s] for s in m["sistemas"]]}


def listar_municipios(situacao: str = "", sistema: str = "") -> dict[str, Any]:
    if situacao and situacao not in SITUACOES:
        return {"situacao": "filtro_invalido", "motivo": f"Use uma destas situações: {', '.join(SITUACOES)}."}
    s = norm(sistema)
    if s and s not in {norm(x) for x in (*SISTEMAS, *SISTEMAS.values())}:
        return {"situacao": "filtro_invalido", "motivo": f"Use um destes sistemas: {', '.join(SISTEMAS.values())}."}
    d = registro()
    achados = [_resumo(i, m) for i, m in d["municipios"].items() if (not situacao or m["situacao"] == situacao)
               and (not s or s in {norm(x) for x in m["sistemas"]} | {norm(SISTEMAS[x]) for x in m["sistemas"]})]
    return {"situacao": "ok", "conferido_em": d["conferido_em"], "total": len(achados), "municipios": sorted(achados, key=lambda x: norm(x["nome"]))}


def obter_info_portal(municipio: str) -> dict[str, Any]:
    m = achar(municipio)
    if m is None:
        return dict(_NAO_ACHADO)
    api = m.get("api")
    return {**_resumo(m["codigo_ibge"], m), "motivo": m["motivo"], "portal": m["portal"], "evidencias": m["evidencias"],
            "conferido_em": registro()["conferido_em"], "api": None if not api else {
                "sistema": SISTEMAS[api["adaptador"]], "documentacao": api["documentacao"],
                "recursos": {r: RECURSOS[r] for r in ADAPTADORES[api["adaptador"]].recursos(m)},
                "rotas": {r["rota"]: {"metodo": r["metodo"], "fixos": r.get("fixos", {}), "parametros": r["parametros"]} for r in api["rotas"].values()}}}


def _sem_api(m: dict) -> dict[str, Any]:
    return {**_resumo(m["codigo_ibge"], m), "motivo": m["motivo"], "portal": m["portal"]}


async def consultar_dados_abertos(c: Cliente, municipio: str, recurso: str, ano: Optional[int] = None, pagina: int = 1,
                                  por_pagina: int = 15, abertas: bool = False) -> dict[str, Any]:
    m = achar(municipio)
    if m is None:
        return dict(_NAO_ACHADO)
    if m["situacao"] != CONFIRMADA:
        return _sem_api(m)
    adaptador = ADAPTADORES[m["api"]["adaptador"]]
    tem = adaptador.recursos(m)
    if recurso not in tem:
        return {**_resumo(m["codigo_ibge"], m), "situacao": "recurso_nao_documentado", "recursos": tem,
                "motivo": "A documentação deste portal não descreve esse recurso."}
    try:
        r = await adaptador.consultar(c, m, recurso, ano=ano, pagina=max(1, pagina), por_pagina=min(max(1, por_pagina), POR_PAGINA_MAX), abertas=abertas)
    except FalhaPortal as exc:
        return {**_resumo(m["codigo_ibge"], m), "situacao": "falha_no_portal", "recurso": recurso, "motivo": str(exc)}
    except (KeyError, TypeError, ValueError, AttributeError):
        return {**_resumo(m["codigo_ibge"], m), "situacao": "falha_no_portal", "recurso": recurso,
                "motivo": "o portal respondeu fora do formato documentado"}
    return {**_resumo(m["codigo_ibge"], m), "situacao": "ok", "recurso": recurso, "ano": ano, "somente_abertas": abertas, "pagina": pagina, **r}


async def chamar_endpoint_customizado(c: Cliente, municipio: str, rota: str, parametros: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Só rota de leitura que está no registro daquele município, com os parâmetros que a documentação lista."""
    m = achar(municipio)
    if m is None:
        return dict(_NAO_ACHADO)
    if m["situacao"] != CONFIRMADA:
        return _sem_api(m)
    achada = next((r for r in m["api"]["rotas"].values() if r["rota"] == rota.strip().strip("/")), None)
    if achada is None:
        return {**_resumo(m["codigo_ibge"], m), "situacao": "rota_nao_documentada", "rotas": sorted({r["rota"] for r in m["api"]["rotas"].values()}),
                "motivo": "Só chamamos rota de leitura descrita na documentação deste portal, fora as que trazem dado de pessoa."}
    parametros = dict(parametros or {})
    fora = sorted(set(parametros) - set(achada["parametros"]))
    if fora:
        return {**_resumo(m["codigo_ibge"], m), "situacao": "parametro_nao_documentado", "motivo": f"Fora da documentação: {', '.join(fora)}.",
                "parametros": achada["parametros"]}
    try:
        dados, origem = await ADAPTADORES[m["api"]["adaptador"]].pedir(c, m, achada, parametros)
    except FalhaPortal as exc:
        return {**_resumo(m["codigo_ibge"], m), "situacao": "falha_no_portal", "motivo": str(exc)}
    return {**_resumo(m["codigo_ibge"], m), "situacao": "ok", "origem": origem, "dados": limpar(dados)}
