"""Camada de linguagem simples (plain language) — UX-1.

Mapa estático e auditável de tradução jargão técnico → vocabulário do
produtor, conforme o Pilar P1 de
``docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`` e a fila de
auto-desenvolvimento (UX-1): ``NCG → 'dinheiro parado no giro'``,
``ICSD → 'folga de caixa p/ banco'``, ``TIR → 'rentabilidade'``.

Cada termo carrega:

- ``rotulo``: como o conceito aparece nos labels da UI (linguagem simples);
- ``tooltip``: exatamente 1 frase explicativa (atributo ``title``/popover);
- ``critico``: quando ``True``, o rótulo **e** o tooltip precisam constar
  literalmente em ``src/static_index.html`` — a cobertura é auditada por
  ``tests/test_plain_language.py``, que falha se algum dos dois sumir da
  página. É o contrato que mantém mapa e UI sincronizados.

O glossário também é exposto em runtime por ``GET /plain-language`` para
consumo por outros clientes (SPA, bot, docs gerados).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

PLAIN_LANGUAGE_VERSION = "1.0.0"


@dataclass(frozen=True)
class PlainTerm:
    """Uma entrada do dicionário jargão → linguagem do produtor."""

    termo: str  # nome técnico por extenso (com sigla entre parênteses)
    rotulo: str  # rótulo curto em linguagem simples
    tooltip: str  # explicação em exatamente 1 frase
    critico: bool = True  # cobertura obrigatória em static_index.html


PLAIN_LANGUAGE_MAP: Dict[str, PlainTerm] = {
    # --- métricas de retorno e solvência (seções críticas) ---
    "NCG": PlainTerm(
        termo="Necessidade de Capital de Giro (NCG)",
        rotulo="dinheiro parado no giro",
        tooltip="É o dinheiro que fica parado no estoque e nas vendas a prazo enquanto você paga fornecedor e salário antes de receber.",
    ),
    "ICSD": PlainTerm(
        termo="Índice de Cobertura do Serviço da Dívida (ICSD)",
        rotulo="folga de caixa p/ banco",
        tooltip="Quantas vezes o caixa gerado no ano cobre a parcela do financiamento — o piso mínimo depende da linha de crédito.",
    ),
    "TIR": PlainTerm(
        termo="Taxa Interna de Retorno (TIR)",
        rotulo="rentabilidade",
        tooltip="Quanto o projeto rende por ano, em %, como se fosse a taxa de uma aplicação.",
    ),
    "VPL": PlainTerm(
        termo="Valor Presente Líquido (VPL)",
        rotulo="dinheiro que sobra",
        tooltip="Quanto o projeto vale em dinheiro de hoje depois de pagar tudo — acima de zero, o negócio enriquece o dono.",
    ),
    "PEF": PlainTerm(
        termo="Ponto de Equilíbrio Financeiro (PEF)",
        rotulo="faturamento mínimo p/ pagar tudo",
        tooltip="Vendas mínimas no ano para quitar todos os custos e a parcela do financiamento.",
    ),
    "PEO": PlainTerm(
        termo="Ponto de Equilíbrio Operacional (PEO)",
        rotulo="faturamento mínimo p/ operar",
        tooltip="Vendas mínimas só para cobrir os custos fixos do ano, sem contar a parcela da dívida.",
    ),
    "PAYBACK": PlainTerm(
        termo="Payback Descontado",
        rotulo="tempo p/ o dinheiro voltar",
        tooltip="Em quantos anos o investimento volta para o bolso, já descontando o valor do dinheiro no tempo.",
    ),
    "DSCR": PlainTerm(
        termo="DSCR (Debt Service Coverage Ratio)",
        rotulo="folga de caixa p/ banco",
        tooltip="Mesma métrica do ICSD em sigla internacional: quantas vezes o caixa anual cobre a parcela do financiamento.",
    ),
    "EBITDA": PlainTerm(
        termo="EBITDA (LAJIDA)",
        rotulo="resultado antes do desgaste das máquinas",
        tooltip="O dinheiro que a operação gera por ano antes de pagar banco, imposto de renda e o desgaste das máquinas.",
    ),
    "EBIT": PlainTerm(
        termo="EBIT (LAJIR)",
        rotulo="resultado da operação",
        tooltip="O que a operação deixa por ano antes de pagar banco e imposto de renda, já descontado o desgaste das máquinas.",
    ),
    "TMA": PlainTerm(
        termo="Taxa Mínima de Atratividade (TMA)",
        rotulo="taxa mínima de comparação",
        tooltip="Taxa de referência para comparar o projeto — se render menos que ela, melhor deixar o dinheiro aplicado.",
    ),
    "WACC": PlainTerm(
        termo="Custo Médio Ponderado de Capital (WACC)",
        rotulo="custo médio do dinheiro",
        tooltip="Média ponderada do custo do dinheiro próprio e do emprestado, usada como taxa de desconto.",
    ),
    # --- demonstrativos e estrutura do projeto ---
    "CAPITAL_GIRO": PlainTerm(
        termo="Capital de Giro",
        rotulo="dinheiro para girar",
        tooltip="Recurso para pagar as contas do dia a dia (matéria-prima, salário, energia) até as vendas virarem caixa.",
    ),
    "USOS_FONTES": PlainTerm(
        termo="Usos e Fontes",
        rotulo="a balança: o que entra = o que sai",
        tooltip="Tudo que será gasto no projeto (usos) tem que ser exatamente igual a tudo que entra de recurso (fontes).",
    ),
    "FLUXO_CAIXA": PlainTerm(
        termo="Fluxo de Caixa Livre",
        rotulo="extrato do dinheiro de verdade",
        tooltip="O dinheiro que entra e sai do cofre ano a ano — diferente do lucro, que é conta de papel.",
    ),
    "DRE": PlainTerm(
        termo="Demonstração do Resultado do Exercício (DRE)",
        rotulo="demonstrativo de lucro",
        tooltip="Relatório ano a ano de receitas menos custos e impostos, mostrando o lucro contábil.",
    ),
    "MARGEM_LIQUIDA": PlainTerm(
        termo="Margem Líquida",
        rotulo="lucro limpo sobre as vendas",
        tooltip="Percentual das vendas que sobra como lucro depois de pagar todos os custos e impostos.",
    ),
    "VAR": PlainTerm(
        termo="Value at Risk (VaR)",
        rotulo="queda do VPL vs. base",
        tooltip="Queda do VPL em relação ao cenário base, no percentil 5 das simulações de preço e ocupação.",
    ),
    "DESVIO_PADRAO": PlainTerm(
        termo="Desvio Padrão",
        rotulo="espalhamento dos resultados",
        tooltip="O quanto os resultados simulados variam em torno da média — maior, mais incerto o projeto.",
    ),
    # --- fomento e insumos do formulário ---
    "FNO": PlainTerm(
        termo="Fundo Constitucional de Financiamento do Norte (FNO)",
        rotulo="crédito barato do governo",
        tooltip="Linha de financiamento com juros subsidiados do governo federal para empresas da Amazônia Legal, operada pelo Banco da Amazônia.",
    ),
    "ICMS": PlainTerm(
        termo="Imposto sobre Circulação de Mercadorias e Serviços (ICMS)",
        rotulo="imposto estadual da venda",
        tooltip="Imposto do estado cobrado sobre cada venda de mercadoria, já embutido no preço.",
    ),
    "BOM": PlainTerm(
        termo="Bill of Materials (BOM)",
        rotulo="receita do produto",
        tooltip="Lista de ingredientes e quantidades necessárias para produzir cada unidade do produto.",
    ),
    # --- termos disponíveis no glossário, sem cobertura exigida na UI ---
    "MARGEM_CONTRIBUICAO": PlainTerm(
        termo="Margem de Contribuição",
        rotulo="o que sobra de cada venda",
        tooltip="Quanto sobra de cada real vendido depois de pagar os custos que variam com a produção.",
        critico=False,
    ),
    "AMORTIZACAO": PlainTerm(
        termo="Amortização",
        rotulo="devolução do principal",
        tooltip="A parte da parcela que devolve o valor emprestado, sem contar os juros.",
        critico=False,
    ),
    "CARENCIA": PlainTerm(
        termo="Carência",
        rotulo="tempo antes de começar a pagar",
        tooltip="Meses iniciais em que se paga só juros (ou nada) enquanto a fábrica é montada e começa a vender.",
        critico=False,
    ),
}


def get_termo(key: str) -> Optional[PlainTerm]:
    """Retorna a entrada do glossário para ``key`` (ex.: ``"TIR"``), se existir."""
    return PLAIN_LANGUAGE_MAP.get(key.upper())


def rotulo(key: str) -> str:
    """Rótulo simples do termo; devolve a própria chave se desconhecida."""
    t = get_termo(key)
    return t.rotulo if t else key


def tooltip(key: str) -> str:
    """Tooltip de 1 frase do termo; string vazia se desconhecido."""
    t = get_termo(key)
    return t.tooltip if t else ""


def termos_criticos() -> Dict[str, PlainTerm]:
    """Subconjunto com cobertura obrigatória auditada em ``static_index.html``."""
    return {k: t for k, t in PLAIN_LANGUAGE_MAP.items() if t.critico}


def glossary() -> List[Dict[str, Any]]:
    """Glossário JSON-serializável (ordenação estável por chave) para a API."""
    return [
        {"key": key, **asdict(termo)}
        for key, termo in sorted(PLAIN_LANGUAGE_MAP.items())
    ]
