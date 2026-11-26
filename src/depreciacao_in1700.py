"""Depreciação fiscal — IN RFB nº 1.700/2017, Anexo III (alt. IN RFB 1.881/2019).

Tabela versionada ``item CAPEX → classe de depreciação`` com quota mensal e
cálculo *pro-rata* a partir do mês de entrada em operação. Camada **opt-in**
do motor (``metodo_depreciacao="in1700_item"``): o default
``"agregado_legado"`` preserva integralmente o Golden Master certificado.

Grounding normativo (verificado contra a publicação do Anexo III):

- ``INSTALAÇÕES``: 10 anos / 10% a.a.;
- ``EDIFICAÇÕES``: 25 anos / 4% a.a.;
- NCM 0101-0104 (equinos, bovinos, suínos, ovinos/caprinos): 5 anos / 20%;
- NCM 0105 (aves domésticas — galos, galinhas, patos, gansos, perus,
  galinhas-d'angola): 2 anos / **50% a.a.**;
- NCM 8471 (máquinas de processamento de dados — TI): 5 anos / 20%;
- NCM 8479.10 (máquinas para obras públicas/construção): 4 anos / 25%;
- NCM 8701 (tratores): 4 anos / 25%;
- NCM 8702 (ônibus 10+ passageiros): 4 anos / 25%;
- NCM 8703 (automóveis de passageiros): 5 anos / 20%;
- NCM 8704 (veículos de transporte de mercadorias — caminhões,
  caminhonetes de carga, furgões): 4 anos / 25%;
- NCM 8705 (veículos de usos especiais): 4 anos / 25%;
- NCM 8709 (veículos internos de fábricas/armazéns SEM dispositivo de
  elevação): 10 anos / 10%;
- NCM 8711 (motocicletas): 4 anos / 25%;
- NCM 8426-8428 (guindastes, empilhadeiras, elevadores): 10 anos / 10%;
- **Nota 2 do Anexo III**: máquinas, equipamentos e instalações industriais
  utilizadas na **indústria química** → 5 anos / **20% a.a.**;
- Terrenos não são depreciáveis (art. 307 do RIR/2018) — quota zero;
- Despesas pré-operacionais (ensaios, treinamento) não são bens
  depreciáveis do imobilizado em uso — quota zero nesta camada
  (tratamento diferido não é o objeto desta tabela);
- Coeficiente de aceleração por turnos de trabalho (art. 323 do RIR/2018):
  bens móveis em 2 turnos de 8h → taxa × 1,5; em 3 turnos → taxa × 2.

Mapeamento de presets TO: as 9 categorias do orçamento discriminado
(``src/capex_extract.CATEGORIAS_CAPEX`` — chaves consumidas por
``engine._resolve_itemized_inputs``) resolvem para uma classe default; a
descrição do item refina a classe (ex.: categoria ``veiculo`` +
descrição "caminhão" → ``veiculos_carga`` 25%). O contribuinte pode
sempre sobrepor a classe via ``classe_depreciacao`` no item — regra
Anexo III/RIR: taxa diversa é admitida quando comprovada a vida útil
efetiva do bem.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

# -----------------------------------------------------------------------------
# Tabela versionada (Anexo III IN RFB nº 1.700/2017, alterado pela IN RFB
# nº 1.881/2019) — versão do dado, do módulo e da fonte oficial.
# -----------------------------------------------------------------------------
DEPRECIACAO_TABELA_VERSAO = "in_rfb_1700_2017_anexo3_v1"
DEPRECIACAO_FONTE = (
    "IN RFB nº 1.700/2017, Anexo III — Taxas Anuais de Depreciação "
    "(alterado pela IN RFB nº 1.881/2019); RIR/2018 arts. 305-323."
)
DEPRECIACAO_FONTE_URL = (
    "http://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=79850"
)

# Cada classe: taxa anual (decimal), vida útil fiscal em anos (None quando a
# quota é zero por natureza do bem — terreno/pré-operacional), referência
# NCM/ato normativo e descrição em pt-BR para a memória de cálculo.
CLASSES_DEPRECIACAO: Dict[str, Dict[str, Any]] = {
    "terreno": {
        "taxa_anual": 0.0,
        "vida_util_anos": None,
        "referencia": "RIR/2018 art. 307 — terrenos não são depreciáveis",
        "descricao": "Terrenos (não depreciável)",
    },
    "pre_operacional": {
        "taxa_anual": 0.0,
        "vida_util_anos": None,
        "referencia": "Ensaios/treinamento — despesa pré-operacional, não imobilizado em uso",
        "descricao": "Despesas pré-operacionais (não depreciável como imobilizado)",
    },
    "edificacoes": {
        "taxa_anual": 0.04,
        "vida_util_anos": 25,
        "referencia": "Anexo III — EDIFICAÇÕES",
        "descricao": "Edificações e benfeitorias",
    },
    "instalacoes": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III — INSTALAÇÕES",
        "descricao": "Instalações (elétricas, hidráulicas, telefonia, gases, ar, vapor)",
    },
    "moveis_utensilios": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III — Móveis e utensílios",
        "descricao": "Móveis e utensílios",
    },
    "maquinas_equipamentos": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III — cap. 84/85 (máquinas em geral)",
        "descricao": "Máquinas, aparelhos e equipamentos industriais",
    },
    "maquinas_equipamentos_quimica": {
        "taxa_anual": 0.20,
        "vida_util_anos": 5,
        "referencia": "Anexo III, nota 2 — indústria química",
        "descricao": "Máquinas/equipamentos/instalações industriais na indústria química",
    },
    "informatica_ti": {
        "taxa_anual": 0.20,
        "vida_util_anos": 5,
        "referencia": "Anexo III — NCM 8471",
        "descricao": "Máquinas automáticas de processamento de dados (TI)",
    },
    "veiculos_passageiros": {
        "taxa_anual": 0.20,
        "vida_util_anos": 5,
        "referencia": "Anexo III — NCM 8703",
        "descricao": "Automóveis de passageiros e veículos de uso misto",
    },
    "veiculos_carga": {
        "taxa_anual": 0.25,
        "vida_util_anos": 4,
        "referencia": "Anexo III — NCM 8704",
        "descricao": "Veículos de transporte de mercadorias (caminhões, caminhonetes de carga, furgões)",
    },
    "veiculos_uso_especial": {
        "taxa_anual": 0.25,
        "vida_util_anos": 4,
        "referencia": "Anexo III — NCM 8705",
        "descricao": "Veículos de usos especiais (guindaste, betoneira, oficina etc.)",
    },
    "onibus": {
        "taxa_anual": 0.25,
        "vida_util_anos": 4,
        "referencia": "Anexo III — NCM 8702",
        "descricao": "Veículos para transporte de 10 ou mais pessoas (ônibus)",
    },
    "tratores": {
        "taxa_anual": 0.25,
        "vida_util_anos": 4,
        "referencia": "Anexo III — NCM 8701",
        "descricao": "Tratores (exceto carros-tratores NCM 8709)",
    },
    "motocicletas": {
        "taxa_anual": 0.25,
        "vida_util_anos": 4,
        "referencia": "Anexo III — NCM 8711",
        "descricao": "Motocicletas e ciclomotores",
    },
    "veiculos_internos": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III — NCM 8709",
        "descricao": "Veículos de fábricas/armazéns sem dispositivo de elevação; carros-tratores de estações",
    },
    "maquinas_movimentacao_carga": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III — NCM 8426-8428",
        "descricao": "Guindastes, empilhadeiras, pontes rolantes, elevadores e transportadores",
    },
    "maquinas_construcao": {
        "taxa_anual": 0.25,
        "vida_util_anos": 4,
        "referencia": "Anexo III — NCM 8479.10",
        "descricao": "Máquinas para obras públicas, construção civil e movimento de terra",
    },
    "aves_producao": {
        "taxa_anual": 0.50,
        "vida_util_anos": 2,
        "referencia": "Anexo III — NCM 0105",
        "descricao": "Aves domésticas (galos, galinhas, patos, gansos, perus, galinhas-d'angola)",
    },
    "animais_producao": {
        "taxa_anual": 0.20,
        "vida_util_anos": 5,
        "referencia": "Anexo III — NCM 0101-0104",
        "descricao": "Animais de produção/trabalho (equinos, bovinos, suínos, ovinos, caprinos)",
    },
    "montagem_engenharia": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III, nota 3 — partes/acessórios integram a base do bem a que se incorporam",
        "descricao": "Montagem e engenharia incorporadas ao ativo (taxa do bem principal)",
    },
    "outros_bens": {
        "taxa_anual": 0.10,
        "vida_util_anos": 10,
        "referencia": "Anexo III — classe residual (bens móveis não listados)",
        "descricao": "Outros bens móveis (residual — revisar classe)",
    },
}

# Coeficiente de aceleração por turnos de trabalho (RIR/2018, art. 323):
# bens móveis em 1 turno de 8h → ×1,0; 2 turnos → ×1,5; 3 turnos → ×2,0.
COEF_TURNOS_8H: Dict[int, float] = {1: 1.0, 2: 1.5, 3: 2.0}

# Mapeamento das 9 categorias do orçamento discriminado (capex_extract /
# engine._resolve_itemized_inputs) para a classe default do Anexo III.
CATEGORIA_TO_CLASSE: Dict[str, str] = {
    "maquinas_equipamentos": "maquinas_equipamentos",
    "moveis_utensilios": "moveis_utensilios",
    "obras_civis": "edificacoes",
    "veiculo": "veiculos_passageiros",
    "instalacoes": "instalacoes",
    "montagem_engenharia": "montagem_engenharia",
    "ensaios_operacionais": "pre_operacional",
    "treinamento": "pre_operacional",
    "terreno": "terreno",
}

# Refino por descrição (texto normalizado: minúsculas, sem acento). Ordem:
# classes mais específicas primeiro — "caminhão betoneira" é uso especial
# antes de ser caminhão; "galinha poedeira" é ave antes de animal.
_REFINO_DESCRICAO: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("aves_producao", ("galinha", "poedeira", "aves", "pintada", "pato",
                       "peru ", "ganso", "matriz pesada", "frango de corte",
                       "ave ", "codorna")),
    ("animais_producao", ("bovino", "vaca", "touro", "matriz", "reprodutor",
                          "equino", "cavalo", "suino", "porco", "caprino",
                          "ovino", "bufalo", "animal")),
    ("informatica_ti", ("computador", "notebook", "servidor", "desktop",
                        "impressora", "terminal pdv", "tablet", "software",
                        "sistema de gestao", "informatica")),
    ("tratores", ("trator", "retroescavadeira", "escavadeira", "pa carregadeira",
                  "motoniveladora", "patrol")),
    ("maquinas_construcao", ("perfuratriz", "compactador", "rolo compressor",
                             "betoneira de obra", "andaime", "grua")),
    ("veiculos_uso_especial", ("caminhao guindaste", "caminhao betoneira",
                               "auto socorro", "veiculo oficina",
                               "caminhao de combate")),
    ("motocicletas", ("motocicleta", "moto ", "motoneta", "scooter")),
    ("onibus", ("onibus", "micro-onibus", "microonibus", "van 15",
                "van 16", "van 19", "van 20")),
    ("veiculos_carga", ("caminhao", "caminhonete", "pickup", "carreta",
                        "bitrem", "furgao", "bau refrigerado", "truck",
                        "toco", "bitruck")),
    ("veiculos_internos", ("veiculo interno", "carro trator", "rebocador")),
    ("maquinas_movimentacao_carga", ("empilhadeira", "guindaste", "ponte rolante",
                                     "portico", "elevador", "talha",
                                     "transportador", "esteira rolante")),
    ("veiculos_passageiros", ("carro", "automovel", "suv", "camioneta",
                              "utilitario", "veiculo")),
)

_CATEGORIAS_SEM_DEPRECIACAO = frozenset({"terreno", "pre_operacional"})


def _norm(txt: Any) -> str:
    t = unicodedata.normalize("NFKD", str(txt or ""))
    return "".join(c for c in t if not unicodedata.combining(c)).lower()


def classe_por_categoria(categoria: Any) -> str:
    """Classe default do Anexo III para uma categoria do orçamento
    discriminado. Categoria desconhecida → ``outros_bens`` (residual)."""
    chave = re.sub(r"[^a-z0-9]+", "_", _norm(categoria)).strip("_")
    return CATEGORIA_TO_CLASSE.get(chave, "outros_bens")


def refinar_classe_por_descricao(classe_base: str, descricao: Any) -> str:
    """Refina a classe default pela descrição do bem (ex.: categoria
    ``veiculo`` + "caminhão" → ``veiculos_carga``; categoria
    ``maquinas_equipamentos`` + "empilhadeira" → ``maquinas_movimentacao_carga``).
    Sem match → ``classe_base`` inalterada."""
    desc = _norm(descricao)
    if not desc:
        return classe_base
    for classe, keywords in _REFINO_DESCRICAO:
        if any(kw in desc for kw in keywords):
            return classe
    return classe_base


def classificar_item(
    categoria: Any,
    descricao: Any = "",
    classe_explicita: Any = None,
    industria_quimica: bool = False,
) -> Tuple[str, bool]:
    """Resolve a classe de depreciação de um item CAPEX.

    Precedência: ``classe_explicita`` válida → refinamento por descrição →
    classe default da categoria → ``outros_bens``. Quando
    ``industria_quimica=True``, máquinas/instalações passam à nota 2 do
    Anexo III (20% a.a. / 5 anos) — exceto itens cuja classe explícita não
    seja industrial (veículos, TI, animais, edificações).

    Retorna ``(classe, resolvida_por_fallback)``.
    """
    if classe_explicita:
        chave = re.sub(r"[^a-z0-9]+", "_", _norm(classe_explicita)).strip("_")
        if chave in CLASSES_DEPRECIACAO:
            return chave, False
        return "outros_bens", True
    classe = refinar_classe_por_descricao(classe_por_categoria(categoria), descricao)
    if (
        industria_quimica
        and classe in ("maquinas_equipamentos", "instalacoes", "montagem_engenharia",
                       "maquinas_movimentacao_carga", "outros_bens")
    ):
        classe = "maquinas_equipamentos_quimica"
    return classe, classe == "outros_bens"


def quota_mensal(valor: float, classe: str, coef_turnos: float = 1.0) -> float:
    """Quota mensal de depreciação linear: ``valor × taxa_anual × coef / 12``."""
    taxa = float(CLASSES_DEPRECIACAO.get(classe, CLASSES_DEPRECIACAO["outros_bens"])["taxa_anual"])
    return valor * taxa * coef_turnos / 12.0


def serie_anual_item(
    valor: float,
    classe: str,
    mes_inicio_operacao: int = 1,
    n_years: int = 6,
    coef_turnos: float = 1.0,
) -> List[float]:
    """Série anual de depreciação de um bem com pro-rata da entrada em operação.

    ``mes_inicio_operacao`` ∈ [1, 12] é o mês do Ano 1 em que o bem entra
    em condições de produzir: Ano 1 apura ``13 - m`` quotas mensais; os
    anos seguintes apuram 12, até esgotar a vida útil fiscal ou a base
    (``valor``). A quota mensal segue a taxa da classe × ``coef_turnos``
    (RIR/2018 art. 323); com aceleração, a vida útil efetiva encolhe na
    mesma proporção e o total depreciado nunca excede ``valor``.
    """
    cfg = CLASSES_DEPRECIACAO.get(classe, CLASSES_DEPRECIACAO["outros_bens"])
    taxa = float(cfg["taxa_anual"]) * coef_turnos
    vida_anos = cfg["vida_util_anos"]
    if valor <= 0.0 or taxa <= 0.0:
        return [0.0] * n_years
    vida_meses = float(vida_anos) * 12.0 / coef_turnos if vida_anos else float("inf")
    quota = valor * taxa / 12.0
    meses_ini = min(max(int(mes_inicio_operacao or 1), 1), 12)
    out: List[float] = []
    decorridos = 0.0
    depreciado = 0.0
    for t in range(n_years):
        meses_ano = float(13 - meses_ini if t == 0 else 12)
        meses_ano = max(0.0, min(meses_ano, vida_meses - decorridos))
        dep = min(quota * meses_ano, valor - depreciado)
        dep = max(0.0, dep)
        out.append(dep)
        decorridos += meses_ano
        depreciado += dep
    return out


def cronograma_mensal_item(
    valor: float,
    classe: str,
    mes_inicio_operacao: int = 1,
    meses: int = 72,
    coef_turnos: float = 1.0,
) -> List[Dict[str, float]]:
    """Cronograma mês a mês (m1..mN, o Ano 1 começa em m1) da quota de
    depreciação — pro-rata a partir de ``mes_inicio_operacao`` e corte na
    vida útil fiscal efetiva."""
    cfg = CLASSES_DEPRECIACAO.get(classe, CLASSES_DEPRECIACAO["outros_bens"])
    taxa = float(cfg["taxa_anual"]) * coef_turnos
    vida_anos = cfg["vida_util_anos"]
    quota = valor * taxa / 12.0
    vida_meses = float(vida_anos) * 12.0 / coef_turnos if vida_anos else 0.0
    meses_ini = min(max(int(mes_inicio_operacao or 1), 1), 12)
    linhas: List[Dict[str, float]] = []
    acumulada = 0.0
    for m in range(1, meses + 1):
        mes_do_projeto = m  # m1 = início do Ano 1
        ativo = (
            valor > 0.0
            and taxa > 0.0
            and m >= meses_ini
            and vida_meses > 0.0
            and (m - meses_ini) < vida_meses
        )
        dep = min(quota, valor - acumulada) if ativo else 0.0
        dep = max(0.0, dep)
        acumulada += dep
        linhas.append({
            "mes": mes_do_projeto,
            "depreciacao_mensal_rs": dep,
            "depreciacao_acumulada_rs": acumulada,
            "valor_residual_rs": max(0.0, valor - acumulada),
        })
    return linhas


# -----------------------------------------------------------------------------
# Resolver do motor — itens discriminados OU totais agregados por campo
# -----------------------------------------------------------------------------

# Campos agregados do MVPS → classe default (o mesmo mapeamento das
# categorias do orçamento discriminado — presets TO usam os campos
# agregados, que chegam aqui pelo mesmo caminho conceitual).
CAMPO_AGREGADO_TO_CLASSE: Dict[str, str] = {
    "terreno_realizado_rs": "terreno",
    "obras_civis_total_rs": "edificacoes",
    "maquinas_equipamentos_total_rs": "maquinas_equipamentos",
    "moveis_utensilios_total_rs": "moveis_utensilios",
    "veiculo_total_rs": "veiculos_passageiros",
    "instalacoes_total_rs": "instalacoes",
    "montagem_engenharia_total_rs": "montagem_engenharia",
    "ensaios_operacionais_total_rs": "pre_operacional",
    "treinamento_total_rs": "pre_operacional",
}

_CAMPO_AGREGADO_DESCRICAO: Dict[str, str] = {
    "terreno_realizado_rs": "Terreno (investimento realizado)",
    "obras_civis_total_rs": "Obras civis / edificações",
    "maquinas_equipamentos_total_rs": "Máquinas e equipamentos",
    "moveis_utensilios_total_rs": "Móveis e utensílios",
    "veiculo_total_rs": "Veículo(s)",
    "instalacoes_total_rs": "Instalações",
    "montagem_engenharia_total_rs": "Montagem e engenharia",
    "ensaios_operacionais_total_rs": "Ensaios operacionais (pré-operacional)",
    "treinamento_total_rs": "Treinamento (pré-operacional)",
}


def _valor_item(it: Dict[str, Any]) -> float:
    try:
        return float(it.get("quantidade", 0) or 0) * float(it.get("valor_unitario", 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def _entradas_depreciaveis(inp: Any) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Uniformiza o universo depreciável do projeto:

    - com ``itens_investimento`` discriminados → uma entrada por item
      (categoria + descrição refinam a classe; ``classe_depreciacao`` e
      ``mes_entrada``/``coef_turnos`` do item são respeitados);
    - sem itens → uma entrada por campo agregado de CAPEX do MVPS
      (presets TO e o caso-base chegam por este caminho).
    """
    avisos: List[str] = []
    entradas: List[Dict[str, Any]] = []
    quimica = bool(getattr(inp, "industria_quimica", False))
    if getattr(inp, "itens_investimento", None):
        for i, it in enumerate(inp.itens_investimento):
            if not isinstance(it, dict):
                continue
            valor = _valor_item(it)
            if valor <= 0.0:
                continue
            classe, fallback = classificar_item(
                it.get("categoria"), it.get("descricao"),
                it.get("classe_depreciacao"), quimica,
            )
            if fallback:
                avisos.append(
                    f"Item {i + 1} ('{str(it.get('descricao') or it.get('categoria') or '?')[:60]}') "
                    "sem classe clara — classificado como 'outros_bens' (10% a.a.); revise."
                )
            entradas.append({
                "descricao": str(it.get("descricao") or it.get("categoria") or f"item {i + 1}"),
                "categoria": str(it.get("categoria") or ""),
                "valor_rs": valor,
                "classe": classe,
                "mes_entrada": it.get("mes_entrada") or it.get("mes_inicio_operacao"),
                "coef_turnos": it.get("coef_turnos"),
            })
        return entradas, avisos
    for campo, classe in CAMPO_AGREGADO_TO_CLASSE.items():
        valor = float(getattr(inp, campo, 0.0) or 0.0)
        if valor <= 0.0:
            continue
        if quimica and classe in ("maquinas_equipamentos", "instalacoes", "montagem_engenharia"):
            classe = "maquinas_equipamentos_quimica"
        entradas.append({
            "descricao": _CAMPO_AGREGADO_DESCRICAO[campo],
            "categoria": campo,
            "valor_rs": valor,
            "classe": classe,
            "mes_entrada": None,
            "coef_turnos": None,
        })
    return entradas, avisos


def coef_turnos_valido(turnos: Any) -> float:
    """Coeficiente de aceleração do RIR/2018 art. 323 (1→×1,0; 2→×1,5; 3→×2,0).
    Inteiro fora de {1,2,3} → 1,0 (conservador: sem aceleração indevida)."""
    try:
        return COEF_TURNOS_8H.get(int(turnos), 1.0)
    except (TypeError, ValueError):
        return 1.0


def resolver_depreciacao_projeto(
    inp: Any,
    n_years: int,
    mes_inicio_operacao: int = 1,
) -> Tuple[List[float], Dict[str, Any]]:
    """Depreciação anual do projeto no modo ``in1700_item``.

    Retorna ``(serie_anual, detalhe)`` — ``serie_anual`` é o vetor que
    alimenta o nó ``depreciacao`` do DAG; ``detalhe`` é a memória de
    cálculo por item (classe, taxa, quota mensal, série e cronograma
    mensal), exposta no bloco ``depreciacao_in1700`` do resultado.
    """
    mes_ini = min(max(int(mes_inicio_operacao or 1), 1), 12)
    coef_global = coef_turnos_valido(getattr(inp, "turnos_trabalho_8h", 1))
    entradas, avisos = _entradas_depreciaveis(inp)
    serie = [0.0] * n_years
    itens_detalhe: List[Dict[str, Any]] = []
    por_classe: Dict[str, Dict[str, float]] = {}
    for e in entradas:
        coef = coef_turnos_valido(e.get("coef_turnos")) if e.get("coef_turnos") else coef_global
        mes_item = e.get("mes_entrada")
        mes_item = min(max(int(mes_item), 1), 12) if mes_item else mes_ini
        serie_item = serie_anual_item(
            e["valor_rs"], e["classe"], mes_item, n_years, coef,
        )
        cfg = CLASSES_DEPRECIACAO[e["classe"]]
        quota = e["valor_rs"] * float(cfg["taxa_anual"]) * coef / 12.0
        for t in range(n_years):
            serie[t] += serie_item[t]
        agg = por_classe.setdefault(e["classe"], {"valor_base_rs": 0.0, "depreciacao_ano1_rs": 0.0})
        agg["valor_base_rs"] += e["valor_rs"]
        agg["depreciacao_ano1_rs"] += serie_item[0]
        itens_detalhe.append({
            "descricao": e["descricao"],
            "categoria": e["categoria"],
            "classe": e["classe"],
            "referencia": cfg["referencia"],
            "valor_base_rs": round(e["valor_rs"], 2),
            "taxa_anual_pct": round(float(cfg["taxa_anual"]) * 100.0, 4),
            "vida_util_anos": cfg["vida_util_anos"],
            "coef_turnos": coef,
            "mes_inicio_operacao": mes_item,
            "quota_mensal_rs": round(quota, 2),
            "depreciacao_anual_rs": [round(x, 2) for x in serie_item],
        })
    detalhe = {
        "versao_tabela": DEPRECIACAO_TABELA_VERSAO,
        "fonte": DEPRECIACAO_FONTE,
        "fonte_url": DEPRECIACAO_FONTE_URL,
        "metodo": "in1700_item",
        "mes_inicio_operacao": mes_ini,
        "coef_turnos_global": coef_global,
        "industria_quimica": bool(getattr(inp, "industria_quimica", False)),
        "universo": "itens_discriminados" if getattr(inp, "itens_investimento", None) else "campos_agregados",
        "itens": itens_detalhe,
        "por_classe": {
            k: {"valor_base_rs": round(v["valor_base_rs"], 2),
                "depreciacao_ano1_rs": round(v["depreciacao_ano1_rs"], 2)}
            for k, v in sorted(por_classe.items())
        },
        "depreciacao_anual_rs": [round(x, 2) for x in serie],
        "avisos": avisos,
    }
    return serie, detalhe


def mapear_capex_in1700(inputs: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Mapa consultivo CAPEX → classe para presets TO (dicionário de inputs
    de ``PRESETS_TO[i]["inputs"]``): devolve as classes do Anexo III que a
    composição de investimento do preset ativa. Função de leitura — não
    altera o preset."""
    out: List[Dict[str, Any]] = []
    itens = inputs.get("itens_investimento") or []
    if itens:
        for it in itens:
            valor = _valor_item(it)
            if valor <= 0.0:
                continue
            classe, _fb = classificar_item(it.get("categoria"), it.get("descricao"))
            out.append({"origem": "item", "descricao": it.get("descricao"),
                        "classe": classe, "valor_rs": round(valor, 2)})
        return out
    for campo, classe in CAMPO_AGREGADO_TO_CLASSE.items():
        valor = float(inputs.get(campo) or 0.0)
        if valor > 0.0:
            out.append({"origem": "campo_agregado", "campo": campo,
                        "classe": classe, "valor_rs": round(valor, 2)})
    return out
