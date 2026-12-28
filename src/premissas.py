"""O que o cálculo usou sem a pessoa ter informado, e como as contas são feitas.

Só descreve: não muda nenhum valor. Fonte única para a tela, o PDF e a planilha, para
que ninguém leia o resultado como se viesse só dos dados declarados.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.engine import MinimumViableProjectInputs

_BASE = MinimumViableProjectInputs()


def _n(v: float, casas: int = 2) -> str:
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _rs(v: float, casas: int = 2) -> str:
    return f"R$ {_n(v, casas)}"


def _pct(v: float) -> str:
    return _n(v * 100, 2).rstrip("0").rstrip(",") + "%"


def _dias(v: float) -> str:
    return f"{v:.0f} dias"


_PESSOAL = "Ajustes técnicos, quadro de pessoal"
_FIXA = "fixa no cálculo"
_SEM_CAMPO = "ainda sem campo na tela"
_PADRAO = "padrão do sistema"
_ENVIADO = "enviado com o projeto ou pelo modelo escolhido"
_FORMULA = "fórmula do cálculo"

# (campos do motor, nome, texto do valor, onde se muda)
_PREMISSAS = (
    (("curva_ocupacao_capacidade",), "Quanto da quantidade anual é vendido em cada ano",
     lambda i: ", ".join(_pct(x) for x in i.curva_ocupacao_capacidade), _SEM_CAMPO),
    (("folha_direta_anual_rs", "folha_indireta_anual_rs"), "Folha de pagamento por ano, sem encargos",
     lambda i: _rs(i.folha_direta_anual_rs + i.folha_indireta_anual_rs), _PESSOAL),
    (("encargos_sociais_pct",), "Encargos sobre a folha", lambda i: _pct(i.encargos_sociais_pct), _SEM_CAMPO),
    (("pro_labore_mensal_total_rs",), "Retirada mensal dos sócios",
     lambda i: _rs(i.pro_labore_mensal_total_rs), _SEM_CAMPO),
    (("consumo_energia_cap_plena_kwh", "tarifa_energia_kwh", "aliquota_icms_energia"), "Energia elétrica",
     lambda i: f"{_n(i.consumo_energia_cap_plena_kwh, 0)} kWh por ano na quantidade cheia, a "
               f"{_rs(i.tarifa_energia_kwh, 5)} por kWh mais {_pct(i.aliquota_icms_energia)} de ICMS", _SEM_CAMPO),
    (("coef_mat_secundario_por_kg", "preco_mat_secundario_kg"), "Insumo secundário (no charque, sal)",
     lambda i: f"{_n(i.coef_mat_secundario_por_kg)} kg por kg de produto, a "
               f"{_rs(i.preco_mat_secundario_kg)} o quilo", _SEM_CAMPO),
    (("pct_vendas_a_prazo", "prazo_medio_vendas_dias"), "Vendas a prazo",
     lambda i: f"{_pct(i.pct_vendas_a_prazo)} das vendas, em {_dias(i.prazo_medio_vendas_dias)}", _SEM_CAMPO),
    (("prazo_estoque_mp_dias", "prazo_estoque_ms_dias", "prazo_estoque_pa_dias", "prazo_caixa_minimo_dias",
      "prazo_fornecedores_dias"), "Prazos do capital de giro",
     lambda i: f"estoques de {_dias(i.prazo_estoque_mp_dias)}, caixa de {_dias(i.prazo_caixa_minimo_dias)}, "
               f"fornecedores em {_dias(i.prazo_fornecedores_dias)}", _SEM_CAMPO),
    (("pct_rob_desconto_duplicatas", "prazo_desconto_duplicatas_dias"), "Desconto de duplicatas",
     lambda i: f"{_pct(i.pct_rob_desconto_duplicatas)} da receita, por {_dias(i.prazo_desconto_duplicatas_dias)}",
     _SEM_CAMPO),
    (("garantias_oferecidas",), "Garantias citadas nos documentos",
     lambda i: "; ".join(str(g) for g in i.garantias_oferecidas), "Ajustes técnicos, garantias oferecidas"),
    (("taxa_elaboracao_projeto_pct_fin",), "Custo de elaborar o projeto",
     lambda i: f"{_pct(i.taxa_elaboracao_projeto_pct_fin)} do financiamento", _SEM_CAMPO),
)

# Escritas na própria fórmula do motor (custo_emb, transporte, seguros, desp_*).
_FIXAS = (
    ("Embalagem", "sacos e caixas do charque, cerca de R$ 0,11 por kg, para qualquer produto"),
    ("Transporte", "R$ 6.000,00 por ano"),
    ("Manutenção e seguros", "0,5% do investimento fixo, mais 0,35% das obras e 1% das máquinas, por ano"),
    ("Despesas de venda e de administração", "1,5% e 3% da receita, além da retirada dos sócios"),
)


def tma_usada_pct(result: Dict[str, Any], inp: Any) -> str:
    """TMA que o motor usou de fato: difere da informada no custo de capital e na Selic."""
    tma = (result.get("auditoria_grafo") or {}).get("tma_efetiva_aa")
    return _pct(tma if isinstance(tma, (int, float)) else getattr(inp, "tma_desconto_anual", 0.12))


def _do_modelo(campo: str, inputs: Optional[Dict[str, Any]], inp: Any) -> bool:
    """Não veio no pedido; ou, sem o pedido à mão, está igual ao modelo."""
    if inputs is not None:
        return inputs.get(campo) is None
    return getattr(inp, campo, None) == getattr(_BASE, campo)


def premissas_do_modelo(inp: Any, inputs: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
    quadro = getattr(inp, "quadro_pessoal", None) or []
    saida = []
    for campos, nome, valor, onde in _PREMISSAS:
        if onde == _PESSOAL and quadro:
            mes = sum(float(q.get("quantidade") or 0) * float(q.get("salario_mensal") or 0) for q in quadro)
            gente = sum(float(q.get("quantidade") or 0) for q in quadro)
            saida.append({"nome": "Equipe, sem encargos", "valor": f"{_n(gente, 0)} {'pessoa' if gente == 1 else 'pessoas'}, {_rs(mes)} por mês",
                          "origem": _ENVIADO, "onde_mudar": onde})
            continue
        padrao = any(_do_modelo(c, inputs, inp) for c in campos)
        # Veio com o projeto (do modelo escolhido, por exemplo) mas a tela não mostra: também é dito.
        if padrao or onde == _SEM_CAMPO:
            saida.append({"nome": nome, "valor": valor(inp), "origem": _PADRAO if padrao else _ENVIADO, "onde_mudar": onde})
    return saida + [{"nome": n, "valor": v, "origem": _FORMULA, "onde_mudar": _FIXA} for n, v in _FIXAS]


_REGIME = {
    "lucro_real": "Lucro Real: IRPJ de 15%, mais 10% acima de R$ 240 mil por ano, e CSLL de 9%",
    "lucro_presumido": "Lucro Presumido: IRPJ e CSLL sobre 8% e 12% da receita",
    "simples_anexo_ii": "Simples Nacional, Anexo II: imposto único sobre a receita",
}


def _nota_credito(result: Dict[str, Any], inp: Any) -> List[str]:
    """Por que o crédito não é o percentual digitado vezes o investimento."""
    uf = result.get("usos_e_fontes") or {}
    credito, total = float(uf.get("financiamento_fomento_rs") or 0), float(uf.get("usos_total_rs") or 0)
    if credito <= 0 or total <= 0:
        return []
    return [
        f"O financiamento, de {_rs(credito)}, é {_n(credito / total * 100, 1)}% do investimento total, de {_rs(total)}. "
        f"Os {_pct(inp.pct_financiamento_fomento)} informados valem só para obras, máquinas, veículos, instalações e "
        "custo do projeto, e sobre esse crédito entram "
        f"{_pct(inp.pct_capital_giro_associado)} de giro. Terreno, móveis e o resto do capital de giro ficam por conta "
        "do projeto."]


def _notas_imposto(inp: Any) -> List[str]:
    regime = _REGIME.get(
        str(getattr(inp, "regime_tributario", "legado")),
        "convenção da planilha de origem, que não é um regime da lei: CSLL de 9,09% e IRPJ de 25%, ou de 30% quando o "
        "lucro do ano passa de R$ 180 mil")
    notas = [f"Imposto sobre o lucro: {regime}. Muda-se em Ajustes técnicos, regime tributário."]
    icms = _pct(float(getattr(inp, "aliquota_icms_vendas", 0) or 0))
    if str(getattr(inp, "setor", "")).upper().startswith("SERVI"):
        notas.append(
            f"Serviço paga ISS, que este cálculo não tem. No lugar, ele cobra {icms} de ICMS sobre a venda: informe em "
            "Ajustes técnicos a alíquota que vale para o seu serviço.")
    elif str(getattr(inp, "regime_consumo", "legado")) == "legado":
        notas.append(
            f"O cálculo cobra {icms} de ICMS sobre a venda e desconta o crédito das compras. Redução de programa "
            "estadual, quando citada, é possibilidade a pedir e não entra na conta.")
    return notas


def notas_do_metodo(result: Dict[str, Any], inp: Any) -> List[str]:
    """As convenções que mudam a leitura do VPL, ditas em uma frase cada."""
    notas = [
        "O VPL soma os saldos de cada ano já depois de pagar o banco e desconta o investimento inteiro no início, "
        "inclusive a parte financiada. É a convenção da planilha de origem: o número fica menor que o VPL só do "
        "projeto e que o VPL só do sócio.",
        "Não entram o valor de revenda dos bens nem a volta do capital de giro no fim do prazo.",
    ]
    notas = _nota_credito(result, inp) + _notas_imposto(inp) + notas
    dre = result.get("dre_detalhada") or {}
    fora = [("IRPJ", (dre.get("irpj_rs") or [0])[-1])]
    if getattr(inp, "csll_em_caixa", False):
        fora.append(("CSLL", (dre.get("csll_rs") or [0])[-1]))
    fora = [(n, float(v or 0)) for n, v in fora if float(v or 0) > 0.005]
    if fora:
        notas.append(
            "O imposto de um ano é pago no ano seguinte. O do último ano ("
            + " e ".join(f"{n} de {_rs(v)}" for n, v in fora)
            + ") seria pago depois do prazo analisado e não foi descontado do VPL.")
    divida = result.get("cronograma_divida") or []
    resto = float((divida[-1].get("saldo_devedor_final_rs") if divida else 0) or 0)
    if resto > 1:
        notas.append(f"O prazo analisado termina com {_rs(resto)} ainda por pagar ao banco, que o VPL não desconta.")
    return notas


def bloco(result: Dict[str, Any], inp: Any, inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {"premissas": premissas_do_modelo(inp, inputs), "metodo": notas_do_metodo(result, inp)}
