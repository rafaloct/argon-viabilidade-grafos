"""Preço ao produtor, custo de produção e safra da CONAB, no recorte do Tocantins.

A CONAB não oferece API documentada desses dados: publica arquivos de texto, com
endereço fixo, na área de downloads do Portal de Informações. Este módulo os trata
como arquivo versionado:

- baixa fora do pedido da tela (tarefa de fundo ou ``python -m src.conab_referencias``);
- confere colunas, volume e data antes de aceitar;
- guarda só o recorte do Tocantins, com o SHA-256 do arquivo original;
- em falha, mantém a última versão boa e avisa que ela está vencida.

A tela só lê o que está guardado. Tudo fica desligado sem CONAB_REFERENCIAS_ATIVA.
Fontes, termos e limites: docs/CONAB_FONTES.md.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Optional

import httpx

from src import territorial

logger = logging.getLogger(__name__)

PORTAL = "https://portaldeinformacoes.conab.gov.br/"
# Consulta formal enviada pelo Fala.BR: (data, protocolo). Ao preencher, o aviso muda em todas as telas.
CONSULTA_ENVIADA: tuple[str, str] | None = None


def aviso_uso(consulta: tuple[str, str] | None = None) -> str:
    """Aviso de licença. Sai da tela só depois da resposta da Conab (docs/CONAB_CONSULTA_FORMAL.md)."""
    situacao = (
        f"Consulta enviada à Conab em {consulta[0]} (protocolo {consulta[1]}), aguardando resposta."
        if consulta
        else "Falta consultar a Conab sobre estes arquivos."
    )
    return (
        "Em teste: uso interno, sem venda nem redistribuição. O site da Conab adota a licença "
        f"CC BY-ND 3.0, que não permite versão alterada. {situacao}"
    )


_BASE = PORTAL + "downloads/arquivos/"
VERSAO = 1
LIMITE_BYTES = 40_000_000
VERSOES_GUARDADAS = 3
DIA_S = 86_400
# Depois de falha, antes de voltar ao intervalo normal. Só as fontes que falharam são pedidas.
ESPERAS_APOS_FALHA_S = (60, 300, 900, 1800)
# Dado mais velho que isto deixa de servir de referência e some da tela.
IDADE_MAXIMA_MESES = 24

NIVEL_PRODUTOR = "PREÇO RECEBIDO P/ PRODUTOR"

# Só o que foi pedido: culturas prioritárias do Tocantins e pecuária.
PRECOS = {
    "4744": "Soja em grão",
    "4742": "Milho em grão",
    "4685": "Arroz longo fino em casca",
    "8778": "Feijão comum de cores",
    "8629": "Feijão-caupi",
    "4193": "Boi gordo",
    "6542": "Leite de vaca in natura",
}
CUSTOS = {"4744": "Soja", "4742": "Milho", "4685": "Arroz", "8778": "Feijão comum de cores", "8629": "Feijão-caupi"}
SAFRAS = {"4744": "Soja", "4742": "Milho", "4684": "Arroz", "8380": "Feijão", "7084": "Gergelim"}

# O mesmo produto tem código diferente em cada arquivo.
GRUPOS = {"4744": "soja", "4742": "milho", "4685": "arroz", "4684": "arroz", "8778": "feijao", "8629": "feijao",
          "8380": "feijao", "7084": "gergelim", "4193": "boi", "6542": "leite"}

# A nota fala da unidade que está ao lado dela. A do quilo não serve para o preço por arroba ou litro.
AVISOS_POR_QUILO = {
    "4193": "a CONAB pesquisa por arroba de 15 kg; o valor por quilo é o que ela publica, não o preço da carne desossada.",
    "6542": "a CONAB pesquisa por litro; o valor por quilo é o que ela publica.",
}
AVISOS_NA_UNIDADE = {"4193": "é o preço da arroba, não o da carne desossada."}

_MUNICIPIOS = {str(m["codigo_ibge"]): m["nome"] for m in territorial.load_to_centroides()["municipios"]}
_REGIOES = json.loads((Path(__file__).parent / "regioes_imediatas_to.json").read_text(encoding="utf-8"))["municipios"]


class ArquivoInvalido(ValueError):
    """Arquivo baixado, mas fora do formato esperado: não substitui o anterior."""


# --- Unidade -----------------------------------------------------------------

_POR_QUILOS = re.compile(r"^(\d+(?:[.,]\d+)?)\s*kg$", re.I)


def quilos_da_unidade(unidade: str) -> Optional[float]:
    """Quantos quilos tem a unidade de venda. None quando não é unidade de massa."""
    u = unidade.strip().lower()
    if u == "kg":
        return 1.0
    if u == "t":
        return 1000.0
    achado = _POR_QUILOS.match(u)
    quilos = float(achado[1].replace(",", ".")) if achado else 0.0
    return quilos or None


def preco_por_quilo(valor: float, unidade: str, publicado_kg: Optional[float]) -> Optional[float]:
    """Preço por quilo, em centavos. Única conversão de unidade do módulo.

    - Unidade de massa: valor dividido pelos quilos da unidade. Se a CONAB também
      publicou o valor por quilo, os dois têm de bater (1 centavo de arredondamento).
    - Litro: não calculamos densidade; vale o que a CONAB publicou por quilo.
    - Unidade contada (fruto, dúzia): não existe conversão.
    """
    quilos = quilos_da_unidade(unidade)
    if quilos:
        calculado = valor / quilos
        if publicado_kg is not None and abs(calculado - publicado_kg) > 0.0101:
            return None
        return round(calculado, 2)
    if unidade.strip().lower() == "l" and publicado_kg and 0.9 <= publicado_kg / valor <= 1:
        return round(publicado_kg, 2)
    return None


def nome_unidade(unidade: str, id_produto: str = "") -> str:
    u = unidade.strip().lower()
    if u == "60 kg":
        return "saca de 60 kg"
    if u == "15 kg" and id_produto == "4193":
        return "arroba de 15 kg"
    return {"kg": "quilo", "l": "litro", "t": "tonelada"}.get(u, u)


# --- Leitura dos arquivos ----------------------------------------------------


def _numero(texto: str) -> Optional[float]:
    t = texto.strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        n = float(t)
    except ValueError:
        return None
    return n if 0 < n < 1e9 else None


def _linhas(bruto: bytes, colunas: set[str]) -> Iterator[dict[str, str]]:
    linhas = bruto.decode("latin-1").splitlines()
    cabecalho = [c.strip() for c in linhas[0].split(";")] if linhas else []
    if not colunas <= set(cabecalho):
        raise ArquivoInvalido("colunas diferentes das conhecidas")
    for linha in linhas[1:]:
        celulas = [c.strip() for c in linha.split(";")]
        if len(celulas) == len(cabecalho):
            registro = dict(zip(cabecalho, celulas))
            if registro["uf"] == "TO":
                yield registro


def _mes(ano: str, mes: str) -> str:
    a, m = int(ano), int(mes)
    if not (1990 <= a <= 2100 and 1 <= m <= 12):
        raise ArquivoInvalido("data fora do intervalo")
    return f"{a:04d}-{m:02d}"


def ler_precos_regiao(bruto: bytes) -> list[dict]:
    saida = []
    for r in _linhas(bruto, {"id_produto", "nom_regiao_imediata", "cod_ibge", "uf", "ano", "mes",
                             "nivel_comercializacao", "vlr_unidade_medida", "unidade_medida", "vlr_produto_kg"}):
        valor = _numero(r["vlr_unidade_medida"])
        if r["id_produto"] not in PRECOS or r["nivel_comercializacao"] != NIVEL_PRODUTOR or valor is None:
            continue
        saida.append({"id": r["id_produto"], "regiao": r["cod_ibge"], "nome_regiao": r["nom_regiao_imediata"],
                      "data": _mes(r["ano"], r["mes"]), "valor": valor, "unidade": r["unidade_medida"],
                      "por_kg": preco_por_quilo(valor, r["unidade_medida"], _numero(r["vlr_produto_kg"]))})
    return saida


def ler_precos_uf(bruto: bytes) -> list[dict]:
    saida = []
    for r in _linhas(bruto, {"id_produto", "uf", "ano", "mes", "dsc_nivel_comercializacao", "valor_produto_kg"}):
        valor = _numero(r["valor_produto_kg"])
        if r["id_produto"] in PRECOS and r["dsc_nivel_comercializacao"] == NIVEL_PRODUTOR and valor is not None:
            saida.append({"id": r["id_produto"], "data": _mes(r["ano"], r["mes"]), "valor": valor})
    return saida


def ler_custos(bruto: bytes) -> list[dict]:
    saida = []
    for r in _linhas(bruto, {"id_produto", "uf", "ano", "mes", "safra", "municipio", "cod_ibge",
                             "unidade_comercializacao", "vlr_custo_variavel_ha", "vlr_custo_fixo_ha",
                             "vlr_renda_fator_ha", "vlr_custo_variavel_unidade", "vlr_custo_fixo_unidade",
                             "vlr_renda_fator_unidade", "empreendimento"}):
        ha = [_numero(r[f"vlr_{c}_ha"]) for c in ("custo_variavel", "custo_fixo", "renda_fator")]
        un = [_numero(r[f"vlr_{c}_unidade"]) for c in ("custo_variavel", "custo_fixo", "renda_fator")]
        if r["id_produto"] not in CUSTOS or None in ha or None in un:
            continue
        saida.append({"id": r["id_produto"], "data": _mes(r["ano"], r["mes"]), "safra": r["safra"],
                      "praca": r["municipio"].removesuffix("-TO"), "codigo_ibge": r["cod_ibge"],
                      "unidade": r["unidade_comercializacao"], "tipo": r["empreendimento"],
                      # Operacional = variável + fixo; total = operacional + renda de fatores (norma da CONAB).
                      "operacional_ha": round(ha[0] + ha[1], 2), "total_ha": round(sum(ha), 2),
                      "operacional_unidade": round(un[0] + un[1], 2), "total_unidade": round(sum(un), 2)})
    return saida


def ler_safras(bruto: bytes) -> list[dict]:
    soma: dict[tuple, dict] = {}
    for r in _linhas(bruto, {"ano_agricola", "safra", "uf", "id_produto", "id_levantamento", "dsc_levantamento",
                             "area_plantada_mil_ha", "producao_mil_t"}):
        area, producao = _numero(r["area_plantada_mil_ha"]), _numero(r["producao_mil_t"])
        if r["id_produto"] not in SAFRAS or not re.fullmatch(r"\d{4}/\d{2}", r["ano_agricola"]) or not area or not producao:
            continue
        chave = (r["id_produto"], r["ano_agricola"], r["id_levantamento"])
        s = soma.setdefault(chave, {"id": chave[0], "data": chave[1], "levantamento": chave[2],
                                    "nome_levantamento": r["dsc_levantamento"], "area_mil_ha": 0.0, "producao_mil_t": 0.0,
                                    "vistas": []})
        if r["safra"] in s["vistas"]:
            raise ArquivoInvalido("linha de safra repetida")
        s["vistas"].append(r["safra"])
        s["area_mil_ha"] += area
        s["producao_mil_t"] += producao
    for s in soma.values():
        del s["vistas"]
        s["area_mil_ha"], s["producao_mil_t"] = round(s["area_mil_ha"], 1), round(s["producao_mil_t"], 1)
    return list(soma.values())


class Fonte:
    def __init__(self, arquivo: str, titulo: str, frequencia: str, intervalo_dias: int,
                 ler: Callable[[bytes], list[dict]]) -> None:
        self.url, self.titulo, self.frequencia = _BASE + arquivo, titulo, frequencia
        self.intervalo_s, self.ler = intervalo_dias * DIA_S, ler


FONTES = {
    "precos_regiao": Fonte("PrecosMensalRegiaoImediata.txt", "Preços agropecuários, mensal por região imediata",
                           "mensal", 7, ler_precos_regiao),
    "precos_uf": Fonte("PrecosMensalUF.txt", "Preços agropecuários, mensal por estado", "mensal", 7, ler_precos_uf),
    "custos": Fonte("CustoProducao.txt", "Custo de produção", "sem calendário fixo", 30, ler_custos),
    "safras": Fonte("LevantamentoGraos.txt", "Levantamento de safra de grãos", "mensal", 7, ler_safras),
}


# --- Armazenamento versionado ------------------------------------------------


def ativa() -> bool:
    return os.environ.get("CONAB_REFERENCIAS_ATIVA", "").strip().lower() in {"1", "true", "yes", "on"}


def pasta() -> Path:
    return Path(os.environ.get("CONAB_REFERENCIAS_PASTA", "").strip() or Path(tempfile.gettempdir()) / "conab-referencias")


def _gravar(destino: Path, dados: object) -> None:
    provisorio = destino.with_name(f"{destino.name}.{os.getpid()}.novo")
    provisorio.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    os.replace(provisorio, destino)


def _manifesto() -> dict:
    try:
        m = json.loads((pasta() / "manifesto.json").read_text(encoding="utf-8"))
        return m if m.get("versao") == VERSAO else {"versao": VERSAO, "fontes": {}}
    except (OSError, ValueError, AttributeError):
        return {"versao": VERSAO, "fontes": {}}


def _registros(entrada: dict) -> Optional[list[dict]]:
    """Recorte guardado, só se o conteúdo ainda bate com o hash do manifesto."""
    try:
        conteudo = (pasta() / entrada["arquivo"]).read_bytes()
        if hashlib.sha256(conteudo).hexdigest() != entrada["sha256_recorte"]:
            return None
        return json.loads(conteudo)
    except (OSError, ValueError, KeyError):
        return None


@contextmanager
def _trava() -> Iterator[bool]:
    """Um processo coleta por vez, mesmo com vários trabalhadores no servidor."""
    pasta().mkdir(parents=True, exist_ok=True)
    with open(pasta() / ".trava", "w", encoding="utf-8") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _idade_s(quando: str) -> float:
    return time.time() - datetime.fromisoformat(quando).timestamp()


def _baixar(cliente: httpx.Client, fonte: Fonte, etag: str) -> Optional[tuple[bytes, httpx.Headers]]:
    with cliente.stream("GET", fonte.url, headers={"If-None-Match": etag} if etag else {}) as r:
        if r.status_code == 304:
            return None
        r.raise_for_status()
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("text/plain"):
            raise ArquivoInvalido("a resposta não é o arquivo de texto")
        partes, total = [], 0
        for parte in r.iter_bytes():
            total += len(parte)
            if total > LIMITE_BYTES:
                raise ArquivoInvalido("arquivo maior que o limite")
            partes.append(parte)
        return b"".join(partes), r.headers


def _validar(novos: list[dict], anteriores: Optional[list[dict]]) -> str:
    if not novos:
        raise ArquivoInvalido("nenhum registro do Tocantins")
    data_base = max(r["data"] for r in novos)
    if anteriores:
        if data_base < max(r["data"] for r in anteriores):
            raise ArquivoInvalido("arquivo mais antigo que o guardado")
        if len(novos) < len(anteriores) / 2:
            raise ArquivoInvalido("arquivo perdeu mais da metade dos registros")
    return data_base


def _atualizar_fonte(cliente: httpx.Client, nome: str, entrada: dict) -> dict:
    fonte = FONTES[nome]
    anteriores = _registros(entrada)
    baixado = _baixar(cliente, fonte, entrada.get("etag", "") if anteriores else "")
    comum = {"verificado_em": _agora(), "falhou_em": None, "erro": None}
    if baixado is None:
        return {**entrada, **comum}
    bruto, cabecalhos = baixado
    sha = hashlib.sha256(bruto).hexdigest()
    extras = {"etag": cabecalhos.get("etag", ""), "publicado_em": cabecalhos.get("last-modified", "")}
    if anteriores and sha == entrada.get("sha256"):
        return {**entrada, **comum, **extras}
    novos = fonte.ler(bruto)
    data_base = _validar(novos, anteriores)
    recorte = json.dumps(novos, ensure_ascii=False).encode("utf-8")
    arquivo = f"{nome}-{sha[:16]}.json"
    provisorio = pasta() / f"{arquivo}.{os.getpid()}.novo"
    provisorio.write_bytes(recorte)
    os.replace(provisorio, pasta() / arquivo)
    versoes = [arquivo, *(v for v in entrada.get("versoes", []) if v != arquivo)]
    for velho in versoes[VERSOES_GUARDADAS:]:
        (pasta() / Path(velho).name).unlink(missing_ok=True)
    return {**comum, **extras, "url": fonte.url, "sha256": sha, "sha256_recorte": hashlib.sha256(recorte).hexdigest(),
            "bytes": len(bruto), "registros": len(novos), "data_base": data_base, "baixado_em": _agora(),
            "arquivo": arquivo, "versoes": versoes[:VERSOES_GUARDADAS]}


def atualizar(cliente: Optional[httpx.Client] = None, *, forcar: bool = False) -> dict[str, str]:
    """Atualiza as fontes no prazo. Cada fonte falha sozinha e mantém a versão boa."""
    resultado: dict[str, str] = {}
    with _trava() as livre:
        if not livre:
            return {nome: "ocupada" for nome in FONTES}
        manifesto = _manifesto()
        proprio = cliente or httpx.Client(timeout=60, follow_redirects=False)
        try:
            for nome, fonte in FONTES.items():
                entrada = manifesto["fontes"].get(nome, {})
                verificado = entrada.get("verificado_em")
                em_dia = verificado and _idade_s(verificado) < fonte.intervalo_s and _registros(entrada) is not None
                if em_dia and not forcar:
                    resultado[nome] = "em dia"
                    continue
                try:
                    nova = _atualizar_fonte(proprio, nome, entrada)
                    resultado[nome] = "sem mudança" if nova.get("sha256") == entrada.get("sha256") else "nova versão"
                except (httpx.HTTPError, ValueError, KeyError, OSError) as exc:
                    motivo = str(exc) if isinstance(exc, ArquivoInvalido) else type(exc).__name__
                    logger.warning("CONAB %s: coleta falhou (%s)", nome, motivo)
                    nova = {**entrada, "falhou_em": _agora(), "erro": motivo}
                    resultado[nome] = "falhou"
                manifesto["fontes"][nome] = nova
                _gravar(pasta() / "manifesto.json", manifesto)
        finally:
            if cliente is None:
                proprio.close()
    return resultado


def iniciar_agendamento(intervalo_s: int = 6 * 3600) -> Optional[threading.Thread]:
    """Confere os prazos a cada 6 horas, fora de qualquer pedido. Nada roda desligado.

    Falha encurta a espera: logo depois de uma publicação não há cópia guardada,
    e uma conexão perdida deixaria a tela sem os preços por 6 horas.
    """
    if not ativa():
        return None

    def ciclo() -> None:
        falhas = 0
        while ativa():
            try:
                falhou = "falhou" in atualizar().values()
            except Exception:  # noqa: BLE001 - a tarefa de fundo não pode morrer
                logger.exception("CONAB: ciclo de atualização falhou")
                falhou = True
            curta = falhou and falhas < len(ESPERAS_APOS_FALHA_S)
            espera = ESPERAS_APOS_FALHA_S[falhas] if curta else intervalo_s
            falhas = falhas + 1 if curta else 0
            time.sleep(espera)

    tarefa = threading.Thread(target=ciclo, daemon=True, name="conab-referencias")
    tarefa.start()
    return tarefa


# --- Consulta ----------------------------------------------------------------

_memoria: dict[tuple, dict[str, list[dict]]] = {}


def _dados(manifesto: dict) -> dict[str, list[dict]]:
    chave = (str(pasta()), *(manifesto["fontes"].get(n, {}).get("sha256_recorte", "") for n in FONTES))
    if chave not in _memoria:
        lidos = {n: _registros(manifesto["fontes"].get(n, {})) for n in FONTES}
        if any(v is None and manifesto["fontes"].get(n, {}).get("arquivo") for n, v in lidos.items()):
            return {n: v or [] for n, v in lidos.items()}  # recorte corrompido: não guarda na memória
        _memoria.clear()
        _memoria[chave] = {n: v or [] for n, v in lidos.items()}
    return _memoria[chave]


def _recentes(registros: list[dict], hoje: datetime) -> list[dict]:
    corte = hoje.year * 12 + hoje.month - IDADE_MAXIMA_MESES
    return [r for r in registros if int(r["data"][:4]) * 12 + int(r["data"][5:7]) >= corte]


def _ultimo(registros: list[dict]) -> Optional[dict]:
    return max(registros, key=lambda r: r["data"], default=None)


def _precos(dados: dict, regiao: str, hoje: datetime) -> list[dict]:
    saida = []
    da_regiao, do_estado = _recentes(dados["precos_regiao"], hoje), _recentes(dados["precos_uf"], hoje)
    for id_produto, rotulo in PRECOS.items():
        local = _ultimo([r for r in da_regiao if r["id"] == id_produto and r["regiao"] == regiao])
        estado = _ultimo([r for r in do_estado if r["id"] == id_produto])
        if local and (not estado or local["data"] >= estado["data"]):
            item = {"praca": f"Região de {local['nome_regiao']}", "abrangencia": "regiao", "data": local["data"],
                    "valor": local["valor"], "unidade": nome_unidade(local["unidade"], id_produto), "por_kg": local["por_kg"]}
        elif estado:
            item = {"praca": "Média do Tocantins", "abrangencia": "estado", "data": estado["data"],
                    "valor": estado["valor"], "unidade": "quilo", "por_kg": round(estado["valor"], 2)}
        else:
            continue
        avisos = AVISOS_POR_QUILO if item["unidade"] == "quilo" else AVISOS_NA_UNIDADE
        saida.append({"id": id_produto, "grupo": GRUPOS[id_produto], "produto": rotulo, **item, "aviso": avisos.get(id_produto, "")})
    return saida


def _custos(dados: dict, codigo_ibge: str, hoje: datetime) -> list[dict]:
    saida = []
    recentes = _recentes(dados["custos"], hoje)
    for id_produto, rotulo in CUSTOS.items():
        do_produto = [r for r in recentes if r["id"] == id_produto]
        ultimo = _ultimo([r for r in do_produto if r["codigo_ibge"] == codigo_ibge]) or _ultimo(do_produto)
        if ultimo:
            saida.append({**ultimo, "grupo": GRUPOS[id_produto], "produto": rotulo,
                          "praca": _MUNICIPIOS.get(ultimo["codigo_ibge"], ultimo["praca"].title()), "unidade": nome_unidade(ultimo["unidade"]),
                          "safra": "" if ultimo["safra"] == "TODAS" else ultimo["safra"].lower(),
                          "tipo": ultimo["tipo"].lower(), "proprio_municipio": ultimo["codigo_ibge"] == codigo_ibge})
    return saida


def _safras(dados: dict) -> list[dict]:
    saida = []
    for id_produto, rotulo in SAFRAS.items():
        do_produto = [r for r in dados["safras"] if r["id"] == id_produto]
        if not do_produto:
            continue
        ultimo = max(do_produto, key=lambda r: (r["data"], r["levantamento"]))
        passada = [r for r in do_produto if r["data"] < ultimo["data"]]
        anterior = max(passada, key=lambda r: (r["data"], r["levantamento"]), default=None)
        saida.append({"id": id_produto, "grupo": GRUPOS[id_produto], "produto": rotulo, "safra": ultimo["data"],
                      "levantamento": re.sub(r"\s*LEV$", " levantamento", ultimo["nome_levantamento"]),
                      "area_mil_ha": ultimo["area_mil_ha"], "producao_mil_t": ultimo["producao_mil_t"],
                      "produtividade_kg_ha": round(ultimo["producao_mil_t"] / ultimo["area_mil_ha"] * 1000),
                      "safra_anterior": anterior["data"] if anterior else None,
                      "producao_anterior_mil_t": anterior["producao_mil_t"] if anterior else None})
    return saida


def citar(codigo_ibge: object, grupo: str) -> Optional[dict]:
    """Último preço do produto pronto para citar. None quando não há dado oficial."""
    preco = next((p for p in consultar(codigo_ibge).get("precos", []) if p["grupo"] == grupo), None)
    if not preco:
        return None
    valor = f"{preco['valor']:.2f}".replace(".", ",")
    ano, mes = preco["data"].split("-")
    return {"titulo": f"{preco['produto']} ao produtor: R$ {valor} por {preco['unidade']}, {preco['praca']}, {mes}/{ano}",
            "orgao": "Conab", "url": PORTAL}


def consultar(codigo_ibge: object, hoje: Optional[datetime] = None) -> dict:
    """Referências para um município. Nunca espera pela CONAB."""
    if not ativa():
        return {"ativa": False}
    codigo = str(codigo_ibge)
    regiao, nome_regiao = _REGIOES.get(codigo, ("", ""))
    manifesto, agora = _manifesto(), hoje or datetime.now(timezone.utc)
    dados = _dados(manifesto)
    fontes = []
    for nome, fonte in FONTES.items():
        e = manifesto["fontes"].get(nome, {})
        if dados[nome]:
            fontes.append({"id": nome, "titulo": fonte.titulo, "url": fonte.url, "frequencia": fonte.frequencia,
                           "data_base": e["data_base"], "baixado_em": e["baixado_em"], "verificado_em": e["verificado_em"],
                           "sha256": e["sha256"], "vencida": _idade_s(e["verificado_em"]) > 2 * fonte.intervalo_s})
    precos, safras = _precos(dados, regiao, agora), _safras(dados)
    com_preco = {p["grupo"] for p in precos}
    return {
        "ativa": True,
        "situacao": "pronta" if fontes else "indisponivel",
        "regiao_imediata": nome_regiao,
        "precos": precos,
        "custos": _custos(dados, codigo, agora),
        "safras": safras,
        # Culturas acompanhadas na safra que a CONAB não cota ao produtor no estado (hoje, gergelim).
        "sem_preco": [s["produto"] for s in safras if precos and s["grupo"] not in com_preco],
        # Só o que tem preço por quilo pode ir para os campos do simulador, que são por quilo.
        "sugestoes": [{**p, "aviso": AVISOS_POR_QUILO.get(p["id"], "")} for p in precos if p["por_kg"]],
        "fontes": fontes,
        "vencida": any(f["vencida"] for f in fontes),
        "credito": "Fonte: Conab, Portal de Informações",
        "aviso": aviso_uso(CONSULTA_ENVIADA),
        "portal": PORTAL,
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(atualizar(forcar=True), ensure_ascii=False))
