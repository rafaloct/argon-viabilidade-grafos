"""Ajuda contextual inline — UX-3 (Pilar P3 do rework de UX).

Cards "por que pedimos isso" nos campos sensíveis (faturamento, dívidas,
garantias, sócios) + exercícios de pensamento por etapa do wizard,
conforme ``docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`` §3-P3 e a
recomendação Code for America de explicar **por que** cada dado sensível
é pedido — reforçando segurança nas perguntas de ansiedade (renda,
dívidas, garantias).

Cada card carrega:

- ``titulo``: nome do bloco sensível em linguagem simples;
- ``por_que``: por que o banco/motor precisa do dado;
- ``onde_encontrar``: onde o produtor acha a informação
  ("fature os últimos 12 meses no seu bloco de notas");
- ``exemplo``: um exemplo preenchido em linguagem do produtor;
- ``critico``: quando ``True``, todos os textos precisam constar
  literalmente em ``src/static_index.html`` — cobertura auditada por
  ``tests/test_ux3_contextual_help.py``.

Os exercícios de pensamento (1 por etapa do wizard, etapas 1–6) viram a
caixa "Pense com calma" dentro de cada painel ``data-wstage`` — ex.:
"some ração + frete + embalagem por saco" na etapa de Custos.

O conteúdo também é exposto em runtime por ``GET /contextual-help``
para consumo por outros clientes (SPA, bot, documentos).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional

from src.legal import RESUMO_PISOS_COBERTURA_GARANTIA_LINHAS

CONTEXTUAL_HELP_VERSION = "1.0.0"


@dataclass(frozen=True)
class SensitiveFieldCard:
    """Card inline "por que pedimos isso" de um campo sensível."""

    campo: str  # nome do campo/bloco sensível
    titulo: str  # título curto exibido no topo do card
    por_que: str  # por que o dado é necessário
    onde_encontrar: str  # onde o produtor encontra o dado
    exemplo: str  # exemplo preenchido
    critico: bool = True  # cobertura obrigatória em static_index.html


@dataclass(frozen=True)
class StageExercise:
    """Exercício de pensamento exibido no painel de uma etapa do wizard."""

    etapa: int  # número da etapa do wizard (1–6)
    slug: str  # nome da etapa (Identificação, Custos, ...)
    pergunta: str  # convite ao exercício em linguagem simples
    critico: bool = True  # cobertura obrigatória em static_index.html


SENSITIVE_FIELD_CARDS: Dict[str, SensitiveFieldCard] = {
    "FATURAMENTO": SensitiveFieldCard(
        campo="Preço de venda e capacidade (faturamento projetado)",
        titulo="Faturamento — quanto a empresa vende",
        por_que="O banco precisa saber quanto entra de dinheiro por ano para conferir se a parcela cabe no caixa — preço de venda vezes quantidade é a conta mais importante do projeto.",
        onde_encontrar="Some as vendas dos últimos 12 meses no seu bloco de notas ou nos comprovantes — um chute honesto já serve para a simulação.",
        exemplo="Ex.: 500 sacas de farinha por mês a R$ 80 cada = R$ 40.000 de faturamento por mês.",
    ),
    "DIVIDAS": SensitiveFieldCard(
        campo="Financiamento (taxa, % financiado, carência e parcelas)",
        titulo="Dívidas — o que você vai dever ao banco",
        por_que="A taxa, o percentual financiado e a carência definem o tamanho da parcela que sai do caixa todo mês — e se você já tem dívidas, o banco desconta essas parcelas antes de aprovar um novo crédito.",
        onde_encontrar="Anote num papel as parcelas que você já paga hoje (carnês, empréstimos, cheque especial) e some o total mensal.",
        exemplo="Ex.: FNO a 8% ao ano, 80% financiado, 24 meses de carência — a parcela só começa depois que a fábrica já está vendendo.",
    ),
    "GARANTIAS": SensitiveFieldCard(
        campo="Garantias oferecidas ao banco",
        titulo="Garantias — o que responde pela dívida",
        por_que=(
            "É o que o banco pode retomar se a parcela não for paga — garantias bem listadas "
            "destravam a análise no comitê de crédito. A cobertura mínima depende da linha de "
            f"crédito: {RESUMO_PISOS_COBERTURA_GARANTIA_LINHAS}."
        ),
        onde_encontrar="Some o valor dos bens da empresa (máquinas, veículo, imóvel) nas notas fiscais ou na escritura — o padrão aval dos sócios mais alienação dos bens financiados já costuma bastar.",
        exemplo="Ex.: Alienação fiduciária das máquinas; aval dos sócios; terreno da fábrica (matrícula 12.345).",
    ),
    "SOCIOS": SensitiveFieldCard(
        campo="Contrapartida dos sócios (capital próprio investido)",
        titulo="Sócios — a parte que sai do seu bolso",
        por_que="O fundo não financia 100%: o que os sócios já colocaram do bolso (terreno, obra paga, dinheiro aplicado) é a contrapartida — a prova de compromisso que o banco exige.",
        onde_encontrar="Some o que os sócios já investiram: terreno (escritura ou matrícula), obra pronta, máquinas próprias ou dinheiro aplicado no negócio.",
        exemplo="Ex.: terreno de R$ 18.000 já integralizado + R$ 30.000 em caixa dos sócios = R$ 48.000 de contrapartida.",
    ),
}

STAGE_EXERCISES: List[StageExercise] = [
    StageExercise(
        etapa=1,
        slug="Identificação",
        pergunta="Escreva num papel: o que você produz, para quem vende e quanto vendeu no mês mais fraco do ano passado — esse número já é metade da etapa.",
    ),
    StageExercise(
        etapa=2,
        slug="Enquadramento",
        pergunta="Pergunte ao seu contador: qual regime de imposto a empresa usa hoje? Se não tiver contador, deixe o padrão — você confere tudo na Revisão.",
    ),
    StageExercise(
        etapa=3,
        slug="Custos",
        pergunta="Some tudo o que entra numa unidade do seu produto — matéria-prima, frete, embalagem e mão de obra direta (ex.: ração + frete + embalagem por saco). Esse total é o seu custo por unidade.",
    ),
    StageExercise(
        etapa=4,
        slug="Financeiro",
        pergunta="Pense no ano inteiro: qual mês a sua conta aperta mais? A parcela do financiamento tem que caber até nesse mês — anote o valor que você paga sem sufoco.",
    ),
    StageExercise(
        etapa=5,
        slug="Documentos",
        pergunta="Liste no papel os bens que podem virar garantia (máquinas, veículo, o imóvel da empresa) e quem pode ser avalista — é exatamente o que o gerente do banco vai pedir.",
    ),
    StageExercise(
        etapa=6,
        slug="Revisão",
        pergunta="Leia o resumo em voz alta ou mostre para alguém de confiança: se um número parecer estranho para você, provavelmente está — volte na etapa e corrija antes de recalcular.",
    ),
]


def get_card(key: str) -> Optional[SensitiveFieldCard]:
    """Retorna o card do campo sensível ``key`` (ex.: ``"GARANTIAS"``), se existir."""
    return SENSITIVE_FIELD_CARDS.get(key.upper())


def get_exercise(etapa: int) -> Optional[StageExercise]:
    """Retorna o exercício de pensamento da etapa ``etapa`` (1–6), se existir."""
    for ex in STAGE_EXERCISES:
        if ex.etapa == etapa:
            return ex
    return None


def cards_criticos() -> Dict[str, SensitiveFieldCard]:
    """Cards com cobertura obrigatória auditada em ``static_index.html``."""
    return {k: c for k, c in SENSITIVE_FIELD_CARDS.items() if c.critico}


def exercicios_criticos() -> List[StageExercise]:
    """Exercícios com cobertura obrigatória auditada em ``static_index.html``."""
    return [e for e in STAGE_EXERCISES if e.critico]


def payload() -> Dict[str, Any]:
    """Conteúdo JSON-serializável para ``GET /contextual-help``."""
    return {
        "version": CONTEXTUAL_HELP_VERSION,
        "cards": [
            {"key": key, **asdict(card)}
            for key, card in sorted(SENSITIVE_FIELD_CARDS.items())
        ],
        "exercises": [asdict(ex) for ex in STAGE_EXERCISES],
    }
