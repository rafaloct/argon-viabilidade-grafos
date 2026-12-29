"""Descobre o sistema de cada prefeitura lendo os próprios portais. Quem chama é ``scripts/transparencia/descobrir.py``.

Nome igual em outro estado existe na Megasoft (Crixás e Maurilândia são também de Goiás): sem a UF e o nome, não vale.
"""

from __future__ import annotations

import asyncio
import html
import re
from typing import Any, Optional
from urllib.parse import urlsplit

from src.transparencia import norm
from src.transparencia.adaptadores import BarcoDigital, rotas_openapi, situacao_por_sistemas
from src.transparencia.cliente import Cliente, FalhaPortal

_DOC_NUCLEOGOV = "/cidadao/outras_informacoes/acesso_automatizado"
_RECURSO_NUCLEOGOV = {"estrutura_organizacional": "estrutura", "ouvidoria": "ouvidoria", "licitacoes": "licitacoes",
                      "licitacoes_mg": "licitacoes", "licitacoes_cnt": "licitacoes"}
_MARCAS = {"megasoft": r"[a-z0-9-]+\.megasofttransparencia\.com\.br", "7focus": r"[a-z0-9-]+\.7focus\.inf\.br", "govweb": r"themes/govweb/",
           "prodata": r"[a-z0-9.-]*prodata(?:web)?\.(?:inf\.br|[a-z]+\.to\.gov\.br)"}


def enderecos(nome: str) -> list[str]:
    """Os nomes de domínio possíveis: inteiro e, se houver, sem o “do Tocantins”."""
    inteiro = norm(nome)
    curto = re.sub(r"d[oe]tocantins$", "", inteiro)
    return [inteiro] + ([curto] if curto != inteiro else [])


def ler_doc_nucleogov(pagina: str, host: str) -> dict[str, dict]:
    """Rotas da página “Acesso automatizado”: ação obrigatória e parâmetros, como a tabela os descreve."""
    texto = re.sub(r"<script.*?</script>", "", pagina, flags=re.S)
    if "X-NucleoGov-Services" not in texto:
        return {}
    rotas = {}
    partes = re.split(rf"https://{re.escape(host)}/api/([a-z_]+)", texto)
    for rota, corpo in zip(partes[1::2], partes[2::2]):
        celulas = [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", linha, re.S)]
                   for linha in re.findall(r"<tr[^>]*>(.*?)</tr>", corpo, re.S)]
        nomes = [c[0] for c in celulas if c and re.fullmatch(r"[a-z_]+", c[0])]
        acao = next((re.search(r'fixo: "([a-z_]+)"', c[1]) for c in celulas if len(c) > 1 and c[0] == "acao"), None)
        rotas[_RECURSO_NUCLEOGOV.get(rota, rota)] = {
            "rota": rota, "metodo": "GET", "fixos": {"acao": acao.group(1)} if acao else {}, "parametros": [n for n in nomes if n != "acao"]}
    return rotas


def ler_barco(pagina: str, nome: str) -> Optional[tuple[str, str]]:
    """(base da API, título) que o portal da Barco Digital entrega ao navegador; só se o título for desta prefeitura."""
    base = re.search(r'"VITE_API":"(https://[a-z0-9.-]+\.barcodigital\.com\.br/api)/?"', pagina)
    titulo = re.search(r'"VITE_APP_TITULO":"([^"]+)"', pagina)
    if not base or not titulo or enderecos(nome)[-1] not in norm(titulo.group(1)):
        return None
    return base.group(1), titulo.group(1)


def e_da_cidade(config: Any, nome: str) -> bool:
    """A configuração pública da Megasoft diz a cidade e a UF. As duas têm de bater."""
    if not isinstance(config, dict) or config.get("uf") != "TO":
        return False
    cidade = re.sub(r"\s*-?\s*to\s*$", "", str(config.get("cidade") or ""), flags=re.I)
    site = urlsplit(str(config.get("linkDoSiteDoOrgao") or "")).hostname or ""
    return norm(cidade) in enderecos(nome) or re.sub(r"^www\.|\.to\.gov\.br$", "", site) in enderecos(nome)


async def _megasoft(c: Cliente, base: str, nome: str) -> bool:
    try:
        config, _, _ = await c.json("GET", f"{base}/api/configuracao/carregamento-inicial")
    except FalhaPortal:
        return False
    # A resposta também traz token de navegação e dado do responsável. Só a cidade é usada, e nada é guardado.
    c._memoria.clear()
    return e_da_cidade(config, nome)


async def descobrir(c: Cliente, nome: str) -> Optional[dict[str, Any]]:
    """O registro de um município, ou nulo se nenhum endereço abriu (a queda do portal não apaga o que já se sabia)."""
    paginas: dict[str, str] = {}
    alvos = [f"https://{p}{e}.to.gov.br" for e in enderecos(nome) for p in ("", "transparencia.", "acessoainformacao.")]
    for url, texto in zip(alvos, await asyncio.gather(*[
            c.pagina(u + (_DOC_NUCLEOGOV if "acessoainformacao." in u else "/")) for u in alvos])):
        if texto:
            paginas[url] = texto
    megas = [f"https://{e}.megasofttransparencia.com.br" for e in enderecos(nome)]
    mega = next((u for u, sim in zip(megas, await asyncio.gather(*[_megasoft(c, u, nome) for u in megas])) if sim), None)
    if not paginas and not mega:
        return None

    api, sistemas, evidencias, portal = None, [], [], next(iter(paginas), mega)
    for url, texto in paginas.items():
        host = urlsplit(url).hostname or ""
        if host.startswith("acessoainformacao."):
            rotas = ler_doc_nucleogov(texto, host)
            if rotas and api is None:
                api = {"adaptador": "nucleogov", "base": f"{url}/api", "documentacao": url + _DOC_NUCLEOGOV, "rotas": rotas}
                portal = url
                sistemas.append("nucleogov")
                evidencias.append(f"{url}{_DOC_NUCLEOGOV} descreve a API")
            continue
        if api is None and (barco := ler_barco(texto, nome)):
            api = {"adaptador": "barco_digital", "base": barco[0], "documentacao": url + BarcoDigital.DOCUMENTACAO, "rotas": BarcoDigital.ROTAS}
            portal = url
            sistemas.append("barco_digital")
            evidencias.append(f"{url} se apresenta como “{barco[1]}” na Barco Digital")
        if api is None and (contrato := re.search(r'"url_api_swagger"\s*:\s*"(https://[^"]+)"', texto)):
            api = await _swagger(c, contrato.group(1).replace("\\/", "/"))
            if api:
                portal = url
                sistemas.append("swagger")
                evidencias.append(f"{url} aponta o contrato da API")
        for ident, marca in _MARCAS.items():
            achado = re.search(marca, texto)
            if achado and ident not in sistemas and not (ident == "megasoft" and mega):
                sistemas.append(ident)
                evidencias.append(f"{url} aponta para {achado.group(0)}" if ident != "govweb" else f"{url} usa o tema GovWeb")
    if mega:
        sistemas.append("megasoft")
        evidencias.append(f"{mega} responde como {nome}, TO")
        portal = portal if api else mega
    situacao, motivo = situacao_por_sistemas(sistemas, api)
    return {"nome": nome, "situacao": situacao, "motivo": motivo, "portal": portal, "sistemas": sistemas, "evidencias": evidencias, "api": api}


async def _swagger(c: Cliente, url: str) -> Optional[dict]:
    try:
        contrato, _, _ = await c.json("GET", url)
    except FalhaPortal:
        return None
    rotas = rotas_openapi(contrato) if isinstance(contrato, dict) else {}
    servidor = next((s.get("url", "") for s in contrato.get("servers", [])), "") if isinstance(contrato, dict) else ""
    raiz = f"https://{urlsplit(url).netloc}"
    base = servidor if servidor.startswith(raiz) else raiz + (servidor or (contrato.get("basePath") or "") if isinstance(contrato, dict) else "")
    return {"adaptador": "swagger", "base": base.rstrip("/"), "documentacao": url, "rotas": rotas} if rotas else None
