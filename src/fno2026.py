"""Camada de cenários da Programação Financeira FNO 2026 (FILA-FNO26-01).

Centraliza três frentes normativas que modulam o cenário de viabilidade:

1. **Fator de Programa (FP)** da TFC — por porte/finalidade, aplicado sobre a
   taxa de referência (Res. CMN / Programação Financeira FNO 2026, Tabela de
   Fatores de Programa, Banco da Amazônia jan/2026);
2. **Bônus de Adimplência** — redução de 15% nos encargos de juros para
   contratos pagos rigorosamente em dia (Lei nº 10.177/2001, "Projecap"), com
   toggle opt-in de cenário;
3. **Tarifas BASA parametrizadas** — taxa de análise de crédito (≤ 1,25% do
   financiamento) e taxa de avaliação de garantias (≤ 0,5% do valor avaliado,
   teto de R$ 50 mil), lançadas como uso de capital no demonstrativo de
   usos e fontes.

Todas as constantes normativas residem em ``src/legal.py`` (baseline
estático incorporado ao código); FILA-RULES-01 adiciona a camada
*rules-as-code* — ``src/rules_fno.py`` resolve os mesmos parâmetros no
ruleset versionado ``rules/fno/*.json`` quando o ruleset está disponível e
a regra vigente (``effective_from``/``effective_to``). Semântica:

- ruleset indisponível → baseline ``legal.py`` (fail-open de disponibilidade);
- regra fora de vigência → baseline ``legal.py`` (regra expirada ignorada);
- hash/schema divergente → ``RulesIntegrityError`` (fail-closed — nunca
  calcula sobre base normativa adulterada).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from src import legal
from src import rules_fno

_FINALIDADES_FATOR_PROGRAMA = {"investimento", "giro_isolado", "inovacao", "infraestrutura"}

_RULE_PROGRAMACAO = "fno.programacao_financeira_2026"
_RULE_BONUS = "fno.bonus_adimplencia"


def _param_ruleset(rule_id: str, caminho: str, default: Any, on_date=None, rules_dir=None) -> Any:
    """Parâmetro normativo via ruleset versionado com fallback ao baseline legal.

    ``RulesNotAvailableError`` → ``default``; ``RulesIntegrityError`` propaga
    (fail-closed). Regra ausente/expirada ou caminho não resolvido → ``default``.
    """
    try:
        valor = rules_fno.parametro(
            rule_id, caminho, default=None, on_date=on_date, rules_dir=rules_dir
        )
    except rules_fno.RulesNotAvailableError:
        return default
    return default if valor is None else valor


def fator_programa(
    codigo_porte: str,
    finalidade: str = "investimento",
    valor_operacao_rs: Optional[float] = None,
    on_date=None,
    rules_dir=None,
) -> float:
    """Retorna o Fator de Programa (FP) oficial da TFC para porte/finalidade.

    Tabela da Programação Financeira FNO 2026 (Res. CMN — taxa efetiva do
    contrato = taxa de referência × FP × Fator de Localização):

    - ``investimento``: 0,7 (ROB ≤ R$ 4,8M) / 1,0 (R$ 4,8–90M) / 1,5
      (R$ 90–300M) / 1,8 (> R$ 300M);
    - ``giro_isolado``: 1,2 / 1,5 / 2,0 / 2,3 nas mesmas faixas;
    - ``inovacao``: 0,5 para operações de até R$ 1 milhão; 0,9 acima disso
      (PD&I em empresas de qualquer porte);
    - ``infraestrutura``: fator fixo 0,8 (água, esgoto e logística).

    FILA-RULES-01: parâmetros resolvidos no ruleset versionado
    ``rules/fno`` quando disponível e vigente; baseline ``legal.py`` em
    indisponibilidade ou regra expirada.
    """
    fin = (finalidade or "investimento").strip().lower()
    if fin not in _FINALIDADES_FATOR_PROGRAMA:
        raise ValueError(
            f"finalidade '{finalidade}' inválida — esperado uma de "
            f"{sorted(_FINALIDADES_FATOR_PROGRAMA)}."
        )

    if fin == "inovacao":
        valor = float(valor_operacao_rs or 0.0)
        limite = _param_ruleset(
            _RULE_PROGRAMACAO,
            "parametros.fator_programa.limite_operacao_inovacao_reduzido_rs",
            legal.LIMITE_OPERACAO_INOVACAO_FP_REDUZIDO_RS,
            on_date=on_date,
            rules_dir=rules_dir,
        )
        if valor <= float(limite):
            return float(_param_ruleset(
                _RULE_PROGRAMACAO,
                "parametros.fator_programa.inovacao_reduzido",
                legal.FATOR_PROGRAMA_INOVACAO_REDUZIDO,
                on_date=on_date,
                rules_dir=rules_dir,
            ))
        return float(_param_ruleset(
            _RULE_PROGRAMACAO,
            "parametros.fator_programa.inovacao_padrao",
            legal.FATOR_PROGRAMA_INOVACAO_PADRAO,
            on_date=on_date,
            rules_dir=rules_dir,
        ))
    if fin == "infraestrutura":
        return float(_param_ruleset(
            _RULE_PROGRAMACAO,
            "parametros.fator_programa.infraestrutura",
            legal.FATOR_PROGRAMA_INFRAESTRUTURA,
            on_date=on_date,
            rules_dir=rules_dir,
        ))

    codigo = (codigo_porte or "").strip().upper()
    faixa = legal.FAIXAS_PORTE_POR_CODIGO.get(codigo)
    if faixa is None:
        raise ValueError(
            f"codigo_porte '{codigo_porte}' inválido — esperado uma de "
            f"{sorted(legal.FAIXAS_PORTE_POR_CODIGO)}."
        )
    chave = "fator_programa_investimento" if fin == "investimento" else "fator_programa_giro_isolado"
    return float(_param_ruleset(
        _RULE_PROGRAMACAO,
        f"parametros.faixas_porte.{codigo}.{chave}",
        faixa[chave],
        on_date=on_date,
        rules_dir=rules_dir,
    ))


def bonus_adimplencia_pct(on_date=None, rules_dir=None) -> float:
    """Percentual de redução dos encargos vigente (ruleset → baseline legal)."""
    return float(_param_ruleset(
        _RULE_BONUS,
        "parametros.percentual_reducao_encargos",
        legal.BONUS_ADIMPLENCIA_FNO_PCT,
        on_date=on_date,
        rules_dir=rules_dir,
    ))


def resolver_taxa_juros_efetiva(
    taxa_nominal_aa: float,
    aplicar_bonus_adimplencia: bool = False,
    on_date=None,
    rules_dir=None,
) -> float:
    """Devolve a taxa efetiva anual com o Bônus de Adimplência, se ativo.

    Lei nº 10.177/2001 (Projecap, §1º do art. 5º da Lei nº 7.827/1989):
    pagamentos rigorosamente em dia reduzem os encargos em 15% —
    fator 0,85 sobre a taxa prefixada (MOTOR-OFICIAL-BASA §3.1-A).

    FILA-RULES-01: percentual resolvido no ruleset versionado
    (``fno.bonus_adimplencia``) quando vigente; baseline ``legal.py`` em
    indisponibilidade ou regra expirada.
    """
    nominal = max(0.0, float(taxa_nominal_aa or 0.0))
    pct = bonus_adimplencia_pct(on_date=on_date, rules_dir=rules_dir)
    return nominal * (1.0 - pct) if aplicar_bonus_adimplencia else nominal


def calcular_tarifas_basa(
    financiamento_rs: float,
    valor_garantias_rs: float,
    taxa_analise_pct: float,
    taxa_avaliacao_pct: float,
    teto_avaliacao_rs: float,
) -> Dict[str, Any]:
    """Apura as tarifas BASA do protocolo (Tabela de Tarifas de Serviços).

    - Taxa de análise de crédito: ``taxa_analise_pct`` × financiamento
      (envelope oficial ≤ 1,25% — validado no ``MinimumViableProjectInputs``);
    - Taxa de avaliação de garantias: ``taxa_avaliacao_pct`` × valor avaliado,
      limitada ao teto absoluto ``teto_avaliacao_rs`` (oficial R$ 50 mil).
    """
    fin = max(0.0, float(financiamento_rs or 0.0))
    gar = max(0.0, float(valor_garantias_rs or 0.0))
    teto = max(0.0, float(teto_avaliacao_rs or 0.0))

    analise = round(fin * float(taxa_analise_pct), 2)
    aval_bruta = round(gar * float(taxa_avaliacao_pct), 2)
    avaliacao = round(min(aval_bruta, teto), 2)

    return {
        "tarifa_analise_credito_rs": analise,
        "tarifa_avaliacao_garantias_rs": avaliacao,
        "teto_avaliacao_atingido": aval_bruta > teto > 0.0,
        "total_rs": round(analise + avaliacao, 2),
    }


def bloco_bonus_adimplencia(
    taxa_nominal_aa: float,
    aplicado: bool,
    economia_juros_total_rs: float,
    on_date=None,
    rules_dir=None,
) -> Dict[str, Any]:
    """Monta o bloco de saída do Bônus de Adimplência para ``res["fno_2026"]``."""
    taxa_efetiva = resolver_taxa_juros_efetiva(
        taxa_nominal_aa, aplicado, on_date=on_date, rules_dir=rules_dir
    )
    return {
        "aplicado": bool(aplicado),
        "percentual": bonus_adimplencia_pct(on_date=on_date, rules_dir=rules_dir),
        "taxa_juros_nominal_aa": round(float(taxa_nominal_aa), 6),
        "taxa_juros_efetiva_aa": round(taxa_efetiva, 6),
        "economia_juros_total_rs": round(float(economia_juros_total_rs), 2),
        "fonte_legal": (
            "Lei nº 10.177/2001 — Projecap: bônus de adimplência de 15% nos "
            "encargos para pagamentos rigorosamente em dia (§1º do art. 5º da "
            "Lei nº 7.827/1989); MOTOR-OFICIAL-BASA §3.1-A fator 0,85 sobre a TFC."
        ),
        "regra": (
            "Simulação contratual: a bonificação só é mantida se todas as "
            "parcelas forem pagas até o vencimento; atraso anula o bônus "
            "retroativamente."
            if aplicado
            else "Toggle desativado — encargos calculados pela taxa nominal contratada."
        ),
    }


def bloco_tarifas_basa(
    incluidas: bool,
    taxa_analise_pct: float,
    taxa_avaliacao_pct: float,
    valor_garantias_rs: float,
    teto_avaliacao_rs: float,
    tarifas: Dict[str, Any],
) -> Dict[str, Any]:
    """Monta o bloco de saída das tarifas BASA para ``res["fno_2026"]``."""
    return {
        "incluidas": bool(incluidas),
        "taxa_analise_credito_pct": float(taxa_analise_pct),
        "taxa_avaliacao_garantias_pct": float(taxa_avaliacao_pct),
        "valor_garantias_avaliadas_rs": round(float(valor_garantias_rs), 2),
        "teto_taxa_avaliacao_rs": round(float(teto_avaliacao_rs), 2),
        "teto_avaliacao_atingido": bool(tarifas.get("teto_avaliacao_atingido", False)),
        "total_rs": round(float(tarifas.get("total_rs", 0.0)), 2),
        "fonte_legal": legal.FONTE_NORMATIVA_FNO_2026,
        "regra": (
            "Tarifas cobradas do proponente com recursos próprios no ato do "
            "protocolo (não financiáveis) — registradas como uso de capital "
            "adicional no demonstrativo de usos e fontes."
        ),
    }


FONTE_GIRO = "Plano de Aplicação do FNO 2026, Banco da Amazônia, janeiro de 2026, páginas 79, 83 e 87"


def teto_giro(on_date=None, rules_dir=None) -> float:
    """Parte do financiamento total que pode ser giro associado, nas linhas empresariais do FNO."""
    def _p(campo: str, padrao: int) -> float:
        return float(_param_ruleset(_RULE_PROGRAMACAO, f"parametros.giro_associado.{campo}", padrao, on_date, rules_dir))
    return _p("teto_numerador", legal.TETO_GIRO_FNO[0]) / _p("teto_denominador", legal.TETO_GIRO_FNO[1])


def giro_no_financiamento(giro: float, total: float, pct_campo: float, fundo: str = "FNO") -> Optional[Dict[str, Any]]:
    """Quanto do financiamento é giro, contra o teto do fundo. Só informa: não corta o giro do cálculo.

    ``pct_campo`` é o que a pessoa digita, sobre os itens fixos financiados. O máximo do campo sai da
    mesma conta: baixar o giro também baixa o financiamento total.
    """
    if not total or total <= 0.01:
        return None
    fno = fundo == "FNO"
    teto, parte = teto_giro() if fno else TETO_GIRO_FCO, giro / total
    limite = "de 1/3 do financiamento total" if fno else "de 30% do financiamento"
    fonte = FONTE_GIRO if fno else FONTE_GIRO_FCO
    acima = parte > teto + 1e-6
    saida = {"giro_rs": round(giro, 2), "financiamento_rs": round(total, 2), "giro_pct": round(parte * 100, 2),
             "teto_pct": round(teto * 100, 2), "acima_do_teto": acima, "excede_rs": 0.0, "campo_max_pct": None,
             "fonte": fonte, "fundo": fundo}
    frase = (f"O giro associado é de {_rs(giro)} ({_n(parte * 100, 1)}% do financiamento). " + (
        "O FNO aceita até 1/3 do financiamento total nas linhas empresariais" if fno else
        "O FCO aceita até 30% do valor financiado nas linhas empresariais, ou 33% para MEI"))
    if acima:
        saida["excede_rs"] = round(giro - teto * total, 2)
        if pct_campo > 0:
            k = total / (giro + giro / pct_campo)
            saida["campo_max_pct"] = int(teto * k / (1 - teto * k) * 100 + 1e-9)
        frase += (f": passa {_rs(saida['excede_rs'])} do limite. O cálculo não foi cortado. Antes do protocolo, baixe o "
                  f"campo de giro associado de {_n(pct_campo * 100, 1).removesuffix(',0')}% para até "
                  f"{saida['campo_max_pct']}% e calcule de novo")
    else:
        frase += ", e o projeto está dentro"
    if acima:
        saida["alerta"] = (f"O giro associado passa do limite do {fundo} 2026, {limite}, em "
                           f"{_rs(saida['excede_rs'])}. Baixe o campo de giro associado para até {saida['campo_max_pct']}% e calcule de novo.")
    saida["texto"] = f"{frase} ({fonte})."
    return saida


def _n(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _rs(v: float) -> str:
    return f"R$ {_n(v)}"


# Programação do FCO 2026, 14ª edição (Sudeco), Tabela 26: até 30% do valor financiado; MEI, 33%.
TETO_GIRO_FCO = 0.30
FONTE_GIRO_FCO = "Programação do FCO 2026, Sudeco, 14ª edição, de 23/11/2026, página 52, Tabela 26"


def giro_do_resultado(result: Dict[str, Any], inp: Any) -> Optional[Dict[str, Any]]:
    """Giro do projeto contra o teto do fundo da região dele. FINAME é do BNDES e tem regra própria."""
    if "FINAME" in str(getattr(inp, "programa_fomento", "") or "").upper():
        return None
    fundo = legal.UF_TO_CONSTITUTIONAL_FUND.get(str(getattr(inp, "uf", "TO") or "TO").strip().upper(), ("",))[0]
    if fundo not in ("FNO", "FCO"):
        return None  # do FNE não há teto conferido aqui
    serie = (result.get("capital_giro_detalhado") or {}).get("fco_capital_giro_associado_rs") or [0]
    total = (result.get("usos_e_fontes") or {}).get("financiamento_fomento_rs") or 0
    g = giro_no_financiamento(float(serie[0] or 0), float(total),
                              float(getattr(inp, "pct_capital_giro_associado", 0) or 0), fundo)
    rural = str(getattr(inp, "setor", "") or "").upper() == "AGROPECUARIA" or "PRONAF" in str(
        getattr(inp, "programa_fomento", "") or "").upper()
    if g and rural:
        g["texto"] += (" Em linha rural a regra é outra: o custeio vai até 30% ou 40% do financiamento, conforme a linha. "
                       "Confirme com o banco." if fundo == "FNO" else
                       " Em linha rural a regra é outra: confirme com o banco.")
    return g


# Quadro 3 do Plano: sem ressalva, vale para linha verde. As demais linhas têm limite menor em Alta Renda.
FONTE_PARTICIPACAO = "Plano de Aplicação do FNO 2026, Banco da Amazônia, janeiro de 2026, página 21, Quadro 3"
_QUADRO3 = {"MINI_MICRO": "micro_pequeno_e_pequeno_medio", "PEQUENO": "micro_pequeno_e_pequeno_medio",
            "PEQUENO_MEDIO": "micro_pequeno_e_pequeno_medio", "MEDIO_I": "medio_i", "MEDIO_II": "medio_ii",
            "GRANDE": "grande"}


def participacao(tipologia: Any, porte: Optional[str] = None, setor: Any = None) -> Optional[Dict[str, Any]]:
    """Quanto dos itens o FNO pode financiar, pela tipologia do município e pelo porte.

    Sem o porte, ``pct`` é o maior limite e o texto diz como ele cai. Não tem relação com município
    prioritário, que muda os juros (Fator de Localização).
    """
    nome = str(tipologia or "")
    if not any(x in nome for x in ("Baixa", "Média", "Alta")):
        return None
    alta = "Alta Renda" in nome and str(setor or "").upper() != "INOVACAO_CTI"
    q = _param_ruleset(_RULE_PROGRAMACAO, "parametros.limite_financiavel_investimento_quadro3", None) or legal.QUADRO3_FNO
    if porte not in _QUADRO3:
        if alta:
            return {"pct": 100.0, "curto": "60% a 100%", "fonte": FONTE_PARTICIPACAO,
                    "texto": "até 100% dos itens para micro e pequena empresa e, nas maiores, de 60% a 80%, ou de 70% a "
                             "100% em linha verde"}
        return {"pct": 100.0, "curto": "100%", "fonte": FONTE_PARTICIPACAO,
                "texto": "até 100% dos itens (95% para grande empresa)"}
    verde = float(q[_QUADRO3[porte]]["alta_renda" if alta else "baixa_media_renda_florestal_cti"])
    comum = float(q["demais_linhas"].get(porte.lower(), verde)) if alta else verde
    texto = f"até {comum:.0f}% dos itens"
    if comum != verde:
        texto += f", ou {verde:.0f}% em linha verde"
    return {"pct": comum, "pct_linha_verde": verde, "curto": f"{comum:.0f}%", "texto": texto, "fonte": FONTE_PARTICIPACAO}


def linhas_com_teto_oficial(enquadramento: Dict[str, Any], inp: Any) -> Dict[str, Any]:
    """Põe na linha do FNO o limite do Quadro 3. No Tocantins, só Palmas é Alta Renda."""
    if enquadramento.get("fundo_constitucional_competente") != "FNO":
        return enquadramento
    palmas = str(getattr(inp, "uf", "")).upper() == "TO" and str(getattr(inp, "municipio", "")).strip().lower() == "palmas"
    limite = participacao("Alta Renda" if palmas else "Média Renda", enquadramento.get("porte_fno_codigo"),
                          getattr(inp, "setor", None))
    for linha in enquadramento.get("linhas_elegiveis") or []:
        if str(linha.get("linha", "")).startswith("FNO"):
            linha["teto_financiavel_pct"] = limite["pct"]
    return enquadramento
