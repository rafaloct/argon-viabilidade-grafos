"""Gera as camadas de pontos do mapa do município. Contrato e regras: ``src/pontos_mapa.py``.

Rodar uma ou mais: ``python -m scripts.pontos_mapa estacoes unidades``. Sem nome, roda todas.
Nenhuma fonte pede senha. Nome, CPF, CNPJ, processo, etnia e nome de comunidade não são pedidos nem guardados.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Callable, Iterable
from xml.etree import ElementTree

import httpx

from scripts.fontes import comum, deter, icmbio, queimadas
from src import codevasf_obras, pontos_mapa

Ponto = tuple[float, float]
TOLERANCIA = 0.02  # graus, cerca de 2 km: a malha do IBGE do projeto é simplificada
GEOFTP = "https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/localidades"


# --- Lugar ---------------------------------------------------------------------

def _dentro(p: Ponto, anel: list) -> bool:
    x, y = p
    sim = False
    for (x1, y1, *_), (x2, y2, *_) in zip(anel, anel[1:] + anel[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            sim = not sim
    return sim


def _poligonos(g: dict) -> list[list]:
    return [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]


def contem(g: dict, p: Ponto, folga: float = 0) -> bool:
    """Ponto na área, ou a até ``folga`` graus dela (testa oito direções)."""
    alvos = [p] + [(p[0] + folga * math.cos(a), p[1] + folga * math.sin(a))
                   for a in (k * math.pi / 4 for k in range(8)) if folga]
    return any(_dentro(q, pol[0]) and not any(_dentro(q, furo) for furo in pol[1:])
               for q in alvos for pol in _poligonos(g))


def malha() -> dict[str, dict]:
    d = json.loads((comum.RAIZ / "src/static/geo/to_municipios.geojson").read_text(encoding="utf-8"))
    return {str(f["properties"]["codigo_ibge"]): f["geometry"] for f in d["features"]}


def meio(g: dict) -> Ponto:
    """Meio da caixa da geometria: basta para saber em que quadrado de 11 km ela cai."""
    xs, ys = zip(*((q[0], q[1]) for pol in _poligonos(g) for q in pol[0]))
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def quadro(p: Ponto) -> Ponto:
    """Centro do quadrado onde o ponto cai. O ponto em si não é guardado."""
    return tuple(round((math.floor(c / pontos_mapa.LADO) + 0.5) * pontos_mapa.LADO, 2) for c in p)  # type: ignore[return-value]


# --- Montagem ------------------------------------------------------------------

def em_quadros(registros: Iterable[tuple[str, Ponto | None]], minimo: int = 1) -> dict[str, dict]:
    """(município, ponto) -> contagem por quadrado. Sem ponto, fora do município ou abaixo do mínimo: só no total."""
    areas, total, quadros = malha(), Counter(), defaultdict(Counter)
    for ibge, p in registros:
        total[ibge] += 1
        if p and contem(areas[ibge], p, TOLERANCIA):
            quadros[ibge][quadro(p)] += 1
    return {i: {"total": total[i], "itens": [{"lon": q[0], "lat": q[1], "n": n} for q, n in sorted(quadros[i].items())
                                              if n >= minimo]} for i in sorted(total)}


def em_pontos(registros: Iterable[tuple[str, Ponto | None, str, str]]) -> dict[str, dict]:
    """(município, ponto, nome, tipo). Ponto que não cai no município declarado fica só no total."""
    areas, saida = malha(), defaultdict(lambda: {"total": 0, "itens": []})
    for ibge, p, nome, tipo in registros:
        saida[ibge]["total"] += 1
        if p and contem(areas[ibge], p, TOLERANCIA):
            saida[ibge]["itens"].append({"lon": round(p[0], 4), "lat": round(p[1], 4), "nome": nome, "tipo": tipo})
    for m in saida.values():
        m["itens"].sort(key=lambda i: (i["tipo"], comum.norm(i["nome"])))
    return dict(sorted(saida.items()))


def camada(id_: str, municipios: dict, **campos) -> dict:
    return {"id": id_, "lido_em": comum.agora(), "municipios": municipios, **campos}


QUADRO = {"forma": "quadricula", "escala": "Cada quadrado tem cerca de 11 km de lado. O lugar exato não é mostrado."}
MINIMO = {"minimo": 3, "forma": "quadricula",
          "escala": "Cada quadrado tem cerca de 11 km de lado. Quadrado com menos de 3 não é desenhado."}


# --- Fontes --------------------------------------------------------------------

def _wfs(url: str, tipo: str, campos: str, filtro: str, **extra) -> list[dict]:
    for n in range(5):
        try:
            r = httpx.get(url, timeout=120, params={
                "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": tipo,
                "propertyName": campos, "CQL_FILTER": filtro, "outputFormat": "application/json", "count": 20000, **extra})
            r.raise_for_status()
            d = r.json()
            if len(d["features"]) >= 20000:
                raise SystemExit(f"resposta cortada: {tipo}")
            return d["features"]
        except (httpx.HTTPError, ValueError):
            if n == 4:
                raise
            time.sleep(4 * (n + 1))
    raise AssertionError


def ler_deter() -> dict:
    tabela, registros = comum.municipios(), []
    periodo = deter.meses(datetime.now(timezone(timedelta(hours=-3))).date())
    corte = ",".join(f"'{c}'" for c in sorted(deter.CORTE))
    for espaco, nome in deter.CAMADAS:
        geometria = "st_multi" if "cerrado" in nome else "geom"
        for de, ate in periodo:
            for f in _wfs(f"{deter.SERVICO}/{espaco}/{nome}/ows", f"{espaco}:{nome}", f"{geometria},municipality",
                          f"uf='TO' AND view_date>='{de}' AND view_date<'{ate}' AND classname IN ({corte})"):
                registros.append((comum.codigo(f["properties"]["municipality"], tabela), meio(f["geometry"])))
    ultimo = periodo[-1][1] - timedelta(days=1)
    return camada("deter", em_quadros(registros), grupo="trava", nome="INPE DETER", titulo="Avisos de desmatamento",
                  um="aviso", varios="avisos", pagina=deter.COMUM["pagina"], licenca=deter.COMUM["licenca"],
                  base=f"Imagens de {periodo[0][0]:%d/%m/%Y} a {ultimo:%d/%m/%Y}", **QUADRO,
                  limite="Aviso não é medida oficial, não diz se o corte tinha licença e não aponta responsável.")


def ler_embargos_ibama() -> dict:
    url = ("https://pamgia.ibama.gov.br/server/rest/services/01_Publicacoes_Bases/adm_embargos_ibama_a/MapServer/0/query")
    onde, registros = "uf='TO'", []
    quantos = comum.pedir(url, {"where": onde, "returnCountOnly": "true", "f": "json"})["count"]
    while len(registros) < quantos:
        d = comum.pedir(url, {"where": onde, "outFields": "cod_municipio", "returnGeometry": "true", "outSR": 4674,
                              "maxAllowableOffset": 0.01, "orderByFields": "objectid", "resultOffset": len(registros),
                              "resultRecordCount": 1000, "f": "json"})
        lote = d.get("features") or []
        if not lote:
            raise SystemExit("o IBAMA devolveu menos embargos que o total")
        for f in lote:
            aneis = (f.get("geometry") or {}).get("rings")
            registros.append((str(f["attributes"]["cod_municipio"]),
                              meio({"type": "Polygon", "coordinates": aneis}) if aneis else None))
    areas = malha()
    data = comum.pedir(url, {"where": "1=1", "f": "json", "outStatistics": json.dumps(
        [{"statisticType": "max", "onStatisticField": "dat_ult_alteracao", "outStatisticFieldName": "d"}])})
    ultima = datetime.fromtimestamp(data["features"][0]["attributes"]["d"] / 1000, timezone.utc)
    return camada("embargos-ibama", em_quadros((r for r in registros if r[0] in areas), 3), grupo="trava", nome="IBAMA",
                  titulo="Embargos do IBAMA", um="embargo", varios="embargos",
                  pagina="https://pamgia.ibama.gov.br/server/rest/services/01_Publicacoes_Bases/adm_embargos_ibama_a/MapServer",
                  licenca="não informada no serviço; crédito IBAMA/CENIMA", base=f"Base alterada até {ultima:%d/%m/%Y}", **MINIMO,
                  limite="O cadastro não diz se cada embargo ainda vale. Não aponta imóvel nem responsável.")


INDE = "https://geoservicos.inde.gov.br/geoserver/ICMBio/ows"


def ler_embargos_icmbio() -> dict:
    tabela = comum.municipios()
    fs = _wfs(INDE, "ICMBio:embargos_icmbio", "the_geom,municipio,uf", "uf='TO'")
    return camada("embargos-icmbio", em_quadros(
        ((comum.codigo(f["properties"]["municipio"], tabela), meio(f["geometry"]) if f["geometry"] else None) for f in fs), 3),
        grupo="trava", nome="ICMBio", titulo="Embargos do ICMBio", um="embargo", varios="embargos",
        pagina="https://www.gov.br/icmbio/pt-br/dados-icmbio/dados_geoespaciais/"
               "mapa-tematico-e-dados-geoestatisticos-das-unidades-de-conservacao-federais",
        licenca="sem restrição de acesso declarada no serviço; crédito ICMBio",
        base=f"Serviço lido em {date.today():%d/%m/%Y}; a camada não traz data", **MINIMO,
        limite="São embargos em unidades federais. O cadastro não diz se cada um ainda vale nem aponta responsável.")


def _na_unidade(uc: dict, municipio: dict) -> Ponto | None:
    """Um ponto dentro da unidade e do município, perto do meio da parte comum."""
    xs, ys = zip(*(q for pol in _poligonos(municipio) for q in pol[0]))
    passo, comuns = 0.02, []
    for i in range(int((max(xs) - min(xs)) / passo) + 1):
        for k in range(int((max(ys) - min(ys)) / passo) + 1):
            p = (min(xs) + i * passo, min(ys) + k * passo)
            if contem(municipio, p) and contem(uc, p):
                comuns.append(p)
    if not comuns:
        return None
    m = (sum(p[0] for p in comuns) / len(comuns), sum(p[1] for p in comuns) / len(comuns))
    return min(comuns, key=lambda p: (p[0] - m[0]) ** 2 + (p[1] - m[1]) ** 2)


def ler_unidades() -> dict:
    tabela, areas, registros = comum.municipios(), malha(), []
    for f in _wfs(INDE, "ICMBio:limiteucsfederais_a", "the_geom,nome_uc,municipio,grupo", "uf LIKE '%TOCANTINS%'"):
        p = f["properties"]
        for m in re.findall(r"([^,()]+?)\s*\(TO\)", p["municipio"] or ""):
            ibge = comum.codigo(m, tabela)
            registros.append((ibge, _na_unidade(f["geometry"], areas[ibge]), icmbio.nome(p["nome_uc"]), p["grupo"].capitalize()))
    return camada("unidades", em_pontos(registros), grupo="trava", nome="ICMBio", titulo="Unidades de conservação federais",
                  um="unidade", varios="unidades", forma="ponto",
                  pagina="https://www.gov.br/icmbio/pt-br/acesso-a-informacao/dados-abertos",
                  licenca="sem restrição de acesso declarada no serviço; crédito ICMBio", base=f"Camada de {icmbio.CAMADA_DE}",
                  escala="O ponto fica no meio da parte da unidade que está no município. Não é o limite dela.",
                  limite="Não inclui unidade do estado nem da prefeitura. Não diz se um imóvel está dentro.")


def _csv(url: str) -> list[dict]:
    r = httpx.get(url, timeout=90)
    r.raise_for_status()
    texto = r.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto), delimiter=";" if ";" in texto.splitlines()[0] else ","))


def _num(v: str) -> float:
    return float(v.replace(",", "."))


def ler_indigenas() -> dict:
    linhas = [r for r in _csv(f"{GEOFTP}/localidades_indigenas_2022/Arquivos_vetoriais/LI/csv/BR/BR_LIs_CD2022_20250919.csv")
              if r["CD_UF"] == "17" and r["OCORRENCIA"] == "1"]  # o IBGE conta só a primeira ocorrência
    return camada("indigenas", em_quadros(((r["CD_MUNIC"], (_num(r["LONG"]), _num(r["LAT"]))) for r in linhas), 3),
                  grupo="trava", nome="IBGE", titulo="Localidades indígenas", um="localidade", varios="localidades",
                  pagina=f"{GEOFTP}/localidades_indigenas_2022/", licenca="dado público do IBGE, com citação da fonte",
                  base="Censo 2022, arquivo corrigido em 19/09/2025", **MINIMO,
                  limite="Localidade não é terra indígena. Projeto que afete o lugar pode pedir consulta: quem responde é a FUNAI.")


def ler_quilombolas() -> dict:
    linhas = _csv(f"{GEOFTP}/localidades_quilombolas_2022/Arquivos_vetoriais/csv/UF/TO_LQs_CD2022_100724.csv")
    return camada("quilombolas", em_quadros(((r["CD_MUNIC"], (_num(r["Long_d"]), _num(r["Lat_d"]))) for r in linhas), 3),
                  grupo="trava", nome="IBGE", titulo="Localidades quilombolas", um="localidade", varios="localidades",
                  pagina=f"{GEOFTP}/localidades_quilombolas_2022/", licenca="dado público do IBGE, com citação da fonte",
                  base="Censo 2022, arquivo de 10/07/2024", **MINIMO,
                  limite="Não é certificação nem título. Projeto que afete o lugar pode pedir consulta: quem responde é a "
                         "Fundação Palmares e o INCRA.")


def ler_queimadas() -> dict:
    tabela, registros = comum.municipios(), []
    fim = date.today().replace(day=1) - timedelta(days=1)
    for mes in range(1, fim.month + 1):
        texto = io.TextIOWrapper(io.BytesIO(queimadas.baixar(queimadas._do_mes(fim.year, mes))), "utf-8", newline="")
        for r in csv.DictReader(texto):
            if r["satelite"] == queimadas.SATELITE and comum.norm(r["estado"]) == "tocantins":
                registros.append((comum.codigo(r["municipio"], tabela), (float(r["lon"]), float(r["lat"]))))
    if not registros:
        raise SystemExit("nenhum foco no estado: conferir o arquivo")
    return camada("queimadas", em_quadros(registros), grupo="lugar", nome="INPE Queimadas", titulo="Focos de queimada",
                  um="foco", varios="focos", pagina="https://data.inpe.br/queimadas/dados-abertos/",
                  licenca="CC BY-SA 4.0; crédito INPE, Programa Queimadas. Contagem por quadrado feita aqui.",
                  base=f"Janeiro a {queimadas.MESES[fim.month - 1]} de {fim.year}, satélite de referência", **QUADRO,
                  limite="Foco não é incêndio nem área queimada, e não diz a causa.")


def _cortado(nome: str, tabela: dict[str, str]) -> str:
    """Código do IBGE. O cadastro da ANA corta o nome perto de 20 letras: aí vale o único que começa igual."""
    inteiros = [n for n in tabela if n.startswith(comum.norm(nome))] if len(nome) >= 18 else []
    return tabela[inteiros[0]] if len(inteiros) == 1 else comum.codigo(nome, tabela)


def ler_estacoes() -> dict:
    """Inventário aberto da ANA. O serviço com senha (HidroWeb) não é usado aqui."""
    r = httpx.get("https://telemetriaws1.ana.gov.br/ServiceANA.asmx/HidroInventario", timeout=90, params={
        **dict.fromkeys(("codEstDE", "codEstATE", "tpEst", "nmEst", "nmRio", "codSubBacia", "codBacia", "nmMunicipio",
                         "sgResp", "sgOper", "telemetrica"), ""), "nmEstado": "TOCANTINS"})
    r.raise_for_status()
    tabela, tipos, registros = comum.municipios(), {"1": "Rio", "2": "Chuva"}, []
    for t in ElementTree.fromstring(r.content).iter("Table"):
        e = {c.tag: (c.text or "").strip() for c in t}
        if e["nmEstado"] != "TOCANTINS" or e["Operando"] not in {"0", "1"}:
            raise SystemExit(f"estação fora do esperado: {e.get('Codigo')}")
        if e["Operando"] == "1":
            registros.append((_cortado(e["nmMunicipio"], tabela), (float(e["Longitude"]), float(e["Latitude"])),
                              icmbio.nome(e["Nome"]), tipos[e["TipoEstacao"]]))
    return camada("estacoes", em_pontos(registros), grupo="lugar", nome="ANA", titulo="Estações de chuva e de rio",
                  um="estação", varios="estações", forma="ponto", pagina="https://www.snirh.gov.br/hidroweb/",
                  licenca="não informada pelo serviço; crédito ANA", base=f"Cadastro lido em {date.today():%d/%m/%Y}",
                  escala="O ponto é a coordenada da estação no cadastro da ANA.",
                  limite="Estação em operação pode estar sem enviar dado. Não diz se há água disponível.")


def ler_obras() -> dict:
    """Obras da CODEVASF no Obrasgov.br. O ponto da fonte erra: só entra o que cai no município que a obra cita."""
    por_codigo = {int(c): n for c, n in ((m["codigo_ibge"], m["nome"]) for m in json.loads(
        (comum.RAIZ / "src/static/geo/to_centroides.json").read_text(encoding="utf-8"))["municipios"])}
    codigo = {n: str(c) for c, n in por_codigo.items()}
    registros, K = [], codevasf_obras
    with httpx.Client(timeout=60) as cliente:
        base = str(cliente.get(f"{K.BASE_URL}/data-atualizacao").raise_for_status().json()["data_ultima_atualizacao"])[:10]
        for p in [p for p in K._paginas(cliente, "projeto-investimento", uf_principal="TO") if K._papel(p)]:
            r = cliente.get(f"{K.BASE_URL}/geometria", params={"id_projeto_investimento": p["id_projeto_investimento"],
                                                                "incluir_geometria_wkt": "true", "pagina": 1, "tamanho_da_pagina": 50})
            r.raise_for_status()
            gs = r.json()["data"]
            obra = K.montar_obra(p, gs, [], [], por_codigo)
            for nome in obra["municipios"]:
                achados = [q for g in gs if g.get("cod_ibge") == int(codigo[nome]) and (q := ponto_wkt(g.get("geometria_wkt")))]
                registros.append((codigo[nome], achados[0] if achados else None, obra["nome"] or "Obra sem nome", ", ".join(obra["tipos"])))
    return camada("obras", em_pontos(registros), grupo="lugar", nome="CODEVASF, no Obrasgov.br", titulo="Obras da CODEVASF",
                  um="obra", varios="obras", forma="ponto", pagina=K.DOCUMENTACAO_URL, licenca="ODbL 1.0; crédito Obrasgov.br",
                  base=f"Obrasgov.br de {'/'.join(reversed(base.split('-')))}",
                  escala="O ponto é o do cadastro da obra, quando cai no município que ela cita. Obra longa tem um ponto só.",
                  limite="Obra cadastrada não é obra entregue. Obra para o estado todo não entra.")


def ponto_wkt(wkt: str | None) -> Ponto | None:
    """Só POINT. Linha e área ficam de fora: um ponto no meio delas seria invenção."""
    if not wkt or not wkt.strip().upper().startswith("POINT"):
        return None
    x, y = wkt[wkt.index("(") + 1:wkt.index(")")].split()[:2]
    return float(x), float(y)


LEITORES: dict[str, Callable[[], dict]] = {
    "deter": ler_deter, "embargos-ibama": ler_embargos_ibama, "embargos-icmbio": ler_embargos_icmbio,
    "unidades": ler_unidades, "indigenas": ler_indigenas, "quilombolas": ler_quilombolas, "queimadas": ler_queimadas,
    "estacoes": ler_estacoes, "obras": ler_obras,
}


def main(ids: list[str]) -> None:
    for i in ids or LEITORES:
        d = pontos_mapa.conferir(LEITORES[i]())
        destino = pontos_mapa.PASTA / f"{i}.json"
        destino.write_text(json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8")
        ms = d["municipios"].values()
        no_mapa = sum(x.get("n", 1) for m in ms for x in m["itens"])
        print(f"{i}: {sum(m['total'] for m in ms)} registros em {len(ms)} municípios; {no_mapa} no mapa; {d['base']}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
