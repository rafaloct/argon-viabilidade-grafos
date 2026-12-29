"""Um adaptador por sistema. Cada um conhece só as rotas que a documentação pública do próprio portal descreve."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Optional

from src.transparencia import API_PENDENTE, CONFIRMADA, SISTEMAS
from src.transparencia.cliente import Cliente, FalhaPortal

RECURSOS = {
    "licitacoes": "Licitações e outros processos de compra", "contratos": "Contratos", "dispensas": "Dispensas e inexigibilidades",
    "convenios": "Convênios", "leis": "Leis municipais", "estrutura": "Órgãos e unidades", "ouvidoria": "Manifestações na ouvidoria",
}
POR_PAGINA_MAX = 50

# Só estes campos saem. Nome, CPF, telefone, e-mail, fornecedor e fiscal ficam no portal.
_CAMPOS = {
    "licitacoes": ("numero", "ano", "modalidade", "situacao", "orgao", "data_publicacao", "data_abertura", "data_julgamento",
                   "data_homologacao", "descricao", "objeto", "valor", "valor_vencedor_total"),
    "dispensas": ("numero", "ano", "modalidade", "situacao", "orgao", "data_publicacao", "objeto", "valor"),
    "contratos": ("numero", "ano", "tipo", "orgao", "data_inicio", "data_fim", "valor"),
    "convenios": ("numero_convenio", "ano", "orgao", "objeto", "tipo_vinculo", "situacao", "vigencia", "valor_global_estimado",
                  "valor_repasse", "valor_creditado", "porcentagem_execucao"),
    "leis": ("numero", "ano", "data", "descricao", "situacao"),
    "estrutura": ("unidade_nome", "horario", "base_juridica_nome"),
}
_PESSOAL = re.compile(r"(^|_)(cpf|cnpj|rg|nome_social|e?_?mail|telefones?|phones?|celular|whatsapp|endereco|address|cep|zipcode|responsavel|gestor|"
                      r"fiscal|fornecedor|servidor|pessoa|beneficiario|credor|usuario|senha|password|token|foto|assinatura)(_|$)", re.I)
_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_CONTATO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\(\d{2}\)\s?\d{4,5}-?\d{4}")


def limpar(x: Any) -> Any:
    """Tira de uma resposta crua o que identifica pessoa."""
    if isinstance(x, dict):
        return {k: limpar(v) for k, v in x.items() if not _PESSOAL.search(str(k))}
    if isinstance(x, list):
        return [limpar(v) for v in x]
    return _CONTATO.sub("[contato removido]", _CPF.sub("[cpf removido]", x)) if isinstance(x, str) else x


def _nome(v: Any) -> Any:
    """Órgão, modalidade e situação às vezes vêm como objeto: só o nome interessa."""
    if not isinstance(v, dict):
        return v
    pessoa = v.get("pessoa")
    return v.get("nome") or (pessoa.get("nome") if isinstance(pessoa, dict) else None)


def recortar(recurso: str, linha: dict) -> dict:
    return limpar({c: _nome(linha[c]) for c in _CAMPOS[recurso] if linha.get(c) not in (None, "")})


def dia(v: object) -> Optional[date]:
    """Data de dd/mm/aaaa ou aaaa-mm-dd, com ou sem hora."""
    for formato, tam in (("%Y-%m-%d", 10), ("%d/%m/%Y", 10)):
        try:
            return datetime.strptime(str(v or "")[:tam], formato).date()
        except ValueError:
            continue
    return None


class Adaptador:
    id = ""
    cabecalhos: dict[str, str] = {}

    def recursos(self, m: dict) -> list[str]:
        return [r for r in (m.get("api") or {}).get("rotas", {}) if r in RECURSOS]

    async def pedir(self, c: Cliente, m: dict, rota: dict, filtros: dict) -> tuple[Any, dict]:
        """A resposta crua de uma rota do registro e de onde ela veio."""
        url, metodo = f"{m['api']['base']}/{rota['rota']}", rota["metodo"]
        valores = {**filtros, **rota.get("fixos", {})}
        dados, lido_em, memoria = await c.json(metodo, url, cabecalhos=self.cabecalhos,
                                               **({"corpo": valores} if metodo == "POST" else {"params": valores}))
        return dados, {"sistema": SISTEMAS[self.id], "url": url, "documentacao": m["api"]["documentacao"], "lido_em": lido_em,
                       "da_memoria": memoria}

    async def consultar(self, c: Cliente, m: dict, recurso: str, *, ano: Optional[int], pagina: int, por_pagina: int,
                        abertas: bool) -> dict:
        raise NotImplementedError


class NucleoGov(Adaptador):
    """A documentação de cada portal exige este cabeçalho e lista as rotas dele, que mudam de um município para outro."""

    id = "nucleogov"
    cabecalhos = {"X-NucleoGov-Services": "true"}

    async def consultar(self, c, m, recurso, *, ano, pagina, por_pagina, abertas):
        rota = m["api"]["rotas"][recurso]
        aceita, filtros = set(rota.get("parametros", [])), {}
        querido = {"limit": f"{(pagina - 1) * por_pagina},{por_pagina}", **({"ano": ano} if ano else {}), **({"abertas": 1} if abertas else {})}
        if recurso == "licitacoes":
            fora = [k for k in querido if k not in aceita and k != "limit"]
            if fora:
                raise FalhaPortal("a documentação deste portal não descreve esse filtro")
            filtros = {k: v for k, v in querido.items() if k in aceita}
        dados, origem = await self.pedir(c, m, rota, filtros)
        if recurso == "ouvidoria":
            if not isinstance(dados, dict) or not isinstance(dados.get("total"), int):
                raise FalhaPortal("o portal respondeu fora do formato documentado")
            return {"total": dados["total"], "registros": [], "origem": origem,
                    "aviso": "Sem período informado, o portal conta o ano anterior inteiro."}
        if isinstance(dados, dict) and dados.get("error"):
            raise FalhaPortal("o sistema por trás do portal falhou")
        if isinstance(dados, list):
            # Lista solta não traz total. Vazia não prova que não exista registro.
            return {"total": len(dados) if dados and recurso == "estrutura" else None, "origem": origem,
                    "registros": [recortar(recurso, x) for x in dados[(pagina - 1) * por_pagina:pagina * por_pagina]],
                    "aviso": "" if dados else "O portal respondeu sem registros. Não prova que não existam."}
        return {"total": int(dados["total"]), "registros": [recortar(recurso, x) for x in dados["dados"]], "origem": origem, "aviso": ""}


class BarcoDigital(Adaptador):
    """API REST pública, sem credencial, descrita em ``/cidadao/acesso_automatizado`` de cada portal."""

    id = "barco_digital"
    DOCUMENTACAO = "/cidadao/acesso_automatizado"
    # Só consulta e só o que não é de pessoa: folha, diárias, dívida ativa, segurados e fiscais ficam de fora de propósito.
    ROTAS = {
        "licitacoes": {"rota": "publico/transparencia/licitacao", "metodo": "POST", "parametros": ["ano", "situacao_id", "page", "per_page"]},
        "contratos": {"rota": "publico/transparencia/contratos", "metodo": "GET", "parametros": ["ano", "page", "per_page"]},
        "dispensas": {"rota": "publico/transparencia/dispensa", "metodo": "GET", "parametros": ["ano", "page", "per_page"]},
        "convenios": {"rota": "publico/transparencia/convenios", "metodo": "GET", "parametros": ["page", "per_page"]},
        "leis": {"rota": "publico/transparencia/lei", "metodo": "GET", "parametros": ["ano", "page", "per_page"]},
        "licitacoes_situacoes": {"rota": "publico/transparencia/licitacao/situacoes", "metodo": "GET", "parametros": []},
        "licitacoes_modalidades": {"rota": "publico/transparencia/licitacao/modalidades", "metodo": "GET", "parametros": []},
        "siconfi_rgf": {"rota": "publico/transparencia/siconfi/rgf", "metodo": "GET", "parametros": ["ano", "periodo"]},
        "siconfi_rreo": {"rota": "publico/transparencia/siconfi/rreo", "metodo": "GET", "parametros": ["ano", "periodo"]},
    }

    async def consultar(self, c, m, recurso, *, ano, pagina, por_pagina, abertas):
        rota = m["api"]["rotas"][recurso]
        filtros: dict[str, Any] = {"page": pagina, "per_page": por_pagina}
        if ano:
            if "ano" not in rota["parametros"]:
                raise FalhaPortal("a documentação deste portal não descreve esse filtro")
            filtros["ano"] = ano
        if abertas:
            if recurso != "licitacoes":
                raise FalhaPortal("a documentação deste portal não descreve esse filtro")
            situacoes, _ = await self.pedir(c, m, m["api"]["rotas"]["licitacoes_situacoes"], {})
            aberta = next((s["id"] for s in situacoes if s.get("nome") == "Aberta"), None)
            if aberta is None:
                raise FalhaPortal("o portal não tem a situação “Aberta”")
            filtros["situacao_id"] = aberta
        dados, origem = await self.pedir(c, m, rota, filtros)
        if not isinstance(dados, dict) or not isinstance(dados.get("total"), int) or not isinstance(dados.get("data"), list):
            raise FalhaPortal("o portal respondeu fora do formato documentado")
        return {"total": dados["total"], "registros": [recortar(recurso, x) for x in dados["data"]], "origem": origem,
                "aviso": "" if dados["total"] else "O portal respondeu sem registros. Não prova que não existam."}


class Pendente(Adaptador):
    """Sistema reconhecido, sem API que possamos usar. Existe para dizer por quê, e para ser trocado quando houver acesso."""

    motivo = ""


class Megasoft(Pendente):
    id = "megasoft"
    motivo = ("A API da Megasoft responde que o acesso externo exige um token pedido ao gestor do órgão. "
              "Sem essa autorização, nada é lido.")


class SevenFocus(Pendente):
    id = "7focus"
    motivo = "A 7Focus não publica documentação de API. Os dados ficam só na tela do portal."


class GovWeb(Pendente):
    id = "govweb"
    motivo = "O portal publica a documentação da API, mas ela exige e-mail e senha de um cadastro."


class Prodata(Pendente):
    id = "prodata"
    motivo = "Não achamos documentação pública de API da Prodata neste portal."


class SwaggerGenerico(Adaptador):
    """Portal que publica um contrato OpenAPI. As rotas entram no registro na descoberta, só as de leitura e sem credencial."""

    id = "swagger"


def rotas_openapi(contrato: dict) -> dict[str, dict]:
    """Rotas GET sem credencial de um contrato OpenAPI ou Swagger 2, fora as que tratam de pessoa."""
    geral, saida = contrato.get("security"), {}
    for caminho, operacoes in (contrato.get("paths") or {}).items():
        op = operacoes.get("get") if isinstance(operacoes, dict) else None
        if not op or op.get("security", geral) or "{" in caminho or any(_PESSOAL.search(p) for p in re.split(r"[/_-]", caminho)):
            continue
        saida[caminho.strip("/")] = {"rota": caminho.strip("/"), "metodo": "GET", "parametros": [
            p["name"] for p in op.get("parameters", []) if p.get("in") == "query"]}
    return saida


ADAPTADORES: dict[str, Adaptador] = {a.id: a for a in (NucleoGov(), BarcoDigital(), Megasoft(), SevenFocus(), GovWeb(), Prodata(), SwaggerGenerico())}


def situacao_por_sistemas(sistemas: list[str], api: Optional[dict]) -> tuple[str, str]:
    """(situação, motivo). Com mais de um sistema sem API, vale o motivo do primeiro conhecido."""
    if api:
        return CONFIRMADA, ""
    for ident in ("megasoft", "govweb", "7focus", "prodata"):
        if ident in sistemas:
            return API_PENDENTE, ADAPTADORES[ident].motivo
    return "sem_adaptador", "Não reconhecemos o sistema deste portal."
