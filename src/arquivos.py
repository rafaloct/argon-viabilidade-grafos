"""Guarda cada arquivo gerado com um gêmeo legível por IA, ligados pelo ``run_id``.

O arquivo que a pessoa baixa (PDF, planilha, apresentação) vai para o bucket privado junto de
``resultado.json``, ``premissas.json``, ``fontes.json``, ``memoria-calculo.csv`` e ``metadados.json``,
e entra em ``index/manifest.json`` com a qualidade: ``completo``, ``parcial`` ou ``sem-fonte``.

- Nada aqui muda cálculo nem atrasa a resposta: roda depois, em uma fila, e nunca lança erro.
- Falha de envio vira registro ``parcial``. Sem bucket à mão, o registro espera em disco pela próxima geração.
- Os gêmeos não levam nome, CNPJ/CPF, telefone nem sócios: a ligação com o projeto é o ``project_id``.
- Arquivo gerado sem login é guardado já sem identidade.
"""

from __future__ import annotations

import csv
import dataclasses
import hashlib
import io
import json
import logging
import os
import random
import re
import threading
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

from src import __version__, commit_publicado, datas, premissas, r2, regimes, rules_fno
from src.engine import FinancialViabilityDAG

logger = logging.getLogger("desenvolveto.arquivos")

MANIFESTO = "index/manifest.json"
QUALIDADES = ("completo", "parcial", "sem-fonte")
_JSON, _CSV = "application/json", "text/csv; charset=utf-8"

# Fica fora dos gêmeos: identifica pessoa ou empresa, ou é dado de crédito dela.
_IDENTIDADE = ("razao_social", "cnpj_ou_cpf", "telefone_contato", "participantes", "empresas_grupo_economico",
               "grupo_economico", "capital_social", "garantias_estruturadas", "dados_bancarios", "_respostas_coletadas")
_BLOCOS_DE_PESSOA = ("estrutura_societaria", "endividamento_scr")
_DOCUMENTO = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-\d{2}\b|\b\d{2}\.?\d{3}\.?\d{3}/\d{4}-\d{2}\b")

_fila = ThreadPoolExecutor(max_workers=1, thread_name_prefix="arquivos")
_trava = threading.Lock()


def _sem_identidade(x: Any, nome: str = "") -> Any:
    if isinstance(x, dict):
        return {k: _sem_identidade(v, nome) for k, v in x.items() if k not in _IDENTIDADE and k not in _BLOCOS_DE_PESSOA}
    if isinstance(x, (list, tuple)):
        return [_sem_identidade(v, nome) for v in x]
    if isinstance(x, str):
        if len(nome) > 3:
            x = x.replace(nome, "[projeto]")
        return _DOCUMENTO.sub("[documento]", x)
    return x


def _json(x: Any) -> bytes:
    return json.dumps(x, ensure_ascii=False, indent=1, default=str).encode("utf-8")


def _rs(v: Any) -> str:
    if not isinstance(v, (int, float)):
        return ""
    return ("-" if v < 0 else "") + "R$ " + f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _dec(v: Any, sufixo: str, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",") + sufixo if isinstance(v, (int, float)) else "indefinido"


def indicadores(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Os números do alto do resultado, com o valor cru e o texto da tela."""
    ind, uf = result.get("indicadores_viabilidade") or {}, result.get("usos_e_fontes") or {}
    solv = result.get("solvencia_bancaria") or {}
    linhas = (
        ("investimento_total", "Investimento total", uf.get("usos_total_rs"), "R$", _rs),
        ("financiamento", "Crédito de fomento estimado", uf.get("financiamento_fomento_rs"), "R$", _rs),
        ("vpl", "Dinheiro que sobra (VPL)", ind.get("vpl_liquido_12aa_rs"), "R$", _rs),
        ("tir", "Rentabilidade (TIR)", ind.get("tir_interna_6_anos_pct"), "% ao ano", lambda v: _dec(v, "% a.a.", 1)),
        ("payback", "Tempo para recuperar (payback)", ind.get("payback_descontado_anos"), "anos",
         lambda v: "não recupera" if v is None else _dec(v, " anos")),
        ("icsd", "Folga de caixa para o banco (ICSD)", solv.get("media_icsd"), "vezes", lambda v: _dec(v, "x")),
    )
    return [{"codigo": c, "nome": n, "valor": v, "unidade": u, "texto": t(v)} for c, n, v, u, t in linhas]


def _numero_csv(v: Any) -> Any:
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, float):
        return repr(v).replace(".", ",")
    # Texto que começa como fórmula não pode rodar na planilha.
    if isinstance(v, str) and re.match(r"[=+\-@\t\r]", v) and not re.fullmatch(r"-(R\$\s?)?[\d.,]+", v):
        return "'" + v
    return v


def memoria_csv(result: Dict[str, Any], entradas: Dict[str, Any], transparencia: Dict[str, Any], regime: str) -> bytes:
    """O mesmo desenho da memória que o aplicativo baixa: regime, resultado, dados, premissas, método e séries."""
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";", lineterminator="\r\n")

    def linha(*c: Any) -> None:
        w.writerow([_numero_csv(x) for x in c])
    linha("Desenvolve TO, memória de cálculo")
    linha("PRÉ-PROTOCOLO. Apoio à análise. Não é parecer do banco nem promessa de crédito.")
    linha("Regime tributário", regime)
    linha()
    linha("Resultado", "Valor", "Unidade", "Texto da tela")
    for i in indicadores(result):
        linha(i["nome"], i["valor"], i["unidade"], i["texto"])
    linha()
    linha("Dados usados no cálculo")
    for k in sorted(entradas):
        if not isinstance(entradas[k], (dict, list)):
            linha(k, entradas[k])
    linha()
    linha("O que entrou na conta sem campo na tela", "Valor usado", "De onde veio", "Onde se muda")
    for p in transparencia.get("premissas") or []:
        linha(p.get("nome"), p.get("valor"), p.get("origem"), p.get("onde_mudar"))
    linha()
    linha("Como foi calculado")
    for n in transparencia.get("metodo") or []:
        linha(n)
    for bloco, titulo in (("dre_detalhada", "Demonstração do resultado"), ("fluxo_caixa_detalhado", "Fluxo de caixa")):
        series = {k: v for k, v in (result.get(bloco) or {}).items()
                  if isinstance(v, list) and v and all(isinstance(x, (int, float)) for x in v) and k != "anos"}
        if series:
            linha()
            linha(titulo, *(f"Ano {n + 1}" for n in range(max(map(len, series.values())))))
            for k, v in series.items():
                linha(k, *v)
    return b"\xef\xbb\xbf" + saida.getvalue().encode("utf-8")


def entradas_usadas(inp: Any) -> Dict[str, Any]:
    """As entradas como o motor as usa: a lista de itens e o quadro de pessoal substituem os totais avulsos."""
    return dataclasses.asdict(FinancialViabilityDAG(inp)._resolve_itemized_inputs(inp))


def fontes_do_calculo() -> List[Dict[str, Any]]:
    """Atos oficiais vigentes no cadastro de regras, com data e endereço."""
    try:
        vigentes = rules_fno.load_rules()["vigentes"]
    except rules_fno.RulesNotAvailableError:
        return []
    saida = []
    for regra, v in sorted(vigentes.items()):
        ato = v.get("ato_oficial") or {}
        if ato.get("nome"):
            saida.append({"regra": regra, "nome": ato["nome"], "url": ato.get("url"), "data": v.get("effective_from"),
                          "vale_ate": v.get("effective_to"), "sha256_do_ato": ato.get("sha256")})
    return saida


def _ambiente() -> str:
    return os.environ.get("ARQUIVOS_AMBIENTE", "").strip() or "local"


def _pendentes() -> str:
    return os.environ.get("ARQUIVOS_PENDENTES_PATH", "").strip() or "/tmp/desenvolveto_arquivos_pendentes.json"


def _le_pendentes() -> List[dict]:
    try:
        with open(_pendentes(), encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, list) else []
    except (OSError, ValueError):
        return []


def _guarda_pendentes(entradas: List[dict]) -> None:
    caminho = _pendentes()
    try:
        with open(caminho + ".novo", "w", encoding="utf-8") as f:
            json.dump(entradas[-500:], f, ensure_ascii=False)
        os.replace(caminho + ".novo", caminho)
    except OSError:
        logger.warning("registro de arquivo pendente não pôde ser guardado em disco")


def _anota(bucket: r2.R2, novas: List[dict]) -> None:
    """Acrescenta ao manifesto. A troca é condicional: quem perde a corrida lê de novo e tenta outra vez."""
    # ponytail: um manifesto só. Passando de uns 10 mil registros, dividir por mês em index/manifest-AAAA-MM.json.
    for tentativa in range(8):
        corpo, etag, _ = bucket.le(MANIFESTO)
        manifesto = json.loads(corpo)
        ja = {o.get("run_id") for o in manifesto["objetos"]}
        manifesto["objetos"] += [n for n in novas if n["run_id"] not in ja]
        try:
            bucket.grava(MANIFESTO, _json(manifesto), _JSON, se_etag=etag)
            return
        except r2.FalhaR2 as exc:
            if exc.codigo != 412:
                raise
            time.sleep(random.uniform(0.1, 0.4) * (tentativa + 1))
    raise r2.FalhaR2(412, MANIFESTO)


def _envia(bucket: r2.R2, run_id: str, tipo: str, nome: str, mime: str, conteudo: bytes, result: Dict[str, Any], inp: Any,
           project_id: Optional[str], faltantes: List[str], calculado_em: Optional[str]) -> dict:
    entradas = entradas_usadas(inp)
    empresa = str(entradas.get("razao_social") or "")
    regime_codigo, regime_nome = regimes.codigo(inp), regimes.declaracao(result, inp)
    if not (result.get("regime_tributario") or {}).get("escolhido"):
        faltantes = [*faltantes, "regime tributário escolhido pela pessoa"]
    transparencia = _sem_identidade(premissas.bloco(result, inp), empresa)
    fontes = fontes_do_calculo()
    limpas, resultado = _sem_identidade(entradas, empresa), _sem_identidade(result, empresa)
    base = {"run_id": run_id, "project_id": project_id, "tipo": tipo, "ambiente": _ambiente(),
            "gerado_em": datas.agora().isoformat(timespec="seconds"), "versao_motor": __version__,
            "commit": commit_publicado.atual() or "desconhecido", "regime": regime_codigo}
    aviso = {"sem_identidade": "nome, documentos, contatos e sócios ficam só no arquivo humano"}
    gemeos: Dict[str, Tuple[bytes, str]] = {
        "resultado.json": (_json({**base, "regime_nome": regime_nome, "calculado_em": calculado_em, **aviso,
                                  "indicadores": indicadores(result), "calculo": resultado}), _JSON),
        "premissas.json": (_json({**base, **aviso, "entradas": limpas, **transparencia}), _JSON),
        "fontes.json": (_json({**base, "fontes": fontes}), _JSON),
        "memoria-calculo.csv": (memoria_csv(resultado, limpas, transparencia, regime_nome), _CSV),
    }
    pasta = f"projetos/{project_id}/{run_id}" if project_id else f"documentos/{tipo}/{run_id}"
    enviados, falhas = [], []

    def grava(arquivo: str, corpo: bytes, tipo_mime: str, papel: str, qualidade: str) -> None:
        soma = hashlib.sha256(corpo).hexdigest()
        meta = {k: v for k, v in base.items() if v} | {
            "sha256": soma, "qualidade": qualidade, "papel": papel, "campos_faltantes": len(faltantes),
            "fontes": "; ".join(f"{f['regra']} {f['data']}" for f in fontes)[:400]}
        try:
            bucket.grava(f"{pasta}/{arquivo}", corpo, tipo_mime, meta)
            enviados.append({"chave": f"{pasta}/{arquivo}", "papel": papel, "bytes": len(corpo), "sha256": soma})
        except r2.FalhaR2:
            falhas.append(arquivo)

    previa = qualidade_de(faltantes, fontes, [])
    for arquivo, (corpo, tipo_mime) in gemeos.items():
        grava(arquivo, corpo, tipo_mime, "gemeo", previa)
    grava(nome, conteudo, mime, "humano", qualidade_de(faltantes, fontes, falhas))
    entrada = {**base, "chave": f"{pasta}/{nome}", "sha256": hashlib.sha256(conteudo).hexdigest(), "bytes": len(conteudo),
               "qualidade": qualidade_de(faltantes, fontes, falhas),
               "campos_faltantes": [*faltantes, *(f"envio de {f}" for f in falhas)],
               "gemeos": [e for e in enviados if e["papel"] == "gemeo"],
               "fontes": [{"regra": f["regra"], "data": f["data"]} for f in fontes]}
    corpo = _json(entrada)
    try:
        bucket.grava(f"{pasta}/metadados.json", corpo, _JSON, {
            "run_id": run_id, "tipo": tipo, "papel": "metadados", "sha256": hashlib.sha256(corpo).hexdigest(),
            "gerado_em": base["gerado_em"], "versao_motor": base["versao_motor"], "commit": base["commit"],
            "qualidade": entrada["qualidade"]})
    except r2.FalhaR2:
        entrada["qualidade"] = "parcial"
        entrada["campos_faltantes"].append("envio de metadados.json")
    return entrada


def qualidade_de(faltantes: List[str], fontes: List[Any], falhas: List[str]) -> str:
    if not fontes:
        return "sem-fonte"
    return "parcial" if faltantes or falhas else "completo"


def _processa(bucket: r2.R2, run_id: str, tipo: str, gera: Callable[[], Tuple[bytes, Dict[str, Any], Any]], nome: str,
              mime: str, project_id: Optional[str], faltantes: List[str], calculado_em: Optional[str]) -> None:
    try:
        conteudo, result, inp = gera()
        entrada = _envia(bucket, run_id, tipo, nome, mime, conteudo, result, inp, project_id, faltantes, calculado_em)
    except Exception as exc:  # gravar o arquivo nunca pode derrubar o serviço
        logger.warning("arquivo %s (%s) não foi guardado: %s", run_id, tipo, type(exc).__name__)
        entrada = {"run_id": run_id, "project_id": project_id, "tipo": tipo, "ambiente": _ambiente(),
                   "gerado_em": datas.agora().isoformat(timespec="seconds"), "versao_motor": __version__,
                   "commit": commit_publicado.atual() or "desconhecido", "sha256": None, "chave": None,
                   "qualidade": "parcial", "campos_faltantes": [*faltantes, "arquivo não guardado"], "gemeos": [], "fontes": []}
    with _trava:
        espera = [*_le_pendentes(), entrada]
        try:
            _anota(bucket, espera)
            espera = []
        except Exception as exc:
            logger.warning("manifesto não atualizado: %s; o registro fica pendente", type(exc).__name__)
        if espera or os.path.exists(_pendentes()):
            _guarda_pendentes(espera)


def registra(tipo: str, nome: str, mime: str, conteudo: bytes, result: Dict[str, Any], inp: Any, *,
             project_id: Optional[str] = None, faltantes: Optional[List[Dict[str, Any]]] = None,
             calculado_em: Optional[str] = None) -> Optional[str]:
    """Põe na fila o arquivo que a equipe acabou de gerar. Devolve o ``run_id``, ou ``None`` sem bucket."""
    return _agenda(tipo, nome, mime, lambda: (conteudo, result, inp), project_id, faltantes, calculado_em)


def registra_sem_login(tipo: str, nome: str, mime: str, gera: Callable[[Dict[str, Any], Any], bytes],
                       result: Dict[str, Any], inp: Any,
                       faltantes: Optional[List[Dict[str, Any]]] = None) -> Optional[str]:
    """Visitante sem login não autorizou guardar quem é: o arquivo é refeito sem identidade antes de ir."""
    def anonimo() -> Tuple[bytes, Dict[str, Any], Any]:
        limpo = dataclasses.replace(inp, razao_social="Projeto sem identificação", cnpj_ou_cpf="", telefone_contato=None,
                                    participantes=[], empresas_grupo_economico=[])
        r = {k: (v if k in _BLOCOS_DE_PESSOA else _sem_identidade(v, inp.razao_social or "")) for k, v in result.items()}
        for bloco in _BLOCOS_DE_PESSOA:
            r.pop(bloco, None)
        return gera(r, limpo), r, limpo
    return _agenda(tipo, nome, mime, anonimo, None, faltantes, None)


def _agenda(tipo: str, nome: str, mime: str, gera: Callable, project_id: Optional[str],
            faltantes: Optional[List[Dict[str, Any]]], calculado_em: Optional[str]) -> Optional[str]:
    bucket = r2.do_ambiente()
    if bucket is None:
        return None
    run_id = datas.agora().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    campos = sorted({str(f.get("node_id") or "") for f in faltantes or []} - {""})
    _fila.submit(_processa, bucket, run_id, tipo, gera, nome, mime, project_id, campos, calculado_em)
    return run_id


def painel() -> Dict[str, Any]:
    """Só contagens: nenhum projeto, nome ou endereço de arquivo sai daqui."""
    bucket = r2.do_ambiente()
    if bucket is None:
        return {"ligado": False}
    corpo, _, _ = bucket.le(MANIFESTO)
    pendentes = _le_pendentes()
    todos = [o for o in [*json.loads(corpo)["objetos"], *pendentes] if o.get("ambiente") == _ambiente()]
    qualidade = Counter(o.get("qualidade") for o in todos)
    return {
        "ligado": True,
        "total": len(todos),
        "por_qualidade": {q: qualidade.get(q, 0) for q in QUALIDADES},
        "por_tipo": [{"tipo": t, "total": n, "completos": sum(1 for o in todos if o["tipo"] == t and o["qualidade"] == "completo")}
                     for t, n in Counter(o["tipo"] for o in todos).most_common()],
        "campos_faltantes": [{"campo": c, "vezes": n} for c, n in Counter(
            c for o in todos for c in o.get("campos_faltantes") or []).most_common(10)],
        "sem_gemeo": sum(1 for o in todos if not o.get("gemeos")),
        "esperando_envio": len(pendentes),
        "ultimo_em": max((o["gerado_em"] for o in todos), default=None),
    }
