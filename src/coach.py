"""Coach contextual determinístico — UX-4 (Camada A do Agente Companheiro).

Especificação: ``docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`` §4 Camada A
— painel inline que lê o estado do DAG do projeto e devolve sugestões
determinísticas por nó pendente (qual documento falta, qual campo
correlacionado pede confirmação), em templates auditáveis, **sem LLM na v1**
(padrão Code for America "start small": template primeiro, LLM só para
reformular em fase seguinte).

Fontes determinísticas reutilizadas:

- ``detect_missing_human_inputs`` — os 7 nós-raiz que nenhum conector público
  resolve (CNPJ/CPF, produto, capacidade, preço, ficha técnica, orçamento
  CAPEX e quadro de pessoal);
- ``detect_template_default_inheritance`` — os campos ``REQUIRES_CONFIRMATION``
  herdados do caso-base Charque (kg), expostos em ``/projects/evaluate`` como
  ``avisos_contaminacao_template`` (o ``alertas_integridade`` do vault doc 19);
- o resultado de ``/projects/evaluate`` (opcional) — insights de KPI lidos
  dos blocos ``solvencia_bancaria``, ``indicadores_viabilidade`` e
  ``analise_estresse`` gerados pelo FinancialViabilityDAG. Nenhum número é
  derivado aqui: o motor segue a única autoridade numérica.

Cada template carrega ``etapa`` (1–6 do wizard UX-2) para o painel filtrar o
insight no momento certo do preenchimento.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Mapping, Optional

from src.engine import (
    detect_missing_human_inputs,
    detect_template_default_inheritance,
)

COACH_VERSION = "1.0.0"

WIZARD_STAGES: Dict[int, str] = {
    1: "Identificação",
    2: "Enquadramento",
    3: "Custos",
    4: "Financeiro",
    5: "Documentos",
    6: "Revisão",
}


@dataclass(frozen=True)
class CoachNodeTemplate:
    """Template de coach de um nó-raiz pendente do DAG.

    ``documento`` responde "qual documento falta / ajuda a responder";
    ``o_que_fazer`` é a ação concreta dentro da plataforma.
    """

    node_id: str
    titulo: str
    etapa: int
    por_que: str
    o_que_fazer: str
    documento: str
    exemplo: str


NODE_TEMPLATES: Dict[str, CoachNodeTemplate] = {
    "cnpj_ou_cpf": CoachNodeTemplate(
        node_id="cnpj_ou_cpf",
        titulo="CNPJ da empresa ou CPF do produtor",
        etapa=1,
        por_que="Com o documento, a plataforma busca sozinha CNAE, situação cadastral e data de abertura — sem ele o banco nem abre a ficha de análise.",
        o_que_fazer="Digite o CNPJ ativo na etapa Identificação (ou o CPF, se for produtor rural sem empresa).",
        documento="Cartão CNPJ da Receita Federal ou certidão da Junta Comercial; para CPF, o próprio documento de identidade.",
        exemplo="Ex.: 00.000.000/0001-91 — confira no site da Receita se a situação está 'ativa'.",
    ),
    "produto_principal": CoachNodeTemplate(
        node_id="produto_principal",
        titulo="Produto principal e unidade de venda",
        etapa=1,
        por_que="Todo o motor de custos, preços e coeficientes depende de saber o que a empresa vende — um projeto de queijo não pode herdar parâmetros de charque.",
        o_que_fazer="Escreva o produto com a unidade entre parênteses na etapa Identificação.",
        documento="Nota fiscal de venda recente ou a descrição usada no registro da empresa.",
        exemplo="Ex.: 'Queijo Coalho (kg)', 'Farinha de mandioca (saca 50 kg)', 'Carne de bode (kg)'.",
    ),
    "capacidade_instalada_anual_kg": CoachNodeTemplate(
        node_id="capacidade_instalada_anual_kg",
        titulo="Capacidade máxima de produção por ano",
        etapa=3,
        por_que="A capacidade define o teto da receita projetada e o tamanho das máquinas que o financiamento precisa cobrir.",
        o_que_fazer="Informe na etapa Custos quanto a fábrica consegue produzir no ano rodando a plena carga.",
        documento="Memória de cálculo do processo (kg por hora × horas × dias) ou a capacidade nominal das máquinas no orçamento.",
        exemplo="Ex.: 2 turnos de 8 h produzindo 400 kg/dia × 250 dias ≈ 100.000 kg/ano.",
    ),
    "preco_venda_principal_kg": CoachNodeTemplate(
        node_id="preco_venda_principal_kg",
        titulo="Preço de venda por unidade",
        etapa=4,
        por_que="Preço vezes quantidade é o faturamento — a conta que o comitê usa para conferir se a parcela cabe no caixa.",
        o_que_fazer="Informe na etapa Financeiro o preço médio real de venda — vale um chute honesto, revisto depois na Revisão.",
        documento="Notas fiscais dos últimos meses, lista de preços atual ou pesquisa de preço no atacado local.",
        exemplo="Ex.: farinha vendida a R$ 80 a saca de 50 kg → R$ 1,60/kg.",
    ),
    "coeficientes_insumos": CoachNodeTemplate(
        node_id="coeficientes_insumos",
        titulo="Ficha técnica de insumos (receita do produto)",
        etapa=3,
        por_que="O custo por unidade sai daqui: quanto de matéria-prima e de insumo secundário entra em cada kg ou unidade vendida.",
        o_que_fazer="Complete na etapa Custos os 4 componentes: kg e preço da matéria-prima + kg e preço do insumo secundário. Se o produto não usa insumo secundário relevante, confirme o padrão do modelo.",
        documento="Ficha técnica do processo (receita de produção), receituário ou acompanhamento de uma batida de produção.",
        exemplo="Ex.: 1 kg de charque = 1,54 kg de carne in natura + 0,02 kg de sal grosso.",
    ),
    "orcamento_capex": CoachNodeTemplate(
        node_id="orcamento_capex",
        titulo="Orçamento de investimentos (CAPEX)",
        etapa=3,
        por_que="O banco financia itens, não estimativas: máquinas, obras, móveis e veículo precisam estar listados com valores para compor o uso dos recursos.",
        o_que_fazer="Preencha a tabela de itens de investimento na etapa Custos (categoria, descrição, quantidade e valor unitário) — ou informe os totais de máquinas, obras, móveis e a área construída.",
        documento="Orçamentos de fornecedores (3 cotações por item é o padrão que o BASA gosta de ver), planta da obra e memorial descritivo.",
        exemplo="Ex.: despolpadeira inox 100 kg/h — 1 un × R$ 12.500.",
    ),
    "quadro_pessoal": CoachNodeTemplate(
        node_id="quadro_pessoal",
        titulo="Quadro de pessoal previsto",
        etapa=3,
        por_que="A folha entra nos custos fixos e no emprego gerado — indicador social que o fundo constitucional usa na decisão.",
        o_que_fazer="Adicione na etapa Custos cada função com quantidade e salário mensal (direta = produção; indireta = administração).",
        documento="Organograma simples ou a lista de cargos com o piso salarial da categoria (convenção coletiva).",
        exemplo="Ex.: 2 operadores de produção a R$ 1.800/mês (MOD) + 1 auxiliar administrativo a R$ 1.500/mês (MOI).",
    ),
}


# Etapa do wizard + rótulo amigável para cada campo sensível ao template
# (os mesmos de ``engine._TEMPLATE_SENSITIVE_FIELDS`` mais o produto em si) —
# usado para transformar REQUIRES_CONFIRMATION em ação orientada.
FIELD_COACH: Dict[str, Dict[str, Any]] = {
    "produto_principal": {"etapa": 1, "rotulo": "produto principal"},
    "subproduto_nome": {"etapa": 1, "rotulo": "nome do subproduto"},
    "preco_venda_subproduto_kg": {"etapa": 1, "rotulo": "preço do subproduto"},
    "capacidade_instalada_anual_kg": {"etapa": 3, "rotulo": "capacidade anual"},
    "coef_materia_prima_por_kg": {"etapa": 3, "rotulo": "coeficiente da matéria-prima"},
    "preco_materia_prima_kg": {"etapa": 3, "rotulo": "preço da matéria-prima"},
    "coef_mat_secundario_por_kg": {"etapa": 3, "rotulo": "coeficiente do insumo secundário"},
    "preco_mat_secundario_kg": {"etapa": 3, "rotulo": "preço do insumo secundário"},
    "consumo_energia_cap_plena_kwh": {"etapa": 3, "rotulo": "consumo de energia"},
    "tarifa_energia_kwh": {"etapa": 3, "rotulo": "tarifa de energia"},
    "terreno_realizado_rs": {"etapa": 3, "rotulo": "terreno/obra já pronta"},
    "obras_civis_m2": {"etapa": 3, "rotulo": "área de obras civis"},
    "obras_civis_total_rs": {"etapa": 3, "rotulo": "custo das obras civis"},
    "maquinas_equipamentos_total_rs": {"etapa": 3, "rotulo": "custo de máquinas e equipamentos"},
    "moveis_utensilios_total_rs": {"etapa": 3, "rotulo": "custo de móveis e utensílios"},
    "folha_direta_anual_rs": {"etapa": 3, "rotulo": "folha da produção (MOD)"},
    "folha_indireta_anual_rs": {"etapa": 3, "rotulo": "folha administrativa (MOI)"},
    "pro_labore_mensal_total_rs": {"etapa": 3, "rotulo": "pró-labore dos sócios"},
    "preco_venda_principal_kg": {"etapa": 4, "rotulo": "preço de venda"},
}


def _kpi_insights(result: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Insights determinísticos derivados do resultado de ``/projects/evaluate``.

    Regras v1 (nenhum cálculo novo — só leitura dos blocos do motor):

    - política DSCR reprovada (piso interno parametrizável, default 1,30,
      ou régua oficial do Check_up BASA por comprometimento);
    - VPL líquido negativo;
    - resíduo Usos ≠ Fontes acima de R$ 0,01 (invariante contábil);
    - cenário de estresse ``receita_-10pct`` inviável.
    """
    insights: List[Dict[str, Any]] = []

    solv = result.get("solvencia_bancaria") or {}
    politica = solv.get("politica") or {}
    if politica.get("aprovado") is False:
        anos = politica.get("anos_abaixo_do_piso") or []
        # AUD-MET-17: dois padrões de DSCR — o piso da política interna
        # (parametrizável, default 1,30) e a régua oficial do Check_up BASA
        # (comprometimento da disponibilidade bruta ≤ 70% FNO ≡ DSCR ≥ 1,43×;
        # ≤ 80% PRONAF ≡ 1,25×). O texto distingue qual padrão reprovou.
        piso_interno = politica.get("piso_dscr")
        teto_basa = solv.get("comprometimento_basa_teto_pct") or 70.0
        dscr_basa = solv.get("dscr_minimo_basa_equivalente") or 1.43
        aprovado_interna = politica.get("aprovado_politica_interna", politica.get("aprovado"))
        falha_basa = politica.get("aprovado_checkup_basa") is False
        falha_interna = aprovado_interna is False
        if falha_basa and not falha_interna:
            regra_txt = (
                f" — passa no piso interno de {piso_interno}x, mas fica Insatisfatório "
                f"na régua oficial do BASA (comprometimento ≤ {teto_basa}% ≡ DSCR ≥ {dscr_basa}x)."
            )
        elif falha_basa and falha_interna:
            regra_txt = (
                f" — reprova nos dois padrões: piso interno {piso_interno}x e régua oficial "
                f"do BASA (comprometimento ≤ {teto_basa}% ≡ DSCR ≥ {dscr_basa}x)."
            )
        else:
            regra_txt = (
                f" — abaixo do piso interno de {piso_interno}x"
                + (f" (a régua oficial BASA, ICSD ≥ {dscr_basa}x, segue atendida)."
                   if politica.get("aprovado_checkup_basa") is True else ".")
            )
        insights.append({
            "tipo": "kpi",
            "kpi": "dscr",
            "severidade": "alta",
            "etapa": 4,
            "etapa_slug": WIZARD_STAGES[4],
            "titulo": "Folga de caixa para o banco abaixo do mínimo",
            "detalhe": (
                f"A folga (ICSD/DSCR) cai para {politica.get('dscr_minimo_observado')}x"
                + (f" nos anos {', '.join(str(a) for a in anos)}" if anos else "")
                + regra_txt
            ),
            "o_que_fazer": "Na etapa Financeiro, aumente a carência, reduza o % financiado ou revise preço e custos até a folga passar do piso.",
        })

    indicadores = result.get("indicadores_viabilidade") or {}
    vpl = indicadores.get("vpl_liquido_12aa_rs")
    if vpl is not None and vpl < 0:
        insights.append({
            "tipo": "kpi",
            "kpi": "vpl",
            "severidade": "alta",
            "etapa": 4,
            "etapa_slug": WIZARD_STAGES[4],
            "titulo": "Dinheiro que sobra (VPL) negativo",
            "detalhe": "Nas condições atuais o projeto não se paga em 6 anos — o dinheiro descontado que volta é menor que o investimento.",
            "o_que_fazer": "Revise preço de venda, capacidade e custos nas etapas Custos/Financeiro — ou reduza o investimento inicial.",
        })

    residuo = solv.get("invariante_usos_fontes_residuo_rs")
    if residuo is not None and residuo > 0.01:
        insights.append({
            "tipo": "kpi",
            "kpi": "usos_fontes",
            "severidade": "alta",
            "etapa": 6,
            "etapa_slug": WIZARD_STAGES[6],
            "titulo": "Balança usos × fontes descasada",
            "detalhe": f"O total de usos difere das fontes em R$ {residuo:,.2f} — invariante que impede o protocolo bancário.",
            "o_que_fazer": "Confira CAPEX, % financiado e capital de giro associado — a balança precisa fechar em R$ 0,00.",
        })

    estresse = result.get("analise_estresse") or {}
    cenario_receita = estresse.get("receita_-10pct")
    if isinstance(cenario_receita, Mapping) and cenario_receita.get("viavel") is False:
        insights.append({
            "tipo": "kpi",
            "kpi": "estresse_receita",
            "severidade": "media",
            "etapa": 4,
            "etapa_slug": WIZARD_STAGES[4],
            "titulo": "Projeto frágil a uma queda de 10% na receita",
            "detalhe": "Se o preço de venda cair 10%, o VPL do projeto fica negativo — margem de segurança estreita.",
            "o_que_fazer": "Busque folga: reduza custos diretos, negocie carência maior ou revise o preço de venda na etapa Financeiro.",
        })

    return insights


def build_insights(
    inputs: Mapping[str, Any],
    result: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Painel de coach determinístico para o estado atual do projeto.

    ``inputs``: dicionário parcial de inputs MVPS (o mesmo payload enviado a
    ``/projects/evaluate``). ``result``: último resultado de
    ``/projects/evaluate`` (opcional — habilita os insights de KPI).
    """
    payload_in: Dict[str, Any] = dict(inputs or {})

    insights: List[Dict[str, Any]] = []
    for missing in detect_missing_human_inputs(payload_in):
        template = NODE_TEMPLATES.get(missing["node_id"])
        if template is None:
            continue  # nó fora do mapa — fail-safe, não deve ocorrer com os 7 atuais
        insights.append({
            "tipo": "no_pendente",
            "node_id": template.node_id,
            "etapa": template.etapa,
            "etapa_slug": WIZARD_STAGES[template.etapa],
            "titulo": template.titulo,
            "pergunta_ao_usuario": missing["pergunta_ao_usuario"],
            "por_que": template.por_que,
            "o_que_fazer": template.o_que_fazer,
            "documento": template.documento,
            "exemplo": template.exemplo,
        })

    contaminacao = detect_template_default_inheritance(payload_in)
    alertas: List[Dict[str, Any]] = []
    for campo in contaminacao.get("campos_suspeitos") or []:
        nome = campo.get("campo") or ""
        meta = FIELD_COACH.get(nome, {})
        etapa = int(meta.get("etapa", 6))
        alertas.append({
            "tipo": "requires_confirmation",
            "campo": nome,
            "origem": campo.get("origem"),
            "status": campo.get("status"),
            "etapa": etapa,
            "etapa_slug": WIZARD_STAGES.get(etapa, "Revisão"),
            "rotulo": meta.get("rotulo", nome.replace("_", " ")),
            "motivo": campo.get("motivo"),
            "o_que_fazer": (
                f"Confirme {meta.get('rotulo', 'o valor')} na etapa "
                f"{WIZARD_STAGES.get(etapa, 'Revisão')} — ajuste à realidade "
                "do produto do projeto ou mantenha sabendo que veio do modelo."
            ),
        })

    total = len(NODE_TEMPLATES)
    preenchidos = total - len(insights)
    kpi_insights = _kpi_insights(result) if result else []

    if insights:
        resumo = (
            f"{preenchidos} de {total} dados essenciais informados — "
            f"comece por '{insights[0]['titulo']}' (etapa {insights[0]['etapa_slug']})."
        )
    else:
        resumo = "Todos os 7 dados essenciais informados — projeto pronto para avaliação."
    if alertas:
        resumo += (
            f" {len(alertas)} valor(es) herdado(s) do modelo de charque "
            "aguardam confirmação."
        )

    proxima_acao: Optional[Dict[str, Any]] = None
    if insights:
        primeiro = insights[0]
        proxima_acao = {
            "tipo": "no_pendente",
            "node_id": primeiro["node_id"],
            "etapa": primeiro["etapa"],
            "etapa_slug": primeiro["etapa_slug"],
            "titulo": primeiro["titulo"],
            "o_que_fazer": primeiro["o_que_fazer"],
        }
    elif alertas:
        primeiro_alerta = alertas[0]
        proxima_acao = {
            "tipo": "requires_confirmation",
            "campo": primeiro_alerta["campo"],
            "etapa": primeiro_alerta["etapa"],
            "etapa_slug": primeiro_alerta["etapa_slug"],
            "titulo": f"Confirmar {primeiro_alerta['rotulo']}",
            "o_que_fazer": primeiro_alerta["o_que_fazer"],
        }

    return {
        "version": COACH_VERSION,
        "engine": "regra-deterministica",
        "progresso": {
            "preenchidos": preenchidos,
            "total": total,
            "pct": round(preenchidos / total * 100.0, 1),
        },
        "insights": insights,
        "alertas_integridade": alertas,
        "insights_kpi": kpi_insights,
        "proxima_acao": proxima_acao,
        "resumo": resumo,
    }


def templates_payload() -> Dict[str, Any]:
    """Mapa estático auditável para ``GET /coach/templates``."""
    return {
        "version": COACH_VERSION,
        "engine": "regra-deterministica",
        "stages": dict(WIZARD_STAGES),
        "nodes": [asdict(t) for t in NODE_TEMPLATES.values()],
        "field_coach": FIELD_COACH,
    }
