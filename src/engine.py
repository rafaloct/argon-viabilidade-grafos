"""
Argon Viability Graph Engine (package module).

Motor em Teoria dos Grafos (DAG de Calculo Financeiro) construido a partir da
engenharia reversa e correcao algoritmica da planilha 'anexo 3 planilhas para
apoio de elaboracao a projetos empresariais.xls'. A logica numerica e
byte-for-byte equivalente ao script legado em legacy/.
"""

from __future__ import annotations
import dataclasses
import math
import re
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from src import checkup_basa as _checkup_basa
from src import datas
from src import depreciacao_in1700 as _depreciacao_in1700
from src import endividamento_scr as _endividamento_scr
from src import engine_mensal as _engine_mensal
from src import fleuriet as _fleuriet
from src import fno2026
from src import irr_solvers
from src import legal
from src import participantes_societario as _participantes_societario
from src import qmc as _qmc
from src import regimes
from src import rtc_fonte as _rtc_fonte
from src import rtc_tables
from src import rules_fno
from src import sobol_indices as _sobol
from src.money import q as mq


# ==============================================================================
# 1b. MAPAS DE PERSISTÊNCIA DO GRAFO (payload graph_nodes/graph_edges)
# ==============================================================================

# Deps abreviadas usadas historicamente no DAG -> nomes canônicos dos campos MVPS.
GRAPH_DEP_ALIASES = {
    "maquinas": "maquinas_equipamentos_total_rs",
    "moveis": "moveis_utensilios_total_rs",
    "obras_civis": "obras_civis_total_rs",
    "terreno": "terreno_realizado_rs",
    "pct_fin": "pct_financiamento_fomento",
    "capacidade": "capacidade_instalada_anual_kg",
    "coef_mp": "coef_materia_prima_por_kg",
    "preco_mp": "preco_materia_prima_kg",
    "preco_venda": "preco_venda_principal_kg",
    "n_years": "curva_ocupacao_capacidade",
}

# Rótulos curtos em PT-BR para os nós mais relevantes do grafo.
GRAPH_FORMULA_LABELS = {
    "inv_fixo_total": "Terreno realizado + máquinas + móveis + obras civis",
    "fin_total": "Financiamento de fomento (obras + máquinas + giro associado + custo do projeto)",
    "fin_projeto": "Custo de elaboração do projeto financiado pelo fundo",
    "custo_mp": "Quantidade produzida x coeficiente de matéria-prima x preço da matéria-prima",
    "cpv_total": "Custos diretos + custos indiretos de produção",
    "rob": "Receita de produtos principais + subprodutos",
    "deducoes_vendas": "ICMS a recolher + PIS/COFINS sobre a receita bruta",
    "icms_credito_entradas": "Crédito de ICMS das entradas (MP + material secundário/embalagem + energia)",
    "icms_credito_ciap": "CIAP — crédito de ICMS do ativo imobilizado em 48 avos (opt-in L7; zero no legado)",
    "saldo_credor_icms": "Excedente de créditos sobre débitos de ICMS (compensável; zero no legado)",
    "iva_debito": "Débito do IVA dual (CBS + IBS-UF + IBS-Mun) cobrado por fora sobre a ROB à alíquota efetiva do ano civil (opt-in transição; passivo — fora da DRE)",
    "iva_credito_entradas": "Crédito do IVA das entradas — espelho do ICMS (MP + material secundário/embalagem + energia); ativo recuperável fora do custo (OT CFC 1/2026)",
    "iva_credito_ativo": "Crédito do IVA do ativo imobilizado — espelho CIAP (1/48 avos × 12, anos 1-4; IVA real permite apropriação integral)",
    "iva_liquido": "IVA dual líquido a recolher do ano (débito − créditos − estoque de créditos a apropriar; piso zero; passivo de giro, não dedução da DRE)",
    "iva_saldo_credor": "Excedente de créditos de IVA gerado no ano (alimenta a conta de créditos a apropriar; compensável/devolvível)",
    "iva_credito_apropriar": "Estoque de créditos de IVA a apropriar (conta de ativo separada — OT CFC 1/2026; imobiliza capital de giro até compensar débitos)",
    "icms_transicao_part": "Parcela de ICMS na dedução — ICMS a recolher × fator da fase de transição (90%→60% em 2029-32, zero 2033+)",
    "pis_cofins_part": "Parcela de PIS/COFINS na dedução — integral em 2026, extintos a partir de 2027",
    "icms_st_rob_interestadual": "Parcela da ROB destinada a outros UFs (ROB x pct_vendas_interestaduais; opt-in ICMS-ST)",
    "icms_st_base_st": "PVPA = receita interestadual x (1 + MVA ajustada) — base de cálculo presumida do ICMS-ST",
    "icms_st_proprio_interestadual": "ICMS próprio da operação interestadual (receita interestadual x alíquota interestadual)",
    "icms_st_devido": "ICMS-ST bruto sobre a base presumida (base_ST x alíquota interna do UF de destino)",
    "icms_st_a_recolher": "ICMS-ST líquido a recolher por conta do UF de destino (débito ST - ICMS próprio, piso zero; consultivo)",
    "desp_operacionais": "Despesas comerciais + administrativas + financeiras",
    "lucro_liquido": "LLAIR - IRPJ",
    "necessidades_giro": "Caixa mínimo + vendas a prazo + estoques de MP/MS/PA",
    "var_cap_giro": "Necessidade de capital de giro próprio - variação do ano anterior",
    "bonus_adimplencia_fator": "Fator 0,85 do Bônus de Adimplência (Lei nº 10.177/2001; 1,0 quando desligado)",
    "taxa_juros_efetiva_aa": "Taxa de juros efetiva do contrato = taxa nominal × fator do bônus de adimplência",
    "tarifas_basa": "Tarifas BASA do protocolo — análise ≤1,25% do financiamento + avaliação de garantias ≤0,5% (teto R$ 50 mil; opt-in FNO26)",
    "usos_totais": "Investimento fixo total + necessidade de giro + custo do projeto + tarifas BASA (opt-in FNO26)",
    "aporte_proprio_total": "Usos totais - financiamento - recursos de terceiros",
    "saldo_caixa": "Recebimentos do fluxo de caixa - pagamentos do fluxo de caixa",
    "imposto_a_vencer": "Imposto do último ano, que vence depois do prazo e sai no fechamento",
    "csll_pago": "CSLL desembolsada no caixa com diferimento de 1 ano (opt-in L2; conv. do IRPJ)",
    "custos_fixos_anual": "Transportes + MOD + MOI + encargos + manutenção + seguros + depreciação (+ pró-labore no opt-in L3)",
    "margem_contribuicao": "Receita operacional bruta - custos variáveis anuais",
    "peo_pct": "Custos fixos anuais / margem de contribuição",
    "peo_rs": "PEO% x ROB (ponto de equilíbrio operacional em R$)",
    "pef_pct": "(Custos fixos + amortização) / margem de contribuição",
    "pef_rs": "PEF% x ROB (ponto de equilíbrio financeiro em R$)",
    "fluxo_descontado": "Saldo de caixa do ano / (1 + TMA)^ano",
    "vp_fluxos_descontados": "Soma dos fluxos de caixa descontados à TMA",
    "vpl_liquido": "VP dos fluxos de caixa descontados à TMA menos o investimento total",
    "tir_periodo_6y": "Taxa interna de retorno do período de 6 anos (Newton-Raphson)",
    "tir_anual_6y": "TIR anual (= TIR do período; fluxos já são anuais — Newton-Raphson sobre n=6)",
    "payback_descontado_anos": "Prazo de retorno descontado por interpolação linear",
    "carta_consulta_total": "Investimento a realizar + custo do projeto + giro associado",
    "enquadramento_porte": "Classificação do porte (LC 123/2006 e BNDES)",
    "enquadramento_fundo": "Fundo constitucional competente pela UF (Lei 7.827/1989)",
    "enquadramento_banco": "Instituição gestora regional do fundo constitucional",
    "projecao_mensal": "Motor nativo em meses t=0..120 — dívida com convenção de contagem e carência parametrizáveis, caixa mensal e reconciliação anual↔mensal",
}


# ==============================================================================
# 1c. BLOCOS CONTÁBEIS DO GRAFO (compound nodes Cytoscape — FILA-CYTO-01)
# ==============================================================================
# Blocos de agrupamento do mega-painel, alinhados às 14 seções virtuais de
# ``src/sheet_sections.py`` mais quatro blocos auxiliares (parâmetros do motor,
# tributos/IVA dual, societário/SCR/garantias e "outros" para nós futuros ainda
# não classificados — visíveis em vez de silenciosamente mal alocados).
GRAPH_BLOCKS: Dict[str, str] = {
    "parametros_motor": "00 · Parâmetros & Opções do Motor",
    "cadastro_territorio": "01 · Cadastro & Território",
    "producao_receitas": "02 · Produção & Receitas",
    "investimento_capex": "03 · Investimento & CAPEX",
    "financiamento_divida": "05 · Financiamento & Dívida",
    "insumos_estoques": "06 · Insumos & Estoques",
    "pessoal_encargos": "07 · Pessoal & Encargos",
    "dre_resultado": "08 · DRE & Resultado",
    "tributos_iva": "08b · Tributos, ICMS & IVA Dual",
    "capital_giro": "09 · Capital de Giro & NCG",
    "fluxo_caixa": "10 · Fluxo de Caixa",
    "equilibrio_peo_pef": "11 · Ponto de Equilíbrio",
    "indicadores_vpl_tir": "12 · VPL, TIR & Payback",
    "usos_fontes": "13 · Usos & Fontes",
    "enquadramento": "14 · Enquadramento & Fomento",
    "societario_garantias": "15 · Societário, SCR & Garantias",
    "outros": "16 · Outros / Não Classificado",
}

# Atribuições exatas para nomes que não se resolvem por regra de substring
# (aliases legados órfãos, siglas w*/z* do serviço da dívida, UF).
_GRAPH_BLOCK_EXACT: Dict[str, str] = {
    "capacidade": "producao_receitas",
    "coef_mp": "insumos_estoques",
    "preco_mp": "insumos_estoques",
    "maquinas": "investimento_capex",
    "moveis": "investimento_capex",
    "obras_civis": "investimento_capex",
    "terreno": "investimento_capex",
    "pct_fin": "financiamento_divida",
    "w1": "financiamento_divida",
    "w2": "financiamento_divida",
    "w3": "financiamento_divida",
    "z3": "financiamento_divida",
    "z4": "financiamento_divida",
    "z5": "financiamento_divida",
    "uf": "cadastro_territorio",
    "setor": "cadastro_territorio",
    "corrigir_bugs_planilha_legada": "parametros_motor",
}

# Regras de substring avaliadas EM ORDEM — a primeira que casa vence. Termos
# específicos precedem os genéricos (ex.: 'servico_divida' antes de 'divida',
# 'tarifa_energia' implícito em 'energia' antes de 'tarifas_basa').
_GRAPH_BLOCK_RULES: Tuple[Tuple[str, str], ...] = (
    # Enquadramento legal, territorial e drivers de porte (GAP-04)
    ("enquadramento", "enquadramento"),
    ("enquadramento", "grupo_economico"),
    ("enquadramento", "condominos"),
    ("enquadramento", "quadro_associados"),
    ("enquadramento", "atividade_rural"),
    ("enquadramento", "tipo_entidade"),
    ("enquadramento", "inovacao"),
    ("enquadramento", "vetor_tocantins"),
    ("enquadramento", "programa_fomento"),
    # Indicadores terminais de retorno e solvência
    ("indicadores_vpl_tir", "tir_"),
    ("indicadores_vpl_tir", "vpl"),
    ("indicadores_vpl_tir", "payback"),
    ("indicadores_vpl_tir", "vp_fluxos"),
    ("indicadores_vpl_tir", "fluxo_descontado"),
    ("indicadores_vpl_tir", "metodo_tma"),
    ("indicadores_vpl_tir", "tma_"),
    ("indicadores_vpl_tir", "icsd"),
    ("indicadores_vpl_tir", "dscr"),
    ("indicadores_vpl_tir", "custo_equity"),
    ("indicadores_vpl_tir", "premio_risco"),
    # Ponto de equilíbrio operacional/financeiro
    ("equilibrio_peo_pef", "peo_"),
    ("equilibrio_peo_pef", "pef_"),
    # Tributos, ICMS & IVA dual (inclui opt-in RTC/ST ainda não emitidos)
    ("tributos_iva", "icms"),
    ("tributos_iva", "iva"),
    ("tributos_iva", "pis_cofins"),
    ("tributos_iva", "aliquota"),
    ("tributos_iva", "deducoes"),
    ("tributos_iva", "regime"),
    ("tributos_iva", "cenario_aliquota"),
    ("tributos_iva", "interestadua"),
    ("tributos_iva", "mva_"),
    ("tributos_iva", "produto_cesta"),
    ("tributos_iva", "pct_cbs"),
    ("tributos_iva", "pct_ibs"),
    # Financiamento & dívida (antes do 'divida' genérico do SCR)
    ("financiamento_divida", "servico_divida"),
    ("financiamento_divida", "cronograma_mensal_divida"),
    ("financiamento_divida", "juros_"),
    ("financiamento_divida", "amortizacao"),
    ("financiamento_divida", "fin_"),
    ("financiamento_divida", "bonus_adimplencia"),
    ("financiamento_divida", "aplicar_bonus"),
    ("financiamento_divida", "taxa_juros"),
    ("financiamento_divida", "taxa_analise"),
    ("financiamento_divida", "taxa_avaliacao"),
    ("financiamento_divida", "teto_taxa"),
    ("financiamento_divida", "taxa_elaboracao"),
    ("financiamento_divida", "tarifas_basa"),
    ("financiamento_divida", "incluir_tarifas"),
    ("financiamento_divida", "pct_fin"),
    ("financiamento_divida", "pct_capital_giro"),
    ("financiamento_divida", "finalidade_"),
    ("financiamento_divida", "modo_juros"),
    ("financiamento_divida", "convencao"),
    ("financiamento_divida", "carencia"),
    # Societário, SCR & garantias (após as dívidas do próprio projeto)
    ("societario_garantias", "scr"),
    ("societario_garantias", "divida"),
    ("societario_garantias", "participantes"),
    ("societario_garantias", "capital_social"),
    ("societario_garantias", "garantia"),
    ("societario_garantias", "restritivos"),
    ("societario_garantias", "rating"),
    ("societario_garantias", "responsabilidades"),
    ("societario_garantias", "autorizacao"),
    ("societario_garantias", "faturamento_ultimos"),
    ("societario_garantias", "rba_ultimo"),
    ("societario_garantias", "lair_dre_ultimo"),
    ("societario_garantias", "lucro_liquido_atual"),
    ("societario_garantias", "patrimonio_liquido_atual"),
    # Capital de giro & NCG (Fleuriet mensal incluso)
    ("capital_giro", "fleuriet"),
    ("capital_giro", "giro"),
    ("capital_giro", "vendas_prazo"),
    ("capital_giro", "financ_vendas"),
    ("capital_giro", "caixa_minimo"),
    ("capital_giro", "prazo"),
    ("capital_giro", "cred_fornec"),
    ("capital_giro", "duplicatas"),
    # Insumos, matéria-prima, estoques e energia
    ("insumos_estoques", "coef_"),
    ("insumos_estoques", "preco_m"),
    ("insumos_estoques", "mp_kg"),
    ("insumos_estoques", "ms_kg"),
    ("insumos_estoques", "custo_m"),
    ("insumos_estoques", "energia"),
    ("insumos_estoques", "estoque_"),
    # Pessoal & encargos
    ("pessoal_encargos", "folha_"),
    ("pessoal_encargos", "mod_anual"),
    ("pessoal_encargos", "moi_anual"),
    ("pessoal_encargos", "enc_mo"),
    ("pessoal_encargos", "encargos"),
    ("pessoal_encargos", "pro_labore"),
    ("pessoal_encargos", "quadro_pessoal"),
    # Investimento fixo & CAPEX (depreciação IN RFB 1.700/2017)
    ("investimento_capex", "terreno"),
    ("investimento_capex", "obras"),
    ("investimento_capex", "maquinas"),
    ("investimento_capex", "moveis"),
    ("investimento_capex", "instalacoes"),
    ("investimento_capex", "ensaios"),
    ("investimento_capex", "montagem"),
    ("investimento_capex", "treinamento"),
    ("investimento_capex", "veiculo"),
    ("investimento_capex", "itens_investimento"),
    ("investimento_capex", "inv_fixo"),
    ("investimento_capex", "depreciacao"),
    ("investimento_capex", "industria_quimica"),
    ("investimento_capex", "turnos_"),
    # Usos & Fontes (invariante contábil; antes de 'custo' genérico → DRE)
    ("usos_fontes", "usos_"),
    ("usos_fontes", "aporte_"),
    ("usos_fontes", "carta_consulta"),
    ("usos_fontes", "rec_terceiros"),
    ("usos_fontes", "custo_projeto"),
    ("usos_fontes", "inv_total"),
    # Fluxo de caixa livre (motor mensal incluso)
    ("fluxo_caixa", "recebimentos_fc"),
    ("fluxo_caixa", "pagamentos_fc"),
    ("fluxo_caixa", "saldo_caixa"),
    ("fluxo_caixa", "auto_geracao"),
    ("fluxo_caixa", "projecao_mensal"),
    # Produção, capacidade & receitas
    ("producao_receitas", "produto"),
    ("producao_receitas", "subproduto"),
    ("producao_receitas", "capacidade"),
    ("producao_receitas", "curva_"),
    ("producao_receitas", "qtd_produzida"),
    ("producao_receitas", "preco_venda"),
    ("producao_receitas", "rec_"),
    ("producao_receitas", "rob"),
    ("producao_receitas", "rol_"),
    ("producao_receitas", "outras_receitas"),
    # DRE & resultado (custos/despesas/lucro — antes do cadastro)
    ("dre_resultado", "cpv"),
    ("dre_resultado", "custos_"),
    ("dre_resultado", "custo_"),
    ("dre_resultado", "desp"),
    ("dre_resultado", "lucro"),
    ("dre_resultado", "llair"),
    ("dre_resultado", "ebitda"),
    ("dre_resultado", "irpj"),
    ("dre_resultado", "ir_pago"),
    ("dre_resultado", "imposto_a_vencer"),
    ("dre_resultado", "csll"),
    ("dre_resultado", "margem"),
    ("dre_resultado", "manutencao"),
    ("dre_resultado", "seguro"),
    ("dre_resultado", "transporte"),
    ("dre_resultado", "indiretos"),
    # Cadastro & território (termos genéricos por último)
    ("cadastro_territorio", "cnpj"),
    ("cadastro_territorio", "razao"),
    ("cadastro_territorio", "municipio"),
    ("cadastro_territorio", "codigo_ibge"),
    ("cadastro_territorio", "cnae"),
    ("cadastro_territorio", "ncm"),
    ("cadastro_territorio", "telefone"),
    ("cadastro_territorio", "dados_bancarios"),
    ("cadastro_territorio", "data_"),
    ("cadastro_territorio", "local_documento"),
    ("cadastro_territorio", "ano_inicio"),
    ("cadastro_territorio", "mes_inicio"),
    ("cadastro_territorio", "inadimplencia"),
)


def graph_node_block(node_key: str) -> str:
    """Classifica um nó do grafo no seu bloco contábil (FILA-CYTO-01).

    Determinístico: exato → primeira regra de substring → ``outros``.
    """
    key = (node_key or "").strip()
    if key in _GRAPH_BLOCK_EXACT:
        return _GRAPH_BLOCK_EXACT[key]
    for block, needle in _GRAPH_BLOCK_RULES:
        if needle in key:
            return block
    return "outros"


def upstream_subgraph(payload: Dict[str, Any], node_key: str) -> Dict[str, Any]:
    """Filtra o payload ``{"nodes", "edges"}`` ao subgrafo ancestral de
    ``node_key`` — upstream trace do modo "explique este número" (FILA-CYTO-01).

    Retorna apenas o próprio nó, todos os antecessores transitivos e as arestas
    cujos dois extremos pertencem ao conjunto. Nó inexistente → grafo vazio
    (o endpoint converte em 404 antes de chamar).
    """
    edges = payload.get("edges") or []
    parents: Dict[str, List[str]] = {}
    for e in edges:
        parents.setdefault(e["target_node_key"], []).append(e["source_node_key"])

    seen = {node_key}
    stack = list(parents.get(node_key, []))
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(parents.get(cur, []))

    nodes = [n for n in payload.get("nodes") or [] if n["node_key"] in seen]
    sub_edges = [
        e for e in edges
        if e["source_node_key"] in seen and e["target_node_key"] in seen
    ]
    return {"nodes": nodes, "edges": sub_edges}


# ==============================================================================
# 1d. CESTA BÁSICA — HEURÍSTICA POR NOME (F08)
# ==============================================================================
# Palavras-chave normalizadas (sem acento). O casamento é por fronteira de
# palavra (plural simples s/es admitido): "açúcar"/"café"/"óleo" casam com
# acucar/cafe/oleo, mas "novo" NÃO casa com ovo, "carneiro" não casa com
# carne e "cafeína" não casa com café. É heurística de nome — quem chama
# rotula o resultado como NÃO confirmado (só input explícito ou NCM
# inequívoco do snapshot confirmam a cesta).
_CESTA_BASICA_KW = (
    "carne", "charque", "alimento", "leite", "arroz", "feijao", "feijoes",
    "peixe", "frango", "ovo", "farinha", "mandioca", "fruta", "hortalica",
    "acucar", "oleo", "cafe", "manteiga", "sardinha", "atum", "salame",
    "defumado", "embutido",
)
_CESTA_BASICA_RE = re.compile(
    r"\b(?:" + "|".join(_CESTA_BASICA_KW) + r")(?:s|es)?\b"
)


def _sem_acento(txt: str) -> str:
    nfkd = unicodedata.normalize("NFKD", (txt or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def produto_cesta_basica_heuristica(nome_produtos: str) -> bool:
    """Heurística de cesta básica pelo nome (F08): acento-insensível e com
    fronteira de palavra. Resultado NÃO confirmado por si só."""
    return bool(_CESTA_BASICA_RE.search(_sem_acento(nome_produtos)))


# ==============================================================================
# 2. SCHEMA MÍNIMO VIÁVEL DO PROJETO (MVPS - 22 INPUTS ESSENCIAIS)
# ==============================================================================

@dataclass
class EquipmentItem:
    descricao: str
    qtd: float
    valor_unitario: float

    @property
    def total(self) -> float:
        return self.qtd * self.valor_unitario


@dataclass
class LaborRole:
    cargo: str
    qtd: int
    salario_unitario_mensal: float
    indireta: bool = False

    @property
    def salario_anual_com_13(self) -> float:
        return self.qtd * self.salario_unitario_mensal * 13.0


@dataclass
class MinimumViableProjectInputs:
    """
    Conjunto mínimo de nós-raiz que o empreendedor ou os conectores externos
    (CNPJ/Receita, IBGE, Keep, Supabase) fornecem para construir todo o projeto.
    Os valores padrão reproduzem o estudo de caso da planilha anexada ('Duty Charque').
    """
    # Cluster 1: Identificação e Localização
    cnpj_ou_cpf: str = ""
    razao_social: str = "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda."
    municipio: str = "Palmas"
    uf: str = "TO"
    setor: str = "INDUSTRIA"  # INDUSTRIA, COMERCIO, SERVICOS, AGROPECUARIA, INOVACAO_CTI
    possui_inovacao_pdi: bool = False
    vetor_tocantins_2045_code: str = "TO2045_DIVERSIFICACAO_SOFISTICACAO"

    # Cluster 2: Capacidade, Produto e Receita
    produto_principal: str = "Charque (kg)"
    capacidade_instalada_anual_kg: float = 2_000_000.0
    preco_venda_principal_kg: float = 2.20
    subproduto_nome: str = "Ossos (kg)"
    preco_venda_subproduto_kg: float = 0.05
    curva_ocupacao_capacidade: List[float] = field(
        default_factory=lambda: [0.50, 0.60, 0.70, 0.80, 0.90, 0.90]
    )

    # Cluster 3: Ficha Técnica Unitária (Insumos e Energia)
    coef_materia_prima_por_kg: float = 1.54  # kg de ponta de agulha por kg de charque
    preco_materia_prima_kg: float = 1.00
    coef_mat_secundario_por_kg: float = 0.02  # kg de sal grosso por kg de charque
    preco_mat_secundario_kg: float = 0.12
    consumo_energia_cap_plena_kwh: float = 57_440.0
    tarifa_energia_kwh: float = 0.05236
    aliquota_icms_energia: float = 0.33

    # Cluster 4: CAPEX (Investimentos Realizados e a Realizar)
    terreno_realizado_rs: float = 18_000.0
    obras_civis_m2: float = 580.0
    obras_civis_total_rs: float = 134_221.86
    maquinas_equipamentos_total_rs: float = 78_623.50
    moveis_utensilios_total_rs: float = 8_064.00
    taxa_elaboracao_projeto_pct_fin: float = 0.02

    # Cluster 5: Condições Operacionais, Tributárias e Financeiras
    folha_direta_anual_rs: float = 29_900.0
    folha_indireta_anual_rs: float = 3_406.0
    encargos_sociais_pct: float = 0.60
    pro_labore_mensal_total_rs: float = 2_400.0  # 3 dirigentes x R$ 800
    aliquota_icms_vendas: float = 0.17
    aliquota_pis_cofins_vendas: float = 0.0265
    pct_financiamento_fomento: float = 0.80  # 80% financiado, 20% recursos próprios
    pct_capital_giro_associado: float = 0.30  # 30% dos itens fixos financiados
    taxa_juros_anual_pos_carencia: float = 0.08  # 8% a.a.
    tma_desconto_anual: float = 0.12  # 12% a.a.
    pct_vendas_a_prazo: float = 0.30
    prazo_medio_vendas_dias: float = 20.0
    prazo_estoque_mp_dias: float = 15.0  # Nota FB15 cita 1 dia, fórmula original usa 15 dias
    prazo_estoque_ms_dias: float = 15.0
    prazo_estoque_pa_dias: float = 15.0
    prazo_caixa_minimo_dias: float = 5.0
    prazo_fornecedores_dias: float = 10.0

    # Reforma Tributária do Consumo (EC 132/2023 + LC 214/2025) — parâmetros consultivos
    produto_cesta_basica: Optional[bool] = None  # None → inferência pelo nome do produto (Anexo I LC 214/2025)
    aliquota_referencia_iva: float = 0.265  # Alíquota de referência estimada IVA dual (IBS+CBS)
    ncm_produto: Optional[str] = None  # NCM 8 dígitos do produto principal (override consultivo; casos-base TO trazem NCM curado — lastro Portaria Cotec 342/2026)

    # Transição do IVA dual (TRIB-5 / fatia F2 do plano RTC, §7-F2 — OPT-IN;
    # defaults preservam o Golden Master. Só vigoram quando
    # regime_consumo == "iva_dual_transicao").
    #
    # O horizonte da planilha é relativo (Ano 1..6); ano_inicio_operacao
    # ancora o Ano 1 ao calendário civil para aplicar o blend LC 214
    # arts. 343-348. None → ano corrente da avaliação.
    ano_inicio_operacao: Optional[int] = None
    # Código IBGE do município (7 dígitos) — base da alíquota IBS municipal
    # oficial quando publicada. None → resolvido por municipio/uf na tabela
    # MUNICIPIO do snapshot RTC (fallback None em homônimos sem UF).
    codigo_ibge_municipio: Optional[int] = None
    # Cenário da alíquota de referência do IVA (ainda não fixada por
    # resolução): "trava_265" (trava do ADCT art. 127 EC 132 — default),
    # "oficial" (tabelas oficiais do snapshot quando vigentes; hoje só há
    # o ano-teste 2026 → fallback honesto à trava), "estresse_28" (cenário
    # alto ~28%) ou "manual" (usa aliquota_referencia_iva).
    cenario_aliquota_iva: str = "trava_265"
    # Split CBS × IBS da referência: NT SERT/MF estima CBS ≈ 8,8–9% e IBS
    # ≈ 17,5% dentro de 26,5% (TCU: CBS 11,3%). pct_cbs_sobre_iva_ref e
    # pct_ibs_mun_sobre_ibs (parcela municipal do IBS, rateio típico ~1/4)
    # parametrizam a decomposição — documentada como premissa modeladora.
    pct_cbs_sobre_iva_ref: float = 0.34
    pct_ibs_mun_sobre_ibs: float = 0.25

    # Modos de cálculo efetivos (M28) — "legado" preserva o Golden Master certificado
    regime_tributario: str = "legado"  # legado | lucro_real | lucro_presumido | simples_anexo_ii
    regime_consumo: str = "legado"  # legado (ICMS+PIS/COFINS) | iva_dual (IBS+CBS cenário 2033) | iva_dual_transicao (blend ano a ano LC 214 arts. 343-348)

    # Cluster 6: CAPEX adicional / pré-operacional (M30 — categorias do documento legado)
    veiculo_total_rs: float = 0.0
    instalacoes_total_rs: float = 0.0
    montagem_engenharia_total_rs: float = 0.0
    ensaios_operacionais_total_rs: float = 0.0
    treinamento_total_rs: float = 0.0

    # Cluster 7: Orçamento discriminado (M30) — quando informado, deriva os totais
    # de CAPEX por categoria e a folha por cargo; itens em dicts:
    # {"categoria": "maquinas_equipamentos|moveis_utensilios|obras_civis|veiculo|
    #  instalacoes|montagem_engenharia|ensaios_operacionais|treinamento|terreno",
    #  "descricao": str, "quantidade": float, "valor_unitario": float}
    itens_investimento: List[Dict[str, Any]] = field(default_factory=list)
    # {"funcao": str, "quantidade": int, "salario_mensal": float,
    #  "tipo": "MOD" (direta) | "MOI" (indireta)} — anual = qtd × salário × 13
    quadro_pessoal: List[Dict[str, Any]] = field(default_factory=list)

    # Cluster 9: Política de desconto de recebíveis (L4 — fonte de giro implícita)
    pct_rob_desconto_duplicatas: float = 0.70  # % da ROB descontável em banco
    prazo_desconto_duplicatas_dias: float = 5.0  # prazo médio do desconto

    # Cluster 8: Capa do documento e garantias (M30 — seções P1 e §4.6 do legado)
    programa_fomento: str = "FNO"
    local_documento: str = "Palmas/TO"
    data_documento: str = ""
    garantias_oferecidas: List[str] = field(default_factory=lambda: [
        "Aval dos sócios", "Alienação fiduciária dos bens financiados",
    ])

    # Cluster 9: Custo de capital e política de crédito (aditivos/opt-in)
    metodo_tma: str = "fixo"  # fixo (TMA paramétrica legada) | wacc (CMPC ponderado) | selic (Selic BCB + prêmio)
    premio_risco_selic: float = 0.02  # prêmio sobre a meta Selic quando metodo_tma="selic"
    custo_equity_anual: float = 0.15  # custo do capital próprio (CAPM/oportunidade) a.a.
    aliquota_irpj_efetiva: float = 0.34  # IRPJ+CSLL combinado p/ escudo fiscal da dívida no WACC
    dscr_minimo_politica: float = 1.30  # piso de DSCR/ICSD exigido pela política de crédito

    # Cluster 10: Correções da auditoria científica (vault doc 15, itens L2 e L3).
    # Ambas OPT-IN: os defaults preservam o Golden Master certificado.
    #
    # L2 — Assimetria caixa×competência: a CSLL é deduzida no DRE mas nunca
    # aparece como desembolso explícito no fluxo de caixa. Quando True, a CSLL
    # sai de caixa com a MESMA convenção temporal do IRPJ (competência→caixa
    # +1 ano): csll_pago[t] = csll[t-1] em pagamentos_fc.
    csll_em_caixa: bool = False
    #
    # L3 — Pró-labore na margem de contribuição: desp_operacionais inteiro entra
    # na parcela variável, tratando o pró-labore (custo fixo por natureza) como
    # variável e distorcendo PEO/PEF. "fixo" migra o pró-labore para
    # custos_fixos_anual — apenas classificação para ponto de equilíbrio;
    # DRE/lucro/fluxo permanecem inalterados.
    pro_labore_classificacao: str = "variavel"  # variavel (legado) | fixo
    #
    # L7 — Apuração detalhada do ICMS (crédito/débito): a convenção legada usa
    # aliquota_icms_vendas também para os créditos de entradas e ignora o CIAP
    # (crédito do ativo imobilizado em 48 avos — LC nº 87/1996, art. 20, §5º)
    # e o saldo credor. Quando icms_credito_detalhado=True:
    #   (a) os créditos de entradas — matéria-prima + material secundário
    #       (inclui embalagem) + energia elétrica — passam a usar
    #       aliquota_icms_compras (None → assume aliquota_icms_vendas, ou seja,
    #       sem diferencial interestadual o valor do crédito iguala o legado);
    #   (b) o CIAP credita 1/48 do ICMS do ativo imobilizado por mês a partir
    #       do mês de entrada em operação — no horizonte anual, 12 × quota
    #       mensal nos anos 1 a 4 (48 meses); a base é
    #       inv_fixo_a_realizar × capex_gera_credito_icms_pct (o terreno
    #       "realizado" fica fora — aquisição pretérita à operação; ajuste o
    #       percentual para restringir a base, ex.: só máquinas, excluindo
    #       obras civis e pré-operacional);
    #   (c) icms_recolher nunca fica negativo — o excedente é exposto como
    #       saldo_credor_icms (compensável nos períodos seguintes; ICMS gera
    #       saldo credor, não devolução em caixa).
    icms_credito_detalhado: bool = False
    aliquota_icms_compras: Optional[float] = None  # None → = aliquota_icms_vendas
    capex_gera_credito_icms_pct: float = 1.0  # fração do investimento a realizar elegível ao CIAP

    # Cluster 11: ICMS Substituição Tributária (ICMS-ST — LC nº 87/1996, art. 6º).
    # Camada OPT-IN e estritamente CONSULTIVA: quando aplicar_icms_st=True, o
    # resultado ganha o bloco aditivo "icms_st"; o ICMS-ST NÃO entra em
    # deducoes_vendas, DRE ou fluxo de caixa neste milestone (integrá-lo
    # alteraria o Golden Master e exige decisão de baseline própria).
    #
    # Mecânica: a empresa que vende mercadoria sujeita a ST para outro UF
    # (operação interestadual) recolhe, por conta do Estado de destino, o ICMS
    # presumido da cadeia subsequente:
    #   base_st (PVPA)      = receita interestadual × (1 + MVA/IVA ajustada)
    #   icms_st_devido      = base_st × alíquota interna do UF de destino
    #   icms_proprio        = receita interestadual × alíquota interestadual
    #   icms_st_a_recolher  = icms_st_devido − icms_proprio (piso zero)
    cnae_principal: Optional[str] = None  # CNAE principal (conector Receita/CNPJ; embasa a lista de mercadorias sujeitas a ST)
    pct_vendas_interestaduais: float = 0.0  # fração (0..1) da ROB destinada a outros UFs
    aplicar_icms_st: bool = False
    mva_ajustada_pct: Optional[float] = None  # None → MVA documental padrão de 40% (0.40); idealmente MVA original do convênio/protocolo ajustada pela razão das alíquotas
    aliquota_icms_interna_destino: Optional[float] = None  # None → aliquota_icms_vendas (UF de destino = UF da operação)
    # Alíquota interestadual: 4% nas operações originadas nas regiões Sul e
    # Sudeste (exceto ES) com destino a Norte, Nordeste, Centro-Oeste ou ES
    # (Resolução SF nº 13/2012); 7% nas demais operações internas; 12% para
    # mercadoria importada. Default 0.04: caso típico do TO de insumos/máquinas
    # vindos do Sul/Sudeste e venda para o mercado Norte/Nordeste — ajuste
    # conforme a rota efetiva da operação.
    aliquota_icms_interestadual: float = 0.04

    # Utilidades ausentes na planilha legada (a original deixava água, serviço
    # químico/higienização e combustível de cozinha em branco — itens 2.9 da
    # memória de custos indiretos). Campo OPT-IN e aditivo: quando > 0, entra
    # como linha anual constante nos custos indiretos (CPV), afetando CV, MC,
    # PEO/PEF e a DRE. Default 0.0 preserva o Golden Master.
    outros_indiretos_adicionais_anual_rs: float = 0.0

    # Cluster 12: Parâmetros opcionais do Check_up BASA (GAP-02 — opt-in;
    # defaults None preservam integralmente o Golden Master).
    capital_social_integralizado_rs: Optional[float] = None
    faturamento_ultimos_12m_rs: Optional[float] = None
    lair_dre_ultimo_exercicio_rs: Optional[float] = None

    # Cluster 13: Garantias Estruturadas BASA (GAP-03 / DIV-03 — opt-in e
    # estritamente consultivo; defaults preservam integralmente o Golden Master).
    # Itens em ``garantias_estruturadas`` seguem o schema de ProjectGuaranteeModel:
    # {"tipo": "TERRENO|IMOVEL_RURAL|IMOVEL_URBANO|HIPOTECA|MAQUINAS|VEICULOS|
    #  PENHOR|ALIENACAO_FIDUCIARIA|CONSTRUCAO|AVAL",
    #  "fase_garantia": "PREEXISTENTE|A_ADQUIRIR|PROGRESSIVA|SUPLEMENTAR",
    #  "descricao": str, "valor_avaliado_rs": float,
    #  "responsabilidades_em_ser_basa_rs": float, "imovel_rural": bool,
    #  "tipo_avaliacao_apresentada": "ROV_ATE_500K|LAUDO_NBR_14653|VALIDACAO_BASA_1M",
    #  "grau_garantia": int, "matricula_registro": str,
    #  "outorga_conjugal_obtida": bool, "carta_anuencia_terceiros": bool, "de_terceiros": bool}
    garantias_estruturadas: List[Dict[str, Any]] = field(default_factory=list)
    responsabilidades_em_ser_basa_rs: float = 0.0
    finalidade_operacao: str = "INVESTIMENTO"  # INVESTIMENTO | CUSTEIO | GIRO
    modalidade_garantia_pronaf: str = "PADRAO"  # PADRAO | ALIENACAO_FIDUCIARIA | DISPENSADO
    inadimplencia_municipio_pct: float = 0.0
    seguro_prestamista_rs: float = 0.0
    seguro_outros_rs: float = 0.0

    # Cluster 14: Enquadramento Oficial de Porte — Grupo Econômico (>= 10% ou
    # ingerência) e RABAP Rural (GAP-04 / DIV-04 — opt-in; defaults preservam
    # integralmente o Golden Master).
    # Itens em ``empresas_grupo_economico``:
    # {"razao_social": str, "cnpj": str, "pct_participacao": float (0..100),
    #  "ingerencia": bool, "rob_anual_rs": float}
    rob_grupo_economico_rs: Optional[float] = None
    empresas_grupo_economico: List[Dict[str, Any]] = field(default_factory=list)
    atividade_rural_rabap: Optional[str] = None
    atividade_rural_redutor_50: bool = False
    outras_receitas_rurais_rs: float = 0.0
    finalidade_projeto_rural: str = "IMPLANTACAO"  # IMPLANTACAO | AMPLIACAO | DIVERSIFICACAO | MODERNIZACAO | REFORMA | REALOCACAO
    rba_ultimo_exercicio_rs: Optional[float] = None
    tipo_entidade_rural: str = "INDIVIDUAL"  # INDIVIDUAL | CONDOMINIO | PARCERIA | COOPERATIVA | ASSOCIACAO
    condominos_rba_rs: List[Any] = field(default_factory=list)
    quadro_associados_portes: Dict[str, int] = field(default_factory=dict)

    # Cluster 15: Endividamento Prévio SCR (Quadro 12 colunas oficiais BASA) e
    # Restritivos na Data do Protocolo (GAP-05 — opt-in; defaults vazios
    # preservam integralmente o Golden Master).
    # Itens em ``dividas_existentes_scr``:
    # {"banco", "num_contrato", "valor_contratado_rs", "taxa_juros", "finalidade",
    #  "imovel_objeto", "garantias_vinculadas", "num_parcelas", "valor_parcela_rs",
    #  "data_prox_parcela", "saldo_devedor_rs", "data_vencimento_final",
    #  "basa_sn", "vencido_rs", "prejuizo_rs", "periodicidade_parcela", "tipo_divida"}
    # ``restritivos``:
    # {"data_consulta", "data_protocolo", "serasa_ok", "cadin_ok", "ciob_ok",
    #  "scr_ok", "rating_risco_basa" (AA..H), "tratamento_restricao", "observacoes"}
    scr_data_base: Optional[str] = None
    autorizacao_scr_assinada: Optional[bool] = None
    dividas_existentes_scr: List[Dict[str, Any]] = field(default_factory=list)
    restritivos: Dict[str, Any] = field(default_factory=dict)
    deduzir_divida_previa_cfads: bool = True

    # Cluster 16: Multi-Participantes, Árvore Societária (Grupo Econômico) e
    # Capital Social (GAP-06 — opt-in; defaults vazios preservam o Golden Master).
    # ``participantes``: [{"cpf_cnpj", "nome", "tipo_pessoa": "PF|PJ",
    #  "papel": "TITULAR|SOCIO_ADMINISTRADOR|SOCIO|CONJUGE|AVALISTA|COEMITENTE|
    #   GARANTIDOR|PROPRIETARIO_IMOVEL|ASSISTENCIA_TECNICA|CONDOMINO",
    #  "cargo_funcao", "telefone", "participacao_pct", "participacao_rs",
    #  "estado_civil", "regime_bens", "conjuge_nome", "conjuge_cpf",
    #  "outorga_conjugal_obtida", "carta_anuencia_assinada",
    #  "nao_servidor_federal", "id_pessoa_basa", "imoveis"}]
    # ``grupo_economico``: [{"cnpj", "razao_social", "pct_participacao",
    #  "ingerencia", "rob_anual_rs", "vinculo_societario"}]
    # ``capital_social``: {"autorizado_rs", "subscrito_rs", "integralizado_rs",
    #  "tipo_participacao": "QUOTAS|ACOES_ON|ACOES_PN",
    #  "quantidade_quotas_acoes", "valor_unitario_rs"}
    participantes: List[Dict[str, Any]] = field(default_factory=list)
    grupo_economico: List[Dict[str, Any]] = field(default_factory=list)
    capital_social: Dict[str, Any] = field(default_factory=dict)
    data_constituicao: Optional[str] = None
    telefone_contato: Optional[str] = None
    lucro_liquido_atual_rs: Optional[float] = None
    patrimonio_liquido_atual_rs: Optional[float] = None
    dados_bancarios: Dict[str, Any] = field(default_factory=dict)
    rating_externo: Dict[str, Any] = field(default_factory=dict)

    # Cluster 17: Depreciação fiscal IN RFB nº 1.700/2017 (Anexo III) — camada
    # OPT-IN; o default "agregado_legado" preserva integralmente o Golden Master.
    # metodo_depreciacao="in1700_item": cada bem é classificado na tabela
    # versionada (edificações 4%, instalações/máquinas/móveis 10%, TI/autos 20%,
    # tratores/caminhões 25%, aves 50% — 20% na indústria química) e depreciado
    # pro-rata mensal a partir de mes_inicio_operacao (mês 1-12 do Ano 1).
    metodo_depreciacao: str = "agregado_legado"  # agregado_legado | in1700_item
    mes_inicio_operacao: int = 1
    # Nota 2 do Anexo III: máquinas/equipamentos/instalações industriais na
    # indústria química → 20% a.a. (5 anos). Opt-in declarado pelo projetista.
    industria_quimica: bool = False
    # Coeficiente de aceleração por turnos (RIR/2018 art. 323): bens móveis em
    # 2 turnos de 8h → taxa ×1,5; em 3 turnos → ×2,0. Fora de {1,2,3} → ×1,0.
    turnos_trabalho_8h: int = 1

    # Cluster 18: Cenários da Programação Financeira FNO 2026 (FILA-FNO26-01 —
    # opt-in; defaults preservam integralmente o Golden Master).
    # Bônus de Adimplência (Lei nº 10.177/2001 — Projecap): quando True, os
    # encargos de juros do financiamento são multiplicados por 0,85 (redução
    # de 15% para pagamentos rigorosamente em dia — MOTOR-OFICIAL-BASA §3.1-A,
    # fator sobre a TFC prefixada). Reflete no DRE, cronograma mensal da dívida,
    # fluxo de caixa, VPL/TIR e ICSD.
    aplicar_bonus_adimplencia: bool = False
    # Tarifas BASA parametrizadas (Tabela de Tarifas de Serviços — fomento):
    # taxa de análise de crédito ≤ 1,25% do financiamento e taxa de avaliação
    # de garantias ≤ 0,5% do valor avaliado (teto R$ 50 mil). Quando
    # ``incluir_tarifas_basa`` é True, entram como uso de capital no
    # demonstrativo de usos e fontes (recursos próprios, não financiáveis).
    incluir_tarifas_basa: bool = False
    taxa_analise_credito_pct: float = 0.0125
    taxa_avaliacao_garantias_pct: float = 0.005
    valor_garantias_avaliadas_rs: float = 0.0
    teto_taxa_avaliacao_garantias_rs: float = 50_000.0

    # Cluster 19: Motor nativo em meses t=0..120 (FILA-MENSAL-01 — camada
    # consultiva; os defaults preservam integralmente o Golden Master).
    # A projeção mensal deriva das séries anuais certificadas e roda o
    # serviço da dívida nativo mês a mês:
    #   - ``convencao_contagem``: convenção de contagem de dias do accrual
    #     intra-anual da taxa efetiva e do fator de desconto do VPL mensal
    #     ("30/360" mês comercial | "ACT/365" dias corridos | "BUS/252"
    #     dias úteis — convenção Santander MaM);
    #   - ``modo_juros_carencia``: "PAY_INTEREST" (juros da carência
    #     pagos, saldo inalterado — default, equivale ao comportamento
    #     certificado) | "CAPITALIZE" (juros da carência capitalizam no
    #     saldo e alongam o principal amortizado);
    #   - ``projecao_mensal_meses``: 0 → 12 × n_anos; horizonte explícito
    #     até 120 meses (anos além do horizonte anual mantêm o último
    #     ano projetado em regime);
    #   - ``curva_ocupacao_mensal``: ocupação por mês (frações 0..1) com
    #     sazonalidade intra-ano; a média de cada bloco de 12 deve
    #     reproduzir a curva anual — divergência aparece na reconciliação.
    convencao_contagem: str = "30/360"
    modo_juros_carencia: str = "PAY_INTEREST"
    projecao_mensal_meses: int = 0
    curva_ocupacao_mensal: List[float] = field(default_factory=list)

    # Flag de modo: se True, aplica as correções algorítmicas dos 7 bugs da planilha original
    corrigir_bugs_planilha_legada: bool = True

    def validate(self) -> None:
        """Valida o domínio econômico dos nós-raiz (fail-closed, AUD-MET-01).

        Levanta ``ValueError`` listando campo+faixa de todas as violações.
        Os defaults (Golden Master) satisfazem todas as faixas.
        """
        erros: List[str] = []
        for f in dataclasses.fields(self):
            v = getattr(self, f.name)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and not math.isfinite(v):
                erros.append(f"{f.name}={v!r} não é finito (NaN/∞)")

        def _faixa(nome: str, lo: float, hi: float, lo_aberto: bool = False) -> None:
            v = getattr(self, nome)
            if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                return
            if (v <= lo if lo_aberto else v < lo) or v > hi:
                erros.append(f"{nome}={v!r} fora da faixa {'(' if lo_aberto else '['}{lo:g}, {hi:g}]")

        for nome, hi in _DOMINIO_POSITIVOS.items():
            _faixa(nome, 0.0, hi, lo_aberto=True)
        for nome, hi in _DOMINIO_NAO_NEGATIVOS.items():
            _faixa(nome, 0.0, hi)
        for nome in _DOMINIO_FRACOES:
            _faixa(nome, 0.0, 1.0)
        for nome, hi in _DOMINIO_TAXAS.items():
            _faixa(nome, 0.0, hi)
        _faixa("tma_desconto_anual", -1.0, _TETO_TAXA_ANUAL, lo_aberto=True)

        curva = self.curva_ocupacao_capacidade
        if not isinstance(curva, (list, tuple)) or len(curva) < 2:
            erros.append("curva_ocupacao_capacidade deve ter ao menos 2 anos")
        else:
            for i, o in enumerate(curva, 1):
                if isinstance(o, bool) or not isinstance(o, (int, float)) or not math.isfinite(o) or not 0.0 <= o <= 1.0:
                    erros.append(f"curva_ocupacao_capacidade[ano {i}]={o!r} fora da faixa [0, 1]")
        if self.metodo_depreciacao not in ("agregado_legado", "in1700_item"):
            erros.append(
                f"metodo_depreciacao={self.metodo_depreciacao!r} inválido "
                "(esperado 'agregado_legado' ou 'in1700_item')"
            )
        if (
            isinstance(self.mes_inicio_operacao, bool)
            or not isinstance(self.mes_inicio_operacao, (int, float))
            or not math.isfinite(self.mes_inicio_operacao)
            or not 1 <= int(self.mes_inicio_operacao) <= 12
        ):
            erros.append(
                f"mes_inicio_operacao={self.mes_inicio_operacao!r} fora da faixa [1, 12]"
            )
        if (
            isinstance(self.turnos_trabalho_8h, bool)
            or not isinstance(self.turnos_trabalho_8h, (int, float))
            or not math.isfinite(self.turnos_trabalho_8h)
            or int(self.turnos_trabalho_8h) not in (1, 2, 3)
        ):
            erros.append(
                f"turnos_trabalho_8h={self.turnos_trabalho_8h!r} inválido "
                "(esperado 1, 2 ou 3 turnos de 8h — RIR/2018 art. 323)"
            )
        # Cluster 19 (FILA-MENSAL-01): convenções do motor nativo em meses.
        if self.convencao_contagem not in _engine_mensal.CONVENCOES_CONTAGEM:
            erros.append(
                f"convencao_contagem={self.convencao_contagem!r} inválida "
                f"(esperado uma de {_engine_mensal.CONVENCOES_CONTAGEM})"
            )
        if self.modo_juros_carencia not in _engine_mensal.MODOS_JUROS_CARENCIA:
            erros.append(
                f"modo_juros_carencia={self.modo_juros_carencia!r} inválido "
                f"(esperado um de {_engine_mensal.MODOS_JUROS_CARENCIA})"
            )
        if (
            isinstance(self.projecao_mensal_meses, bool)
            or not isinstance(self.projecao_mensal_meses, (int, float))
            or not math.isfinite(self.projecao_mensal_meses)
            or not 0 <= int(self.projecao_mensal_meses) <= _engine_mensal.MAX_MESES
        ):
            erros.append(
                f"projecao_mensal_meses={self.projecao_mensal_meses!r} fora da "
                f"faixa [0, {_engine_mensal.MAX_MESES}] (0 → 12 × n_anos)"
            )
        curva_m = self.curva_ocupacao_mensal
        if curva_m:
            n_anos_v = (
                len(self.curva_ocupacao_capacidade)
                if isinstance(self.curva_ocupacao_capacidade, (list, tuple))
                else 0
            )
            meses_param_ok = (
                not isinstance(self.projecao_mensal_meses, bool)
                and isinstance(self.projecao_mensal_meses, (int, float))
                and math.isfinite(self.projecao_mensal_meses)
            )
            meses_v = _engine_mensal.resolver_meses_horizonte(
                int(self.projecao_mensal_meses) if meses_param_ok else 0,
                n_anos_v,
            )
            if len(curva_m) != meses_v:
                erros.append(
                    f"curva_ocupacao_mensal deve ter {meses_v} meses "
                    f"(horizonte resolvido); recebidos {len(curva_m)}"
                )
            else:
                for i, o in enumerate(curva_m, 1):
                    if isinstance(o, bool) or not isinstance(o, (int, float)) or not math.isfinite(o) or not 0.0 <= o <= 1.0:
                        erros.append(f"curva_ocupacao_mensal[mes {i}]={o!r} fora da faixa [0, 1]")
        if erros:
            raise ValueError("Entradas fora do domínio econômico: " + "; ".join(erros))


_TETO_RS = 1e13
_TETO_TAXA_ANUAL = 10.0
_DOMINIO_POSITIVOS: Dict[str, float] = {
    "capacidade_instalada_anual_kg": 1e12,
    "preco_venda_principal_kg": 1e6,
    "coef_materia_prima_por_kg": 1e3,
}
_DOMINIO_NAO_NEGATIVOS: Dict[str, float] = {
    "preco_venda_subproduto_kg": 1e6,
    "coef_mat_secundario_por_kg": 1e3,
    "preco_materia_prima_kg": 1e6,
    "preco_mat_secundario_kg": 1e6,
    "consumo_energia_cap_plena_kwh": 1e12,
    "tarifa_energia_kwh": 1e3,
    "pct_capital_giro_associado": 10.0,  # razão giro/fixo financiado — pode exceder 100% (trava BASA #3)
    "obras_civis_m2": 1e9,
    "prazo_medio_vendas_dias": 3650.0,
    "prazo_estoque_mp_dias": 3650.0,
    "prazo_estoque_ms_dias": 3650.0,
    "prazo_estoque_pa_dias": 3650.0,
    "prazo_caixa_minimo_dias": 3650.0,
    "prazo_fornecedores_dias": 3650.0,
    "prazo_desconto_duplicatas_dias": 3650.0,
    **{n: _TETO_RS for n in (
        "terreno_realizado_rs", "obras_civis_total_rs", "maquinas_equipamentos_total_rs",
        "moveis_utensilios_total_rs", "folha_direta_anual_rs", "folha_indireta_anual_rs",
        "pro_labore_mensal_total_rs", "veiculo_total_rs", "instalacoes_total_rs",
        "montagem_engenharia_total_rs", "ensaios_operacionais_total_rs", "treinamento_total_rs",
        "outros_indiretos_adicionais_anual_rs",
        "valor_garantias_avaliadas_rs", "teto_taxa_avaliacao_garantias_rs",
    )},
}
_DOMINIO_FRACOES: Tuple[str, ...] = (
    "aliquota_icms_energia", "taxa_elaboracao_projeto_pct_fin", "aliquota_icms_vendas",
    "aliquota_pis_cofins_vendas", "pct_financiamento_fomento",
    "pct_vendas_a_prazo", "aliquota_referencia_iva", "pct_cbs_sobre_iva_ref",
    "pct_ibs_mun_sobre_ibs", "pct_rob_desconto_duplicatas", "pct_vendas_interestaduais",
    "aliquota_irpj_efetiva", "capex_gera_credito_icms_pct", "aliquota_icms_interestadual",
)
_DOMINIO_TAXAS: Dict[str, float] = {
    "encargos_sociais_pct": 5.0,
    "taxa_juros_anual_pos_carencia": _TETO_TAXA_ANUAL,
    "premio_risco_selic": _TETO_TAXA_ANUAL,
    "custo_equity_anual": _TETO_TAXA_ANUAL,
    # Tarifas BASA (FILA-FNO26-01): envelope oficial — análise ≤ 1,25% do
    # financiamento; avaliação de garantias ≤ 0,5% do valor avaliado.
    "taxa_analise_credito_pct": 0.0125,
    "taxa_avaliacao_garantias_pct": 0.005,
}


# ==============================================================================
# 3. MOTOR DE GRAFO DIRECIONADO ACÍCLICO (DAG) ECONÔMICO-FINANCEIRO
# ==============================================================================

class FinancialViabilityDAG:
    """
    Grafo Direcionado Acíclico (DAG) que executa o cálculo determinístico de todas
    as seções da planilha (Investimentos, Financiamento, Custos, DRE, Capital de Giro,
    Fluxo de Caixa, PEO, PEF, VPL, TIR e Carta Consulta) e rastreia todas as arestas.
    """

    def __init__(self, inputs: MinimumViableProjectInputs):
        self.inp = inputs
        self.nodes: Dict[str, Any] = {}
        self.edges: List[Tuple[str, str]] = []
        self._input_roots = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}

    def _add_node(self, name: str, value: Any, deps: Optional[List[str]] = None) -> Any:
        """Registra um nó calculado e suas arestas de linhagem.

        AUD-MET-14: o único ponto de mutação do grafo valida a estrutura —
        rejeita nome duplicado e dependência que não seja um nó já registrado
        ou uma raiz de entrada (campo MVPS, direto ou via GRAPH_DEP_ALIASES).
        Auto-loop é rejeitado por construir um ciclo de um elemento.
        """
        if name in self.nodes:
            raise ValueError(f"nó de grafo duplicado: {name!r}")
        for dep in deps or []:
            canon = GRAPH_DEP_ALIASES.get(dep, dep)
            if canon == name or (canon not in self.nodes and canon not in self._input_roots):
                raise ValueError(
                    f"dependência inexistente {dep!r} declarada para o nó {name!r}: "
                    "esperado nó calculado anterior ou campo raiz do MVPS"
                )
        self.nodes[name] = value
        for dep in deps or []:
            self.edges.append((dep, name))
        return value

    def assert_dag(self) -> None:
        """Garante por Kahn que as arestas declaradas formam um DAG.

        Raízes de entrada (deps que não são nós calculados) não têm entrantes
        por construção — nunca podem participar de ciclo; só arestas nó→nó
        contam. Levanta ValueError com os nós não drenados quando há ciclo.
        """
        adj: Dict[str, set] = {}
        indeg: Dict[str, int] = {n: 0 for n in self.nodes}
        for dep, name in set(self.edges):
            if dep in self.nodes and name in self.nodes and name not in adj.get(dep, ()):
                adj.setdefault(dep, set()).add(name)
                indeg[name] += 1
        fila = deque(n for n in self.nodes if indeg[n] == 0)
        vistos = 0
        while fila:
            n = fila.popleft()
            vistos += 1
            for m in adj.get(n, ()):
                indeg[m] -= 1
                if indeg[m] == 0:
                    fila.append(m)
        if vistos != len(self.nodes):
            nao_drenados = sorted(n for n in self.nodes if indeg[n] > 0)
            raise ValueError(
                "ciclo detectado no DAG financeiro — nós não drenados: "
                + ", ".join(nao_drenados)
            )

    def _resolve_itemized_inputs(self, inp: "MinimumViableProjectInputs") -> "MinimumViableProjectInputs":
        """Deriva os totais de CAPEX por categoria e a folha por cargo a partir
        do orçamento discriminado (M30). Listas vazias → inputs agregados intactos."""
        if not inp.itens_investimento and not inp.quadro_pessoal:
            return inp
        CAMPO = {
            "maquinas_equipamentos": "maquinas_equipamentos_total_rs",
            "moveis_utensilios": "moveis_utensilios_total_rs",
            "obras_civis": "obras_civis_total_rs",
            "veiculo": "veiculo_total_rs",
            "instalacoes": "instalacoes_total_rs",
            "montagem_engenharia": "montagem_engenharia_total_rs",
            "ensaios_operacionais": "ensaios_operacionais_total_rs",
            "treinamento": "treinamento_total_rs",
            "terreno": "terreno_realizado_rs",
        }
        totais: Dict[str, float] = {}
        for it in inp.itens_investimento:
            campo = CAMPO.get(str(it.get("categoria", "")).lower())
            if campo:
                totais[campo] = totais.get(campo, 0.0) + float(it.get("quantidade", 0) or 0) * float(it.get("valor_unitario", 0) or 0)
        mod = sum(
            float(p.get("quantidade", 0) or 0) * float(p.get("salario_mensal", 0) or 0) * 13.0
            for p in inp.quadro_pessoal if str(p.get("tipo", "")).upper() == "MOD"
        )
        moi = sum(
            float(p.get("quantidade", 0) or 0) * float(p.get("salario_mensal", 0) or 0) * 13.0
            for p in inp.quadro_pessoal if str(p.get("tipo", "")).upper() == "MOI"
        )
        if mod > 0:
            totais["folha_direta_anual_rs"] = mod
        if moi > 0:
            totais["folha_indireta_anual_rs"] = moi
        return dataclasses.replace(inp, **totais) if totais else inp

    def evaluate(self, include_stress: bool = True, somente_retorno: bool = False) -> Dict[str, Any]:
        """Avalia o projeto. ``somente_retorno`` para logo depois de VPL, TIR e
        payback e devolve só esses três, com os mesmos valores da avaliação
        completa: a simulação de risco e a sensibilidade rodam milhares de
        cenários e descartavam todo o resto (projeção mensal, garantias,
        checklists), a ponto de a resposta estourar o tempo do navegador."""
        self.inp.validate()
        # AUD-MET-14: o grafo é reconstruído do zero a cada avaliação —
        # re-execução na mesma instância não acumula nós/arestas duplicados.
        self.nodes = {}
        self.edges = []
        inp = self._resolve_itemized_inputs(self.inp)
        n_years = len(inp.curva_ocupacao_capacidade)

        # 1. Nós de Investimento Fixo e Financiamento (Seções 3 e 4)
        pre_operacional = (
            inp.veiculo_total_rs + inp.instalacoes_total_rs + inp.montagem_engenharia_total_rs
            + inp.ensaios_operacionais_total_rs + inp.treinamento_total_rs
        )
        inv_a_realizar = inp.maquinas_equipamentos_total_rs + inp.moveis_utensilios_total_rs + inp.obras_civis_total_rs + pre_operacional
        inv_fixo_total = inp.terreno_realizado_rs + inv_a_realizar

        fin_obras = inp.obras_civis_total_rs * inp.pct_financiamento_fomento
        fin_maq = (inp.maquinas_equipamentos_total_rs + pre_operacional) * inp.pct_financiamento_fomento
        fin_giro_assoc = inp.pct_capital_giro_associado * (fin_obras + fin_maq)
        custo_projeto_total = inp.taxa_elaboracao_projeto_pct_fin * (fin_obras + fin_maq + fin_giro_assoc)
        fin_projeto = custo_projeto_total * inp.pct_financiamento_fomento
        fin_total = fin_obras + fin_maq + fin_giro_assoc + fin_projeto

        # FILA-FNO26-01 (Cluster 18, opt-in): taxa efetiva do contrato com o
        # Bônus de Adimplência de 15% (Lei nº 10.177/2001 — fator 0,85 sobre a
        # TFC prefixada, MOTOR-OFICIAL-BASA §3.1-A) e tarifas BASA
        # parametrizadas como uso de capital em t=0.
        taxa_juros_efetiva_aa = fno2026.resolver_taxa_juros_efetiva(
            inp.taxa_juros_anual_pos_carencia, inp.aplicar_bonus_adimplencia
        )
        fator_juros_bonus = (
            (1.0 - fno2026.bonus_adimplencia_pct())
            if inp.aplicar_bonus_adimplencia
            else 1.0
        )
        tarifas_basa = (
            fno2026.calcular_tarifas_basa(
                financiamento_rs=fin_total,
                valor_garantias_rs=inp.valor_garantias_avaliadas_rs,
                taxa_analise_pct=inp.taxa_analise_credito_pct,
                taxa_avaliacao_pct=inp.taxa_avaliacao_garantias_pct,
                teto_avaliacao_rs=inp.teto_taxa_avaliacao_garantias_rs,
            )
            if inp.incluir_tarifas_basa
            else {
                "tarifa_analise_credito_rs": 0.0,
                "tarifa_avaliacao_garantias_rs": 0.0,
                "teto_avaliacao_atingido": False,
                "total_rs": 0.0,
            }
        )
        tarifas_basa_total_rs = tarifas_basa["total_rs"]

        # Cronograma de Desembolso, Amortização e Juros (Anos 1 a 6)
        # No 1º ano: carência de principal; juros de implantação conforme planilha (R$ 13.220,32)
        w1 = (fin_obras / 2.0) + fin_projeto
        w2 = (fin_obras / 2.0) + (fin_maq / 2.0)
        w3 = (fin_maq / 2.0) + fin_giro_assoc
        z3 = w1
        z4 = z3 + w2
        z5 = z4 + w3
        tx_mes = _engine_mensal.taxa_implantacao_mes(inp.taxa_juros_anual_pos_carencia)
        juros_ano1_nominal = (z3 * tx_mes) + (z3 * tx_mes) + (z4 * tx_mes) + (z5 * tx_mes * 8.0)
        juros_ano1 = juros_ano1_nominal * fator_juros_bonus

        amortizacao = [0.0] * n_years
        juros_fin = [0.0] * n_years
        saldo_devedor = [0.0] * n_years

        amortizacao[0] = 0.0
        juros_fin[0] = juros_ano1
        saldo_devedor[0] = fin_total

        # Ano 2 amortiza o giro associado (carência 12m + amortização 12m)
        amortizacao[1] = fin_giro_assoc
        juros_fin[1] = taxa_juros_efetiva_aa * saldo_devedor[0]
        saldo_devedor[1] = saldo_devedor[0] - amortizacao[1]

        # Anos 3 a 6 amortizam o investimento fixo em 4 parcelas anuais iguais (48 meses);
        # para horizontes > 6 anos (BL-06), limita ao saldo devedor remanescente (zera após quitação).
        for t in range(2, n_years):
            amortizacao[t] = min(saldo_devedor[1] / 4.0, saldo_devedor[t - 1])
            juros_fin[t] = taxa_juros_efetiva_aa * saldo_devedor[t - 1]
            saldo_devedor[t] = max(0.0, saldo_devedor[t - 1] - amortizacao[t])

        # Economia de juros do cenário com bônus (série nominal − efetiva):
        # com o toggle desligado a diferença é zero (Golden Master intacto).
        juros_nominal_total = juros_ano1_nominal + inp.taxa_juros_anual_pos_carencia * sum(
            saldo_devedor[t - 1] for t in range(1, n_years)
        )
        economia_juros_total_rs = max(0.0, juros_nominal_total - sum(juros_fin))

        # Demonstrativo MENSAL da dívida (M32 — seção 3.1 do documento legado):
        # implantação com 3 desembolsos (m1, m3, m4) e juros de 0,643%/mês sobre
        # o saldo acumulado; carência de 12m (só juros); giro em 12 parcelas;
        # fixo em 48 parcelas. Taxa mensal = (1+i_a.a.)^(1/12)-1. Aditivo: a
        # matemática anual certificada acima não é alterada.
        taxa_mensal = (1.0 + taxa_juros_efetiva_aa) ** (1.0 / 12.0) - 1.0
        cronograma_mensal: List[Dict[str, Any]] = []
        saldo_m = 0.0
        desembolsos = {1: w1, 3: w2, 4: w3}
        for mes in range(1, 73):
            desemb = desembolsos.get(mes, 0.0)
            saldo_m += desemb
            if mes <= 11:
                juros_m = saldo_m * tx_mes * fator_juros_bonus
                amort_m = 0.0
                fase = "implantacao"
            elif mes == 12:
                juros_m = 0.0
                amort_m = 0.0
                fase = "carencia"
            elif mes <= 24:
                juros_m = saldo_m * taxa_mensal
                amort_m = fin_giro_assoc / 12.0
                fase = "amortizacao_giro"
            else:
                juros_m = saldo_m * taxa_mensal
                amort_m = saldo_devedor[1] / 48.0 if saldo_devedor[1] > 0 else 0.0
                fase = "amortizacao_fixo"
            amort_m = min(amort_m, saldo_m)
            saldo_m = max(0.0, saldo_m - amort_m)
            cronograma_mensal.append({
                "mes": mes,
                "fase": fase,
                "desembolso_rs": mq(desemb, 2),
                "juros_rs": mq(juros_m, 2),
                "amortizacao_rs": mq(amort_m, 2),
                "saldo_devedor_rs": mq(saldo_m, 2),
            })

        # 2. Projeção de Produção, Custos Diretos e Indiretos (Seções 5.1 a 5.3)
        qtd_produzida = [inp.capacidade_instalada_anual_kg * cap for cap in inp.curva_ocupacao_capacidade]
        mp_kg = [q * inp.coef_materia_prima_por_kg for q in qtd_produzida]
        custo_mp = [m * inp.preco_materia_prima_kg for m in mp_kg]
        ms_kg = [q * inp.coef_mat_secundario_por_kg for q in qtd_produzida]
        custo_ms = [s * inp.preco_mat_secundario_kg for s in ms_kg]

        # Embalagens: 70% em sacos vácuo 30kg (R$ 0,98) + 30% em sacos 1kg (R$ 0,12) + 1 cx papelão/30kg (R$ 1,50)
        custo_emb = [
            ((0.70 * q / 30.0) * 0.98) + ((0.30 * q) * 0.12) + ((q / 30.0) * 1.50)
            for q in qtd_produzida
        ]
        mod_anual = [inp.folha_direta_anual_rs] * n_years
        enc_mod_anual = [inp.folha_direta_anual_rs * inp.encargos_sociais_pct] * n_years

        custos_diretos = [
            custo_mp[t] + custo_ms[t] + custo_emb[t] + mod_anual[t] + enc_mod_anual[t]
            for t in range(n_years)
        ]

        # Custos Indiretos
        moi_anual = [inp.folha_indireta_anual_rs] * n_years
        enc_moi_anual = [inp.folha_indireta_anual_rs * inp.encargos_sociais_pct] * n_years

        energia_kwh = []
        for t, cap in enumerate(inp.curva_ocupacao_capacidade):
            base_kwh = inp.consumo_energia_cap_plena_kwh
            if not inp.corrigir_bugs_planilha_legada and t == 0:
                base_kwh = 57_439.0  # Bug 6 da planilha original
            energia_kwh.append(base_kwh * cap)

        custo_energia = [
            k * inp.tarifa_energia_kwh * (1.0 + inp.aliquota_icms_energia)
            for k in energia_kwh
        ]
        manutencao = [inv_fixo_total * 0.005] * n_years
        seguros_val = (inp.obras_civis_total_rs * 0.0035) + (inp.maquinas_equipamentos_total_rs * 0.01)
        seguros = [seguros_val] * n_years
        depreciacao_in1700_detalhe: Optional[Dict[str, Any]] = None
        if inp.metodo_depreciacao == "in1700_item":
            # FILA-DEPR-01 (opt-in): cada bem depreciado na classe do Anexo III
            # da IN RFB 1.700/2017, pro-rata mensal a partir de
            # mes_inicio_operacao. Memória de cálculo vai ao bloco
            # "depreciacao_in1700" do resultado.
            depreciacao, depreciacao_in1700_detalhe = (
                _depreciacao_in1700.resolver_depreciacao_projeto(
                    inp, n_years, inp.mes_inicio_operacao,
                )
            )
        else:
            depreciacao_val = (
                (inp.moveis_utensilios_total_rs * 0.10)
                + (inp.obras_civis_total_rs * 0.04)
                + (inp.maquinas_equipamentos_total_rs * 0.10)
                + (inp.veiculo_total_rs * 0.20)
                + (inp.instalacoes_total_rs * 0.04)
                + (inp.montagem_engenharia_total_rs * 0.10)
            )
            depreciacao = [depreciacao_val] * n_years
        transporte = [6_000.0] * n_years
        sub_indiretos = [
            moi_anual[t] + enc_moi_anual[t] + custo_energia[t] + manutencao[t] + seguros[t] + depreciacao[t] + transporte[t]
            for t in range(n_years)
        ]
        outros_indiretos = [0.01 * s + inp.outros_indiretos_adicionais_anual_rs for s in sub_indiretos]
        custos_indiretos = [sub_indiretos[t] + outros_indiretos[t] for t in range(n_years)]
        cpv_total = [custos_diretos[t] + custos_indiretos[t] for t in range(n_years)]

        # 3. Receita Operacional Bruta (ROB), Tributos e DRE (Seções 5.4 e 5.5)
        rec_principal = [q * inp.preco_venda_principal_kg for q in qtd_produzida]
        rec_subproduto = [(mp_kg[t] - qtd_produzida[t]) * inp.preco_venda_subproduto_kg for t in range(n_years)]
        rob = [rec_principal[t] + rec_subproduto[t] for t in range(n_years)]

        # --- Modos de cálculo efetivos (M28): pré-cálculo das alíquotas de regime ---
        nome_produtos = f"{inp.produto_principal} {inp.subproduto_nome}"
        # G3 (plano RTC) + F05/F08: precedência da cesta básica —
        # 1) produto_cesta_basica explícito (soberano, confirmado);
        # 2) classificação NCM do snapshot (confirmada quando inequívoca;
        #    ambígua ou excetuada → sem redução e sem cesta, nunca cai na
        #    heurística para reintroduzir o benefício);
        # 3) heurística por nome (acento/fronteira de palavra) — rotulada
        #    NÃO confirmada.
        ncm_classif = rtc_tables.classificar_ncm(inp.ncm_produto) if inp.ncm_produto else None
        cesta_kw = produto_cesta_basica_heuristica(nome_produtos)
        if inp.produto_cesta_basica is not None:
            cesta_basica = bool(inp.produto_cesta_basica)
            cesta_fonte = "input_explicito"
            cesta_confirmado = True
        elif ncm_classif is not None:
            cesta_basica = bool(ncm_classif["aliquota_zero"])
            cesta_confirmado = not ncm_classif.get("ambiguo")
            cesta_fonte = (
                "ncm_ambiguo_sem_reducao"
                if ncm_classif.get("ambiguo")
                else (
                    "excecao_ncm_aplicavel"
                    if ncm_classif.get("excecao_ncm_aplicavel")
                    else "ncm_snapshot_rfb"
                )
            )
        else:
            cesta_basica = cesta_kw
            cesta_fonte = (
                "heuristica_palavra_chave_nao_confirmada"
                if cesta_kw
                else "heuristica_sem_match_nao_confirmado"
            )
            cesta_confirmado = False
        SIMPLES_ANEXO_II = [
            (180_000.0, 0.040, 0.0), (360_000.0, 0.073, 5_940.0),
            (720_000.0, 0.095, 13_860.0), (1_800_000.0, 0.104, 22_500.0),
            (3_600_000.0, 0.112, 36_900.0), (4_800_000.0, 0.147, 85_500.0),
        ]

        def _simples_efetiva(rbt12: float) -> float:
            faixa = next((f for f in SIMPLES_ANEXO_II if rbt12 <= f[0]), SIMPLES_ANEXO_II[-1])
            return max(0.0, (rbt12 * faixa[1] - faixa[2]) / rbt12) if rbt12 > 0 else faixa[1]

        simples_efetiva = [_simples_efetiva(r) for r in rob]
        das_simples = [rob[t] * simples_efetiva[t] for t in range(n_years)]
        # F06: o cenário pleno iva_dual resolve a referência pelo cenário
        # (trava/oficial/estresse/manual) e aplica o red_fator do NCM por
        # tributo sobre o split CBS/IBS-UF/IBS-Mun — igual à transição.
        # É carga BRUTA sobre a ROB, sem créditos de entradas/ativo (o
        # líquido a recolher só existe na apuração por fora da transição).
        ref_iva_cenario, fonte_ref_iva_cenario = rtc_tables.aliquota_iva_referencia(
            inp.cenario_aliquota_iva, inp.aliquota_referencia_iva
        )
        _red_pct = (ncm_classif or {}).get("reducao_pct") or {}
        red_fator = {
            "cbs": 1.0 - (_red_pct.get("cbs", 0.0) / 100.0),
            "ibs_uf": 1.0 - (_red_pct.get("ibs_uf", 0.0) / 100.0),
            "ibs_mun": 1.0 - (_red_pct.get("ibs_mun", 0.0) / 100.0),
        }
        if inp.produto_cesta_basica is False and (ncm_classif or {}).get("aliquota_zero"):
            # Input explícito soberano: "não é cesta" cancela a alíquota
            # zero do NCM (redução parcial inequívoca continua valendo).
            red_fator = {"cbs": 1.0, "ibs_uf": 1.0, "ibs_mun": 1.0}
        _share_cbs = inp.pct_cbs_sobre_iva_ref
        _share_ibs_uf = (1.0 - inp.pct_cbs_sobre_iva_ref) * (1.0 - inp.pct_ibs_mun_sobre_ibs)
        _share_ibs_mun = (1.0 - inp.pct_cbs_sobre_iva_ref) * inp.pct_ibs_mun_sobre_ibs
        aliq_iva_dual = 0.0 if cesta_basica else ref_iva_cenario * (
            _share_cbs * red_fator["cbs"]
            + _share_ibs_uf * red_fator["ibs_uf"]
            + _share_ibs_mun * red_fator["ibs_mun"]
        )
        iva_dual = [r * aliq_iva_dual for r in rob]

        # G1 (plano RTC §7-F2): no modo de transição, a alíquota interna
        # modal de ICMS deriva da UF pela tabela jurisdicional COMSEFAZ —
        # TO corrige para 20% (Lei nº 4.141/2023). Override manual:
        # aliquota_icms_vendas fora do default legado (0.17) prevalece.
        transicao_ativa = inp.regime_consumo == "iva_dual_transicao"
        if transicao_ativa and inp.aliquota_icms_vendas == 0.17:
            aliq_uf = rtc_tables.aliquota_icms_modal_uf(inp.uf)
            if aliq_uf is not None:
                aliquota_icms_operacao = aliq_uf
                fonte_aliquota_icms = "tabela_modal_uf_comsefaz"
            else:
                aliquota_icms_operacao = inp.aliquota_icms_vendas
                fonte_aliquota_icms = "input_aliquota_icms_vendas_fallback_uf_ausente"
        else:
            aliquota_icms_operacao = inp.aliquota_icms_vendas
            fonte_aliquota_icms = "input_aliquota_icms_vendas"
        icms_debito = [r * aliquota_icms_operacao for r in rob]
        gastos_gerais_icms = [custo_mp[t] + custo_ms[t] + custo_emb[t] + custo_energia[t] for t in range(n_years)]
        # L7 (auditoria científica, opt-in — vault doc 15): a convenção legada
        # aplica uma única alíquota a débitos e créditos e ignora o CIAP
        # (crédito do ativo imobilizado em 48 avos — LC 87/1996, art. 20, §5º)
        # e o saldo credor. Com icms_credito_detalhado=True: os créditos de
        # entradas usam aliquota_icms_compras (None → = alíquota de vendas);
        # o CIAP credita 1/48 × ICMS do ativo imobilizado por mês desde a
        # entrada em operação (no horizonte anual: 12 × quota mensal nos anos
        # 1-4 = 48 meses); o recolher tem piso zero e a sobra vira saldo credor.
        aliquota_compras_icms = (
            inp.aliquota_icms_compras
            if inp.aliquota_icms_compras is not None
            else aliquota_icms_operacao
        )
        if inp.icms_credito_detalhado:
            icms_credito_entradas = [g * aliquota_compras_icms for g in gastos_gerais_icms]
            ciap_base = inv_a_realizar * inp.capex_gera_credito_icms_pct
            ciap_credito_mensal = ciap_base * aliquota_compras_icms / 48.0
            icms_credito_ciap = [
                12.0 * ciap_credito_mensal if t < 4 else 0.0
                for t in range(n_years)
            ]
            icms_credito = [
                icms_credito_entradas[t] + icms_credito_ciap[t]
                for t in range(n_years)
            ]
            apuracao_liquida = [
                icms_debito[t] - icms_credito[t] for t in range(n_years)
            ]
            icms_recolher = [max(0.0, x) for x in apuracao_liquida]
            saldo_credor_icms = [max(0.0, -x) for x in apuracao_liquida]
        else:
            # Convenção legada simplificada (paridade planilha): crédito de
            # entradas à alíquota de vendas, sem CIAP e sem piso/saldo credor.
            icms_credito_entradas = [g * aliquota_icms_operacao for g in gastos_gerais_icms]
            ciap_base = 0.0
            ciap_credito_mensal = 0.0
            icms_credito_ciap = [0.0] * n_years
            icms_credito = list(icms_credito_entradas)
            icms_recolher = [icms_debito[t] - icms_credito[t] for t in range(n_years)]
            saldo_credor_icms = [0.0] * n_years
        pis_cofins = [r * inp.aliquota_pis_cofins_vendas for r in rob]

        # TRIB-5 / fatia F2 (plano RTC §7-F2 — OPT-IN) + FILA-RTC-01 (por fora,
        # OT CFC nº 1/2026): modo "iva_dual_transicao".
        # Cada ano t do horizonte ancora ao ano civil ano_inicio_operacao + t
        # e a dedução de vendas compõe, por fase da LC 214/2025 arts. 343-348:
        #   deducoes[t] = icms_recolher×fator_icms + pis_cofins×fator_pis
        # O IVA NÃO entra na DRE: pela OT CFC nº 1/2026, IBS/CBS são cobrados
        # POR FORA — o débito sobre a ROB é repassado ao adquirente (passivo a
        # recolher) e os créditos de entradas/ativo são ativos recuperáveis,
        # fora do custo de estoque/imobilizado. O excedente de créditos
        # acumula na conta separada iva_credito_apropriar (imobiliza capital
        # de giro até compensar débitos futuros) e iva_liquido permanece
        # passivo espontâneo de giro (impostos a recolher). O ano-teste 2026
        # (CBS 0,9% + IBS 0,1%) é integralmente compensável — e no modelo por
        # fora todo o IVA já é transitório por construção.
        serie_transicao: List[Dict[str, Any]] = []
        iva_debito = [0.0] * n_years
        iva_credito_entradas = [0.0] * n_years
        iva_credito_ativo = [0.0] * n_years
        iva_liquido = [0.0] * n_years
        iva_saldo_credor = [0.0] * n_years
        iva_credito_apropriar = [0.0] * n_years
        icms_part = list(icms_recolher)
        pis_part = list(pis_cofins)
        deducoes_transicao: Optional[List[float]] = None
        ano_inicio: Optional[int] = None
        codigo_ibge_resolvido: Optional[int] = None
        ref_iva_efetiva: Optional[float] = None
        fonte_ref_iva: Optional[str] = None
        split_iva_ref: Optional[Dict[str, float]] = None
        if transicao_ativa:
            ano_inicio = inp.ano_inicio_operacao or datas.hoje().year
            codigo_ibge_resolvido = (
                inp.codigo_ibge_municipio
                if inp.codigo_ibge_municipio is not None
                else rtc_tables.resolver_codigo_ibge(inp.municipio, inp.uf)
            )
            # Mesma resolução de cenário do iva_dual pleno (F06/F07).
            ref_iva_efetiva, fonte_ref_iva = ref_iva_cenario, fonte_ref_iva_cenario
            cbs_ref = ref_iva_efetiva * inp.pct_cbs_sobre_iva_ref
            ibs_uf_ref = ref_iva_efetiva * (1.0 - inp.pct_cbs_sobre_iva_ref) * (1.0 - inp.pct_ibs_mun_sobre_ibs)
            ibs_mun_ref = ref_iva_efetiva * (1.0 - inp.pct_cbs_sobre_iva_ref) * inp.pct_ibs_mun_sobre_ibs
            split_iva_ref = {"cbs": cbs_ref, "ibs_uf": ibs_uf_ref, "ibs_mun": ibs_mun_ref}
            # red_fator já resolvido no pré-cálculo (F06; ambíguo → 1,0).
            teste_2026 = rtc_tables.aliquota_teste_2026()
            deducoes_transicao = []
            icms_part, pis_part = [], []
            for t in range(n_years):
                ano = ano_inicio + t
                fase = rtc_tables.fase_transicao(ano)
                if ano <= 2026:
                    cbs_e = teste_2026["cbs"]
                    ibs_uf_e = teste_2026["ibs_uf"]
                    ibs_mun_e = teste_2026["ibs_mun"]
                elif ano <= 2028:
                    cbs_e = max(0.0, cbs_ref - rtc_tables.CBS_DESCONTO_TRANSICAO_PP)
                    ibs_uf_e = rtc_tables.IBS_TESTE_2027_28_UF
                    ibs_mun_e = rtc_tables.IBS_TESTE_2027_28_MUN
                elif ano <= 2032:
                    ramp = fase["ibs_fator"]
                    cbs_e, ibs_uf_e, ibs_mun_e = cbs_ref, ibs_uf_ref * ramp, ibs_mun_ref * ramp
                else:
                    cbs_e, ibs_uf_e, ibs_mun_e = cbs_ref, ibs_uf_ref, ibs_mun_ref
                if cesta_basica:
                    cbs_e = ibs_uf_e = ibs_mun_e = 0.0
                else:
                    cbs_e *= red_fator["cbs"]
                    ibs_uf_e *= red_fator["ibs_uf"]
                    ibs_mun_e *= red_fator["ibs_mun"]
                iva_eff = cbs_e + ibs_uf_e + ibs_mun_e
                iva_debito[t] = rob[t] * iva_eff
                # Crédito de entradas espelha a convenção do ICMS (G4): mesma
                # base (MP + material secundário/embalagem + energia) à
                # alíquota efetiva do ano. No modo detalhado entra também o
                # espelho do CIAP (1/48 avos × 12, anos 1-4). Nota: o IVA real
                # permite apropriação integral imediata do crédito do ativo —
                # o espelho CIAP é deliberadamente conservador. O excedente
                # de créditos não se perde: acumula na conta de créditos a
                # apropriar (por fora — ver abaixo).
                iva_credito_entradas[t] = gastos_gerais_icms[t] * iva_eff
                iva_credito_ativo[t] = (
                    ciap_base * iva_eff / 48.0 * 12.0
                    if (inp.icms_credito_detalhado and t < 4)
                    else 0.0
                )
                # Apuração "por fora" (OT CFC nº 1/2026): débitos e créditos
                # transitam por contas de passivo/ativo, nunca pela DRE.
                # iva_liquido = a recolher do ano após consumir o estoque de
                # créditos a apropriar; o excedente de créditos do ano (ou o
                # saldo remanescente) permanece na conta separada.
                apur = iva_debito[t] - iva_credito_entradas[t] - iva_credito_ativo[t]
                saldo_ant = iva_credito_apropriar[t - 1] if t > 0 else 0.0
                iva_liquido[t] = max(0.0, apur - saldo_ant)
                iva_credito_apropriar[t] = max(0.0, saldo_ant - apur)
                iva_saldo_credor[t] = max(0.0, -apur)
                icms_part.append(icms_recolher[t] * fase["icms_fator"])
                pis_part.append(pis_cofins[t] * fase["pis_cofins_fator"])
                deducoes_transicao.append(icms_part[t] + pis_part[t])
                serie_transicao.append({
                    "ano_rel": t + 1,
                    "ano_civil": ano,
                    "fase": fase["fase"],
                    "icms_fator": fase["icms_fator"],
                    "aliquota_icms_efetiva_pct": mq(aliquota_icms_operacao * 100, 2),
                    "cbs_pct": mq(cbs_e * 100, 3),
                    "ibs_uf_pct": mq(ibs_uf_e * 100, 3),
                    "ibs_mun_pct": mq(ibs_mun_e * 100, 3),
                    "iva_efetivo_pct": mq(iva_eff * 100, 3),
                    "icms_rs": mq(icms_part[t], 2),
                    "pis_cofins_rs": mq(pis_part[t], 2),
                    "iva_debito_rs": mq(iva_debito[t], 2),
                    "iva_credito_rs": mq(iva_credito_entradas[t] + iva_credito_ativo[t], 2),
                    "iva_liquido_rs": mq(iva_liquido[t], 2),
                    "iva_credito_apropriar_rs": mq(iva_credito_apropriar[t], 2),
                    "deducao_total_rs": mq(deducoes_transicao[t], 2),
                })

        # Tributo sobre o consumo efetivamente recolhido, conforme o regime de cálculo:
        # - simples_anexo_ii: DAS unificado substitui ICMS+PIS/COFINS (+IRPJ/CSLL/CPP)
        # - iva_dual: IBS+CBS do cenário pleno 2033 (0% cesta básica — Anexo I LC 214/2025)
        # - iva_dual_transicao: blend ano a ano da transição (série acima;
        #   IVA cobrado POR FORA fora da DRE — OT CFC nº 1/2026)
        # - legado: ICMS a recolher (débito−crédito) + PIS/COFINS (paridade planilha)
        if inp.regime_tributario == "simples_anexo_ii":
            deducoes_vendas = list(das_simples)
        elif deducoes_transicao is not None:
            deducoes_vendas = list(deducoes_transicao)
        elif inp.regime_consumo == "iva_dual":
            deducoes_vendas = list(iva_dual)
        else:
            deducoes_vendas = [icms_recolher[t] + pis_cofins[t] for t in range(n_years)]
        rol_receita_liquida = [rob[t] - deducoes_vendas[t] for t in range(n_years)]
        lucro_bruto = [rol_receita_liquida[t] - cpv_total[t] for t in range(n_years)]

        # Despesas Operacionais (Seção 6)
        desp_comerciais = [(0.01 + 0.005) * r for r in rob]  # 1% propaganda + 0.5% outras
        pro_labore_anual = inp.pro_labore_mensal_total_rs * 12.0
        desp_adm = [pro_labore_anual + (0.03 * r) for r in rob]
        vendas_prazo = [r * inp.pct_vendas_a_prazo for r in rob]
        outras_desp_fin = [0.005 * vp for vp in vendas_prazo]
        desp_fin = [juros_fin[t] + outras_desp_fin[t] for t in range(n_years)]
        desp_operacionais = [desp_comerciais[t] + desp_adm[t] + desp_fin[t] for t in range(n_years)]

        lucro_op_liquido = [lucro_bruto[t] - desp_operacionais[t] for t in range(n_years)]

        def _impostos_do_lucro(lol: List[float]) -> Tuple[List[float], List[float], List[float]]:
            """(CSLL, lucro antes do IRPJ, IRPJ) de cada ano, no regime do projeto."""
            if inp.regime_tributario == "simples_anexo_ii":
                # DAS unificado já recolhe IRPJ/CSLL (substituídos nas deduções de vendas)
                return [0.0] * n_years, list(lol), [0.0] * n_years
            if inp.regime_tributario == "lucro_presumido":
                base_irpj, base_csll = regimes.bases_do_presumido(inp.setor)
                csll = [r * base_csll * 0.09 for r in rob]
                return csll, [lol[t] - csll[t] for t in range(n_years)], [
                    r * base_irpj * 0.15 + max(0.0, r * base_irpj - 240_000.0) * 0.10 for r in rob]
            if inp.regime_tributario == "lucro_real":
                # IRPJ 15% + adicional 10% sobre excedente de R$ 240 mil/ano; CSLL 9%
                csll = [max(0.0, x) * 0.09 for x in lol]
                antes = [lol[t] - csll[t] for t in range(n_years)]
                return csll, antes, [max(0.0, x) * 0.15 + max(0.0, x - 240_000.0) * 0.10 for x in antes]
            # Convenção da planilha legada (CSLL 9,09%; IRPJ 25%/30%). Prejuízo não gera
            # imposto: a planilha devolvia dinheiro, o que a lei não faz.
            csll = [max(0.0, x) * 0.0909 for x in lol]
            antes = [lol[t] - csll[t] for t in range(n_years)]
            return csll, antes, [x * 0.30 if x > 179_999.99 else max(0.0, x) * 0.25 for x in antes]

        csll, llair, irpj = _impostos_do_lucro(lucro_op_liquido)
        lucro_liquido = [llair[t] - irpj[t] for t in range(n_years)]

        # 4. Necessidades de Capital de Giro (Seção 5.6)
        caixa_minimo = [
            ((cpv_total[t] + desp_comerciais[t] + desp_adm[t] - depreciacao[t]) / 360.0) * inp.prazo_caixa_minimo_dias
            for t in range(n_years)
        ]
        # Bug 2 check: Na planilha legada, FC6 multiplica DU5 (que já é 30% da ROB) por 0.3 de novo
        if inp.corrigir_bugs_planilha_legada:
            financ_vendas = [(vendas_prazo[t] * inp.prazo_medio_vendas_dias) / 360.0 for t in range(n_years)]
        else:
            financ_vendas = [(vendas_prazo[t] * inp.pct_vendas_a_prazo * inp.prazo_medio_vendas_dias) / 360.0 for t in range(n_years)]

        estoque_mp = [(custo_mp[t] * inp.prazo_estoque_mp_dias) / 360.0 for t in range(n_years)]
        estoque_ms = [((custo_ms[t] + custo_emb[t]) * inp.prazo_estoque_ms_dias) / 360.0 for t in range(n_years)]
        estoque_pa = [((cpv_total[t] - depreciacao[t]) * inp.prazo_estoque_pa_dias) / 360.0 for t in range(n_years)]
        # OT CFC nº 1/2026 (por fora): o estoque de créditos de IVA a
        # apropriar é um ativo que imobiliza capital de giro até compensar
        # débitos — entra nas necessidades (zero fora do modo transição).
        # F09: no Simples o DAS unificado substitui a composição — a série
        # de transição é só consultiva e nem o estoque de créditos de IVA
        # imobiliza giro do optante.
        simples_ativo = inp.regime_tributario == "simples_anexo_ii"
        credito_iva_no_giro = (
            [0.0] * n_years if simples_ativo else iva_credito_apropriar
        )
        necessidades_giro = [
            caixa_minimo[t] + financ_vendas[t] + estoque_mp[t] + estoque_ms[t] + estoque_pa[t] + credito_iva_no_giro[t]
            for t in range(n_years)
        ]

        cred_fornec = [
            ((custo_mp[t] + custo_ms[t] + custo_energia[t] + manutencao[t]) * inp.prazo_fornecedores_dias) / 360.0
            for t in range(n_years)
        ]
        # L4: percentual da ROB descontável e prazo médio agora paramétricos
        # (defaults 70%/5d preservam o Golden Master)
        desc_duplicatas = [
            (rob[t] * inp.pct_rob_desconto_duplicatas * inp.prazo_desconto_duplicatas_dias) / 360.0
            for t in range(n_years)
        ]
        # Impostos a recolher como fonte espontânea de giro. No modo por fora
        # (transição), o IVA líquido a recolher do ano é passivo de giro à
        # parte das deduções da DRE (que já excluem o IVA — OT CFC nº 1/2026).
        # F09: Simples NÃO soma iva_liquido no giro (DAS já é o desembolso
        # integral; somar o IVA da série consultiva duplicaria o tributo).
        if simples_ativo:
            tributo_giro_base = deducoes_vendas
        elif transicao_ativa:
            tributo_giro_base = [deducoes_vendas[t] + iva_liquido[t] for t in range(n_years)]
        elif inp.regime_consumo in ("iva_dual", "iva_dual_transicao"):
            tributo_giro_base = deducoes_vendas
        else:
            tributo_giro_base = icms_recolher
        impostos_giro = [(tributo_giro_base[t] * 15.0) / 360.0 for t in range(n_years)]
        fco_giro_recurso = [fin_giro_assoc if t == 0 else 0.0 for t in range(n_years)]
        recursos_giro = [
            cred_fornec[t] + desc_duplicatas[t] + impostos_giro[t] + fco_giro_recurso[t]
            for t in range(n_years)
        ]
        cap_giro_proprio = [necessidades_giro[t] - recursos_giro[t] for t in range(n_years)]
        var_cap_giro = [0.0] * n_years
        var_cap_giro[0] = cap_giro_proprio[0]
        for t in range(1, n_years):
            var_cap_giro[t] = cap_giro_proprio[t] - cap_giro_proprio[t - 1] - fco_giro_recurso[t - 1]

        inv_total_empreendimento = inv_fixo_total + (var_cap_giro[0] + fin_giro_assoc) + custo_projeto_total

        # 5. Fluxo de Caixa, PEO, PEF, VPL e TIR (Seção 5.7 e Seção V)
        # Com csll_em_caixa=False (convenção legada/default), a CSLL já sai de
        # caixa no próprio ano da competência (embutida em lucro_liquido).
        # Com csll_em_caixa=True (opt-in L2), estornamos csll[t] na autogeração
        # — espelhando irpj[t] — para que o desembolso ocorra uma única vez em
        # pagamentos_fc com diferimento de 1 ano (csll_pago[t] = csll[t-1]).
        auto_geracao_caixa = [
            lucro_liquido[t] + depreciacao[t] + irpj[t] + (csll[t] if inp.csll_em_caixa else 0.0)
            for t in range(n_years)
        ]
        # FILA-FNO26-01: tarifas BASA (análise + avaliação de garantias) são
        # uso de capital quitado com recursos próprios no protocolo — entram
        # nos usos e elevam o aporte residual, preservando Usos == Fontes.
        usos_totais = inv_fixo_total + necessidades_giro[0] + custo_projeto_total + tarifas_basa_total_rs
        rec_terceiros_giro = recursos_giro[0] - fin_giro_assoc
        aporte_proprio_total = usos_totais - fin_total - rec_terceiros_giro

        recebimentos_fc = [
            auto_geracao_caixa[t] + ((fin_total - fin_giro_assoc) if t == 0 else 0.0) + (aporte_proprio_total if t == 0 else 0.0)
            for t in range(n_years)
        ]
        ir_pago = [0.0 if t == 0 else irpj[t - 1] for t in range(n_years)]
        # L2 (auditoria científica, opt-in — vault doc 15): com csll_em_caixa=True,
        # a CSLL é estornada em auto_geracao_caixa[t] e lançada como desembolso
        # explícito com a MESMA convenção temporal do IRPJ (competência→caixa +1 ano):
        # csll_pago[t] = csll[t-1] (ano 1 = 0), sem dupla contagem.
        csll_pago = [
            (csll[t - 1] if (inp.csll_em_caixa and t > 0) else 0.0)
            for t in range(n_years)
        ]
        # O imposto do último ano vence depois do prazo analisado, mas é dívida do projeto: sai no
        # fechamento, no valor cheio. Sem isto, o VPL ignorava uma conta certa. Fora do serviço da
        # dívida: não entra no ICSD. O modo da planilha original continua sem ele.
        def _imposto_em_caixa(imposto: List[float], no_ano_seguinte: bool) -> List[float]:
            if not no_ano_seguinte:
                return imposto
            pago = [0.0] + imposto[:-1]
            if inp.corrigir_bugs_planilha_legada:
                pago[-1] += imposto[-1]
            return pago

        imposto_a_vencer = [0.0] * n_years
        if inp.corrigir_bugs_planilha_legada:
            imposto_a_vencer[-1] = irpj[-1] + (csll[-1] if inp.csll_em_caixa else 0.0)
        pagamentos_fc = [
            ((inv_fixo_total + custo_projeto_total + tarifas_basa_total_rs) if t == 0 else 0.0) + amortizacao[t] + ir_pago[t] + csll_pago[t] + imposto_a_vencer[t] + max(0.0, var_cap_giro[t])
            for t in range(n_years)
        ]
        saldo_caixa = [recebimentos_fc[t] - pagamentos_fc[t] for t in range(n_years)]

        # FILA-FLEUR-01 — Dinâmica de Fleuriet mensal (aditiva/derivada):
        # NCG = ACC − PCC e ST = CDG − NCG mês a mês; alerta de efeito
        # tesoura (ST < 0 com ΔNCG > ΔCDG) e ΔNCG reconciliada ao CFADS.
        # Camada consultiva — nenhum cálculo certificado é alterado.
        pcc_anual = [cred_fornec[t] + impostos_giro[t] for t in range(n_years)]
        cdg_inicial = (
            (fin_total + aporte_proprio_total)
            - (inv_fixo_total + custo_projeto_total + tarifas_basa_total_rs)
        )
        fleuriet_mensal = None if somente_retorno else _fleuriet.build_fleuriet_mensal(
            acc_anual=necessidades_giro,
            pcc_anual=pcc_anual,
            cdg_inicial=cdg_inicial,
            resultado_retido_anual=[
                lucro_liquido[t] + depreciacao[t] for t in range(n_years)
            ],
            amortizacao_mensal=[x["amortizacao_rs"] for x in cronograma_mensal],
            var_cap_giro_anual=var_cap_giro,
        )

        # Análise Vertical, Margem de Contribuição e Ponto de Equilíbrio (PEO e PEF)
        # L3 (auditoria científica, opt-in — vault doc 15): no modo legado,
        # desp_operacionais inteiro entra na parcela variável da margem de
        # contribuição, tratando o pró-labore — custo fixo por natureza (vive em
        # pro_labore_mensal_total_rs e entra via desp_adm) — como variável e
        # distorcendo PEO/PEF marginais. Com pro_labore_classificacao="fixo", o
        # pró-labore sai da parcela variável e é somado aos custos fixos —
        # reclassificação exclusiva para ponto de equilíbrio: DRE, lucro e
        # fluxo de caixa não são alterados.
        pro_labore_fixo = inp.pro_labore_classificacao == "fixo"
        pro_labore_em_fixos = pro_labore_anual if pro_labore_fixo else 0.0
        custos_fixos_anual = [
            transporte[t] + mod_anual[t] + moi_anual[t] + enc_mod_anual[t] + enc_moi_anual[t] + manutencao[t] + seguros[t] + depreciacao[t]
            + pro_labore_em_fixos
            for t in range(n_years)
        ]

        custos_variaveis_anual = []
        for t in range(n_years):
            emb_val = custo_emb[t]
            # Bug 1 da planilha legada: GV9 (Ano 3) lê AL6 (Ano 4) e GX9 (Ano 4) lê AM6 (Ano 5)
            if not inp.corrigir_bugs_planilha_legada and t in (2, 3):
                emb_val = custo_emb[t + 1]
            cv = (
                deducoes_vendas[t] + custo_mp[t] + custo_ms[t] + custo_energia[t] + emb_val
                + desp_operacionais[t] + outros_indiretos[t] - pro_labore_em_fixos
            )
            custos_variaveis_anual.append(cv)

        margem_contribuicao = [rob[t] - custos_variaveis_anual[t] for t in range(n_years)]
        peo_pct = [custos_fixos_anual[t] / margem_contribuicao[t] for t in range(n_years)]
        peo_rs = [peo_pct[t] * rob[t] for t in range(n_years)]
        pef_pct = [(custos_fixos_anual[t] + amortizacao[t]) / margem_contribuicao[t] for t in range(n_years)]

        pef_rs = []
        for t in range(n_years):
            # Bug 4 da planilha legada: HU12 (Ano 2) multiplica HS12 por GR3 (ROB Ano 1) em vez de GT3 (ROB Ano 2)
            rob_ref = rob[0] if (not inp.corrigir_bugs_planilha_legada and t == 1) else rob[t]
            pef_rs.append(pef_pct[t] * rob_ref)

        # Custo de capital efetivo (M-aditivo): "fixo" reproduz a TMA paramétrica
        # do documento legado; "wacc" pondera custo de equity e custo da dívida
        # pós-imposto pelos pesos das fontes (invariante Usos == Fontes).
        custo_divida_pos_imposto = taxa_juros_efetiva_aa * (1.0 - inp.aliquota_irpj_efetiva)
        # Pesos normalizados sobre o capital remunerado (financiamento + aporte);
        # o giro de terceiros é passivo operacional não-oneroso e fica fora do WACC.
        capital_remunerado = fin_total + aporte_proprio_total
        if capital_remunerado > 0.01:
            w_equity = aporte_proprio_total / capital_remunerado
            w_divida = fin_total / capital_remunerado
        else:
            w_equity, w_divida = 1.0, 0.0
        if inp.metodo_tma == "wacc":
            tma = w_equity * inp.custo_equity_anual + w_divida * custo_divida_pos_imposto
        elif inp.metodo_tma == "selic":
            # TMA = meta Selic (BCB SGS 432, cache 24h) + prêmio; fallback = TMA legada
            from src.connectors_bcb import tma_selic_premio
            tma = tma_selic_premio(inp.premio_risco_selic, fallback=inp.tma_desconto_anual)
        else:
            tma = inp.tma_desconto_anual

        # VPL, TIR e Payback Descontado
        fluxo_descontado = [saldo_caixa[t] / ((1.0 + tma) ** (t + 1)) for t in range(n_years)]
        vp_fluxos = sum(fluxo_descontado)
        vpl_liquido = vp_fluxos - inv_total_empreendimento

        # Cálculo de TIR (método de Brent — scipy brentq, FILA-TIR-01) para
        # 6 anos. Os fluxos são anuais, portanto a raiz de NPV(r)=0 já é a
        # TIR anual. AUD-MET-13: tir=None quando a taxa é indefinida (fluxo
        # sem inversão de sinal ou sem raiz real em r > -1) ou ambígua
        # (múltiplas raízes — Hazen, 2003); o status explícito substitui o
        # "0,00%" artificial. FILA-TIR-01: em multiplas_raizes a métrica
        # bancária canônica passa a ser a TIRM (MIRR à TMA) + warning.
        cashflows_6y = [-inv_total_empreendimento] + saldo_caixa
        tir_periodo_6y, tir_status, raizes_tir = self._irr_status(cashflows_6y)
        tir_anual_6y = tir_periodo_6y if tir_periodo_6y is not None and tir_periodo_6y > -1.0 else None
        # TIRM (MIRR): taxa de financiamento = taxa de reinvestimento = TMA
        # efetiva resolvida (fixo/wacc/selic) — mesma taxa do VPL.
        tir_modificada_6y = irr_solvers.mirr(cashflows_6y, tma, tma)

        # Payback Descontado exato por interpolação — None quando o investimento
        # não é recuperado no horizonte (não confundir com "paga no último ano").
        if inv_total_empreendimento <= 0.0:
            payback_descontado_anos: Optional[float] = 0.0
        else:
            payback_descontado_anos = None
        acum_desc = -inv_total_empreendimento
        for t, fd in enumerate(fluxo_descontado):
            prev = acum_desc
            acum_desc += fd
            if prev < 0 and acum_desc >= 0:
                payback_descontado_anos = t + (abs(prev) / fd)
                break
        payback_status = "ok" if payback_descontado_anos is not None else "nao_recupera"
        retorno = {
            "vpl_liquido_12aa_rs": mq(vpl_liquido, 2),
            "tir_interna_6_anos_pct": mq(tir_periodo_6y * 100.0, 2) if tir_periodo_6y is not None else None,
            "payback_descontado_anos": mq(payback_descontado_anos, 2) if payback_descontado_anos is not None else None,
        }
        if somente_retorno:
            return {"indicadores_viabilidade": retorno}

        # TIR por horizonte (3, 4, 5 e 6 anos), TIR descontada e TIR mensal —
        # reproduz o quadro "T.I.R PERÍODO / ANUAL / MENSAL" do documento legado.
        tir_por_horizonte = []
        for h in (3, 4, 5, 6):
            if h > n_years:
                break
            tir_h, tir_h_status, _ = self._irr_status([-inv_total_empreendimento] + saldo_caixa[:h])
            # TIR descontada: IRR sobre os fluxos já descontados à TMA,
            # conforme o quadro "T.I.R. DESCONTADA" do documento legado.
            tir_desc_h, tir_desc_h_status, _ = self._irr_status([-inv_total_empreendimento] + fluxo_descontado[:h])
            if inp.corrigir_bugs_planilha_legada:
                # Correto: a IRR de fluxos anuais já é uma taxa anual — a planilha
                # original re-derivava a taxa com (1+r)^(1/h)-1 nas colunas
                # "anual"/"mensal", subestimando o retorno (anomalia auditada).
                tir_h_anual = tir_h if tir_h is not None and tir_h > -1.0 else None
                tir_desc_anual = tir_desc_h if tir_desc_h is not None and tir_desc_h > -1.0 else None
            else:
                tir_h_anual = ((1.0 + tir_h) ** (1.0 / h)) - 1.0 if tir_h is not None and tir_h > -1.0 else None
                tir_desc_anual = ((1.0 + tir_desc_h) ** (1.0 / h)) - 1.0 if tir_desc_h is not None and tir_desc_h > -1.0 else None
            tir_h_mensal = ((1.0 + tir_h_anual) ** (1.0 / 12.0)) - 1.0 if tir_h_anual is not None and tir_h_anual > -1.0 else None
            tir_desc_mensal = ((1.0 + tir_desc_anual) ** (1.0 / 12.0)) - 1.0 if tir_desc_anual is not None and tir_desc_anual > -1.0 else None
            tir_por_horizonte.append({
                "horizonte_anos": h,
                "tir_periodo_pct": mq(tir_h * 100.0, 2) if tir_h is not None else None,
                "tir_anual_pct": mq(tir_h_anual * 100.0, 2) if tir_h_anual is not None else None,
                "tir_mensal_pct": mq(tir_h_mensal * 100.0, 2) if tir_h_mensal is not None else None,
                "tir_descontada_periodo_pct": mq(tir_desc_h * 100.0, 2) if tir_desc_h is not None else None,
                "tir_descontada_anual_pct": mq(tir_desc_anual * 100.0, 2) if tir_desc_anual is not None else None,
                "tir_descontada_mensal_pct": mq(tir_desc_mensal * 100.0, 2) if tir_desc_mensal is not None else None,
                "tir_status": tir_h_status,
                "tir_descontada_status": tir_desc_h_status,
            })

        # Equivalência física do ponto de equilíbrio (didática do documento
        # legado: "equivale a vender X toneladas de charque por mês")
        preco_medio = (
            (inp.preco_venda_principal_kg + inp.preco_venda_subproduto_kg) / 2.0
            if inp.preco_venda_subproduto_kg
            else inp.preco_venda_principal_kg
        )
        peo_kg_mes = [
            mq(peo_rs[t] / preco_medio / 12.0, 1) if preco_medio > 0 else 0.0
            for t in range(n_years)
        ]
        pef_kg_mes = [
            mq(pef_rs[t] / preco_medio / 12.0, 1) if preco_medio > 0 else 0.0
            for t in range(n_years)
        ]

        # =====================================================================
        # Manifesto do grafo — registro declarativo em ordem topológica.
        # AUD-MET-14: TODOS os nós são registrados aqui, em ordem de
        # dependência real (dep sempre registrada antes do dependente).
        # _add_node rejeita duplicata e dep inexistente; assert_dag() (Kahn)
        # valida a aciclicidade antes do retorno — a linhagem persistida em
        # graph_nodes/graph_edges não pode divergir da dependência real sem
        # levantar erro.
        # =====================================================================

        # Seções 3 e 4 — Investimento fixo, financiamento e cronograma da dívida
        self._add_node("inv_fixo_a_realizar", inv_a_realizar, ["maquinas", "moveis", "obras_civis"])
        self._add_node("inv_fixo_total", inv_fixo_total, ["terreno", "inv_fixo_a_realizar"])
        self._add_node("fin_obras", fin_obras, ["obras_civis", "pct_fin"])
        self._add_node("fin_maq", fin_maq, ["maquinas", "pct_fin"])
        self._add_node("fin_giro_assoc", fin_giro_assoc, ["fin_obras", "fin_maq"])
        self._add_node("custo_projeto_total", custo_projeto_total, ["fin_obras", "fin_maq", "fin_giro_assoc"])
        self._add_node("fin_projeto", fin_projeto, ["custo_projeto_total", "pct_financiamento_fomento"])
        self._add_node("fin_total", fin_total, ["fin_obras", "fin_maq", "fin_giro_assoc", "fin_projeto"])
        self._add_node("w1", w1, ["fin_obras", "fin_projeto"])
        self._add_node("w2", w2, ["fin_obras", "fin_maq"])
        self._add_node("w3", w3, ["fin_maq", "fin_giro_assoc"])
        self._add_node("z3", z3, ["w1"])
        self._add_node("z4", z4, ["z3", "w2"])
        self._add_node("z5", z5, ["z4", "w3"])
        self._add_node("bonus_adimplencia_fator", fator_juros_bonus, ["aplicar_bonus_adimplencia"])
        self._add_node("taxa_juros_efetiva_aa", taxa_juros_efetiva_aa, ["taxa_juros_anual_pos_carencia", "bonus_adimplencia_fator"])
        self._add_node("tarifas_basa", tarifas_basa_total_rs, ["incluir_tarifas_basa", "fin_total", "taxa_analise_credito_pct", "taxa_avaliacao_garantias_pct", "valor_garantias_avaliadas_rs", "teto_taxa_avaliacao_garantias_rs"])
        self._add_node("juros_implantacao_ano1", juros_ano1, ["z3", "z4", "z5", "bonus_adimplencia_fator"])
        self._add_node("amortizacao_anual", amortizacao, ["fin_total", "fin_giro_assoc"])
        self._add_node("juros_financiamento_anual", juros_fin, ["fin_total", "juros_implantacao_ano1", "amortizacao_anual", "taxa_juros_efetiva_aa"])
        self._add_node("cronograma_mensal_divida", cronograma_mensal, ["fin_total", "amortizacao_anual", "taxa_juros_efetiva_aa", "bonus_adimplencia_fator"])

        # Seções 5.1 a 5.3 — Produção, custos diretos e indiretos
        self._add_node("qtd_produzida", qtd_produzida, ["capacidade_instalada_anual_kg", "curva_ocupacao_capacidade"])
        self._add_node("mp_kg", mp_kg, ["qtd_produzida", "coef_materia_prima_por_kg"])
        self._add_node("custo_mp", custo_mp, ["capacidade", "coef_mp", "preco_mp"])
        self._add_node("ms_kg", ms_kg, ["qtd_produzida", "coef_mat_secundario_por_kg"])
        self._add_node("custo_ms", custo_ms, ["ms_kg", "preco_mat_secundario_kg"])
        self._add_node("custo_emb", custo_emb, ["capacidade"])
        self._add_node("mod_anual", mod_anual, ["folha_direta_anual_rs"])
        self._add_node("enc_mod_anual", enc_mod_anual, ["folha_direta_anual_rs", "encargos_sociais_pct"])
        self._add_node("custos_diretos", custos_diretos, ["custo_mp", "custo_ms", "custo_emb", "mod_anual", "enc_mod_anual"])
        self._add_node("moi_anual", moi_anual, ["folha_indireta_anual_rs"])
        self._add_node("enc_moi_anual", enc_moi_anual, ["folha_indireta_anual_rs", "encargos_sociais_pct"])
        self._add_node("energia_kwh", energia_kwh, ["consumo_energia_cap_plena_kwh", "curva_ocupacao_capacidade"])
        self._add_node("custo_energia", custo_energia, ["energia_kwh", "tarifa_energia_kwh", "aliquota_icms_energia"])
        self._add_node("manutencao", manutencao, ["inv_fixo_total"])
        self._add_node("seguros", seguros, ["obras_civis_total_rs", "maquinas_equipamentos_total_rs"])
        self._add_node("depreciacao", depreciacao, (
            [
                "obras_civis", "maquinas", "moveis",
                "veiculo_total_rs", "instalacoes_total_rs", "montagem_engenharia_total_rs",
                "metodo_depreciacao", "mes_inicio_operacao", "turnos_trabalho_8h",
            ] + (["itens_investimento"] if inp.itens_investimento else [])
            if inp.metodo_depreciacao == "in1700_item"
            else [
                "obras_civis", "maquinas", "moveis",
                "veiculo_total_rs", "instalacoes_total_rs", "montagem_engenharia_total_rs",
            ]
        ))
        self._add_node("transporte", transporte)
        self._add_node("sub_indiretos", sub_indiretos, ["moi_anual", "enc_moi_anual", "custo_energia", "manutencao", "seguros", "depreciacao", "transporte"])
        self._add_node("outros_indiretos", outros_indiretos, ["sub_indiretos", "outros_indiretos_adicionais_anual_rs"])
        self._add_node("custos_indiretos", custos_indiretos, ["sub_indiretos", "outros_indiretos"])
        self._add_node("cpv_total", cpv_total, ["custos_diretos", "custos_indiretos"])

        # Seções 5.4 e 5.5 — ROB, tributos e DRE
        self._add_node("rec_principal", rec_principal, ["qtd_produzida", "preco_venda_principal_kg"])
        self._add_node("rec_subproduto", rec_subproduto, ["mp_kg", "qtd_produzida", "preco_venda_subproduto_kg"])
        self._add_node("rob", rob, ["rec_principal", "rec_subproduto"])
        self._add_node("icms_debito", icms_debito, ["rob", "aliquota_icms_vendas"])
        self._add_node("gastos_gerais_icms", gastos_gerais_icms, ["custo_mp", "custo_ms", "custo_emb", "custo_energia"])
        self._add_node("icms_credito_entradas", icms_credito_entradas, ["gastos_gerais_icms", "aliquota_icms_compras", "aliquota_icms_vendas"])
        # Convenção simplificada (default): CIAP é zero — nó constante, sem deps
        # de entrada; as deps refletem o cálculo efetivo de cada modo (L7).
        self._add_node("icms_credito_ciap", icms_credito_ciap, (
            ["inv_fixo_a_realizar", "capex_gera_credito_icms_pct", "aliquota_icms_compras"]
            if inp.icms_credito_detalhado else []
        ))
        self._add_node("icms_credito", icms_credito, ["icms_credito_entradas", "icms_credito_ciap"])
        self._add_node("icms_recolher", icms_recolher, ["icms_debito", "icms_credito"])
        self._add_node("saldo_credor_icms", saldo_credor_icms, ["icms_debito", "icms_credito"])
        self._add_node("pis_cofins", pis_cofins, ["rob", "aliquota_pis_cofins_vendas"])
        if transicao_ativa:
            self._add_node("iva_debito", iva_debito, ["rob", "cenario_aliquota_iva", "ncm_produto", "produto_cesta_basica"])
            self._add_node("iva_credito_entradas", iva_credito_entradas, ["gastos_gerais_icms", "iva_debito"])
            self._add_node("iva_credito_ativo", iva_credito_ativo, (
                ["inv_fixo_a_realizar", "capex_gera_credito_icms_pct", "iva_debito"]
                if inp.icms_credito_detalhado else ["iva_debito"]
            ))
            self._add_node("iva_liquido", iva_liquido, ["iva_debito", "iva_credito_entradas", "iva_credito_ativo"])
            self._add_node("iva_saldo_credor", iva_saldo_credor, ["iva_debito", "iva_credito_entradas", "iva_credito_ativo"])
            self._add_node("iva_credito_apropriar", iva_credito_apropriar, ["iva_debito", "iva_credito_entradas", "iva_credito_ativo"])
            self._add_node("icms_transicao_part", icms_part, ["icms_recolher", "ano_inicio_operacao"])
            self._add_node("pis_cofins_part", pis_part, ["pis_cofins", "ano_inicio_operacao"])
        # Linhagem das deduções reflete o regime efetivo: transição compõe as
        # parcelas ICMS/PIS (IVA por fora fica fora da DRE); simples deriva do
        # DAS sobre a ROB; iva_dual é a estimativa plena sobre a ROB.
        _ded_deps = (
            ["rob"]
            if simples_ativo
            else (
                ["icms_transicao_part", "pis_cofins_part"]
                if transicao_ativa
                else (
                    ["rob", "cenario_aliquota_iva", "aliquota_referencia_iva", "ncm_produto", "produto_cesta_basica"]
                    if inp.regime_consumo == "iva_dual"
                    else ["icms_recolher", "pis_cofins"]
                )
            )
        )
        self._add_node("deducoes_vendas", deducoes_vendas, _ded_deps)
        self._add_node("rol_receita_liquida", rol_receita_liquida, ["rob", "deducoes_vendas"])
        self._add_node("lucro_bruto", lucro_bruto, ["rol_receita_liquida", "cpv_total"])
        self._add_node("desp_comerciais", desp_comerciais, ["rob"])
        self._add_node("pro_labore_anual", pro_labore_anual, ["pro_labore_mensal_total_rs"])
        self._add_node("desp_adm", desp_adm, ["pro_labore_anual", "rob"])
        self._add_node("vendas_prazo", vendas_prazo, ["rob", "pct_vendas_a_prazo"])
        self._add_node("outras_desp_fin", outras_desp_fin, ["vendas_prazo"])
        self._add_node("desp_fin", desp_fin, ["juros_financiamento_anual", "outras_desp_fin"])
        self._add_node("desp_operacionais", desp_operacionais, ["desp_comerciais", "desp_adm", "desp_fin"])
        self._add_node("lucro_op_liquido", lucro_op_liquido, ["lucro_bruto", "desp_operacionais"])
        self._add_node("csll", csll, ["lucro_op_liquido"])
        self._add_node("llair", llair, ["lucro_op_liquido", "csll"])
        self._add_node("irpj", irpj, ["llair"])
        self._add_node("lucro_liquido", lucro_liquido, ["llair", "irpj"])

        # Seção 5.6 — Necessidades de capital de giro
        self._add_node("caixa_minimo", caixa_minimo, ["cpv_total", "desp_comerciais", "desp_adm", "depreciacao", "prazo_caixa_minimo_dias"])
        self._add_node("financ_vendas", financ_vendas, ["vendas_prazo", "prazo_medio_vendas_dias"])
        self._add_node("estoque_mp", estoque_mp, ["custo_mp", "prazo_estoque_mp_dias"])
        self._add_node("estoque_ms", estoque_ms, ["custo_ms", "custo_emb", "prazo_estoque_ms_dias"])
        self._add_node("estoque_pa", estoque_pa, ["cpv_total", "depreciacao", "prazo_estoque_pa_dias"])
        self._add_node("necessidades_giro", necessidades_giro, ["caixa_minimo", "financ_vendas", "estoque_mp", "estoque_ms", "estoque_pa"] + (["iva_credito_apropriar"] if (transicao_ativa and not simples_ativo) else []))
        self._add_node("cred_fornec", cred_fornec, ["custo_mp", "custo_ms", "custo_energia", "manutencao", "prazo_fornecedores_dias"])
        self._add_node("desc_duplicatas", desc_duplicatas, ["rob"])
        _giro_deps = (
            ["deducoes_vendas"]
            if (
                inp.regime_consumo in ("iva_dual", "iva_dual_transicao")
                or inp.regime_tributario == "simples_anexo_ii"
            )
            else ["icms_recolher"]
        )
        if transicao_ativa and not simples_ativo:
            _giro_deps.append("iva_liquido")
        self._add_node("impostos_giro", impostos_giro, _giro_deps)
        self._add_node("fco_giro_recurso", fco_giro_recurso, ["fin_giro_assoc"])
        self._add_node("recursos_giro", recursos_giro, ["cred_fornec", "desc_duplicatas", "impostos_giro", "fco_giro_recurso"])
        self._add_node("cap_giro_proprio", cap_giro_proprio, ["necessidades_giro", "recursos_giro"])
        self._add_node("var_cap_giro", var_cap_giro, ["cap_giro_proprio", "fco_giro_recurso"])
        self._add_node("inv_total_empreendimento", inv_total_empreendimento, ["inv_fixo_total", "var_cap_giro", "fin_giro_assoc", "custo_projeto_total"])

        # Seção 5.7 + V — Fluxo de caixa, PEO/PEF, VPL, TIR e Carta Consulta
        self._add_node(
            "auto_geracao_caixa",
            auto_geracao_caixa,
            ["lucro_liquido", "depreciacao", "irpj"] + (["csll"] if inp.csll_em_caixa else []),
        )
        self._add_node("usos_totais", usos_totais, ["inv_fixo_total", "necessidades_giro", "custo_projeto_total", "tarifas_basa"])
        self._add_node("rec_terceiros_giro", rec_terceiros_giro, ["recursos_giro", "fin_giro_assoc"])
        self._add_node("aporte_proprio_total", aporte_proprio_total, ["usos_totais", "fin_total", "rec_terceiros_giro"])
        self._add_node("recebimentos_fc", recebimentos_fc, ["auto_geracao_caixa", "fin_total", "fin_giro_assoc", "aporte_proprio_total"])
        self._add_node("ir_pago", ir_pago, ["irpj"])
        self._add_node("csll_pago", csll_pago, ["csll"])
        self._add_node("imposto_a_vencer", imposto_a_vencer, ["irpj", "csll"])
        self._add_node("pagamentos_fc", pagamentos_fc, ["inv_fixo_total", "custo_projeto_total", "tarifas_basa", "amortizacao_anual", "ir_pago", "csll_pago", "imposto_a_vencer", "var_cap_giro"])
        self._add_node("saldo_caixa", saldo_caixa, ["recebimentos_fc", "pagamentos_fc"])
        self._add_node("custos_fixos_anual", custos_fixos_anual, ["transporte", "mod_anual", "moi_anual", "enc_mod_anual", "enc_moi_anual", "manutencao", "seguros", "depreciacao"] + (["pro_labore_anual"] if pro_labore_fixo else []))
        self._add_node("custos_variaveis_anual", custos_variaveis_anual, ["deducoes_vendas", "custo_mp", "custo_ms", "custo_energia", "custo_emb", "desp_operacionais", "outros_indiretos"])
        self._add_node("margem_contribuicao", margem_contribuicao, ["rob", "custos_variaveis_anual"])
        self._add_node("peo_pct", peo_pct, ["custos_fixos_anual", "margem_contribuicao"])
        self._add_node("peo_rs", peo_rs, ["peo_pct", "rob"])
        self._add_node("pef_pct", pef_pct, ["custos_fixos_anual", "amortizacao_anual", "margem_contribuicao"])
        self._add_node("pef_rs", pef_rs, ["pef_pct", "rob"])
        self._add_node("tma_efetiva", tma, ["tma_desconto_anual", "metodo_tma"])
        self._add_node("fluxo_descontado", fluxo_descontado, ["saldo_caixa", "tma_efetiva"])
        self._add_node("vp_fluxos_descontados", vp_fluxos, ["fluxo_descontado"])
        self._add_node("vpl_liquido", vpl_liquido, ["vp_fluxos_descontados", "inv_total_empreendimento"])
        self._add_node("tir_periodo_6y", tir_periodo_6y, ["inv_total_empreendimento", "saldo_caixa"])
        self._add_node("payback_descontado_anos", payback_descontado_anos, ["fluxo_descontado", "inv_total_empreendimento"])
        self._add_node("tir_anual_6y", tir_anual_6y, ["tir_periodo_6y"])
        self._add_node("carta_consulta_total", inv_a_realizar + custo_projeto_total + fin_giro_assoc, ["inv_fixo_a_realizar", "custo_projeto_total", "fin_giro_assoc"])

        # Cálculo de EBITDA e Indicadores de Solvência Bancária (ICSD / DSCR)
        # GAP-05 (opt-in): Endividamento Prévio SCR (Quadro 12 colunas) + Restritivos.
        # Defaults vazios (dividas_existentes_scr=[], restritivos={}) produzem
        # servico_divida_previa = [0.0]*n_years e preservam o Golden Master bit a bit.
        endiv_scr = _endividamento_scr.avaliar_endividamento_scr(
            inp.dividas_existentes_scr,
            inp.restritivos,
            scr_data_base=inp.scr_data_base,
            autorizacao_scr_assinada=inp.autorizacao_scr_assinada,
            n_years=n_years,
            data_protocolo_ref=inp.data_documento or None,
            deduzir_divida_previa_cfads=inp.deduzir_divida_previa_cfads,
        )
        servico_divida_previa = endiv_scr["resumo"]["servico_anual_total_rs"]
        deducao_scr_ativa = bool(endiv_scr["deduzir_divida_previa_cfads"])

        # BL-04: cpv_total já inclui depreciacao, logo (lucro_bruto - desp_com - desp_adm)
        # corresponde ao EBIT/LAJIR, enquanto o EBITDA/LAJIDA real soma depreciacao de volta.
        # Mantemos a variável `ebitda` (e a chave legada `ebitda_lajida_rs`) como EBIT por
        # compatibilidade com os testes Golden Master e o corpus Strangler até aprovação de
        # produto para virada do default; expomos `ebit_lajir_rs` e `ebitda_lajida_real_rs`
        # explicitamente em `dre_detalhada`.
        ebit_lajir = [lucro_bruto[t] - (desp_comerciais[t] + desp_adm[t]) for t in range(n_years)]
        ebitda_real = [ebit_lajir[t] + depreciacao[t] for t in range(n_years)]
        ebitda = list(ebit_lajir)
        servico_divida = [amortizacao[t] + juros_fin[t] for t in range(n_years)]
        self._add_node("ebitda", ebitda, ["lucro_bruto", "desp_comerciais", "desp_adm"])
        self._add_node("servico_divida", servico_divida, ["amortizacao_anual", "juros_financiamento_anual"])
        icsd_list = []
        for t in range(n_years):
            if servico_divida[t] > 0.01:
                caixa_ebitda = (
                    (ebitda[t] - ir_pago[t] - servico_divida_previa[t])
                    if deducao_scr_ativa
                    else (ebitda[t] - ir_pago[t])
                )
                icsd_val = caixa_ebitda / servico_divida[t]
                icsd_list.append(mq(icsd_val, 2))
            else:
                icsd_list.append(None)

        icsd_validos = [x for x in icsd_list if x is not None]
        media_icsd = mq(sum(icsd_validos) / len(icsd_validos), 2) if icsd_validos else 0.0

        # --- Aprimoramentos científicos (M27, aditivos): CFADS, TIR FCFF/FCFE ---
        # CFADS (Cash Flow Available for Debt Service): padrão-ouro de DSCR em project
        # finance — inclui a variação de capital de giro (World Bank PPP Guide).
        # Em modo opt-in GAP-05 (quando dividas_existentes_scr é informado com
        # deduzir_divida_previa_cfads=True), o serviço da dívida prévia SCR é
        # deduzido do CFADS / CAPAG antes de aferir a folga para a nova operação.
        cfads_antes_scr = [ebitda[t] - ir_pago[t] - max(0.0, var_cap_giro[t]) for t in range(n_years)]
        cfads = (
            [cfads_antes_scr[t] - servico_divida_previa[t] for t in range(n_years)]
            if deducao_scr_ativa
            else list(cfads_antes_scr)
        )
        icsd_cfads_list = [
            mq(cfads[t] / servico_divida[t], 2) if servico_divida[t] > 0.01 else None
            for t in range(n_years)
        ]
        icsd_cfads_validos = [x for x in icsd_cfads_list if x is not None]
        media_icsd_cfads = mq(sum(icsd_cfads_validos) / len(icsd_cfads_validos), 2) if icsd_cfads_validos else 0.0

        icsd_capag_consolidado_list = (
            [
                mq(cfads_antes_scr[t] / (servico_divida[t] + servico_divida_previa[t]), 2)
                if (servico_divida[t] + servico_divida_previa[t]) > 0.01
                else None
                for t in range(n_years)
            ]
            if deducao_scr_ativa
            else []
        )

        # Política de crédito DSCR (M-aditivo): confronta a série ano a ano com o
        # piso exigido (default 1,30 — praxe FNO/BNDES). Usa a série ICSD-CFADS
        # (padrão-ouro project finance) quando disponível; senão a ICSD padrão.
        serie_dscr_politica = icsd_cfads_list if icsd_cfads_validos else icsd_list
        obs_dscr = [v for v in serie_dscr_politica if v is not None]
        dscr_minimo_observado = mq(min(obs_dscr), 2) if obs_dscr else 0.0
        anos_abaixo_do_piso = [
            t + 1 for t, v in enumerate(serie_dscr_politica)
            if v is not None and v < inp.dscr_minimo_politica
        ]
        politica_dscr = {
            "piso_dscr": inp.dscr_minimo_politica,
            "dscr_minimo_observado": dscr_minimo_observado,
            "anos_abaixo_do_piso": anos_abaixo_do_piso,
            "aprovado": bool(obs_dscr) and dscr_minimo_observado >= inp.dscr_minimo_politica,
        }
        # A média esconde o ano ruim: só há elogio quando todos os anos passam do piso.
        if media_icsd < inp.dscr_minimo_politica:
            status_aprovacao = "Em Análise de Risco pelo Comitê"
        elif politica_dscr["aprovado"]:
            status_aprovacao = (
                f"Alta Solvência (ICSD > {inp.dscr_minimo_politica:.2f}) — sinal positivo para a análise de crédito"
            )
        else:
            status_aprovacao = (
                ("No pior ano, o caixa não paga a dívida" if dscr_minimo_observado < 1.0
                 else "No pior ano, o caixa paga a dívida, mas sem a folga exigida")
                + f" (índice {dscr_minimo_observado:.2f}; mínimo {inp.dscr_minimo_politica:.2f}). "
                f"A média dos anos, de {media_icsd:.2f}, não muda isso"
            )

        # TIR do Projeto (FCFF, desalavancada) e TIR do Acionista (FCFE, alavancada) —
        # separação recomendada pela metodologia UNIDO COMFAR e pela prática de
        # avaliação bancária (a TIR do relatório legado é híbrida — vault doc 15, L5).
        # Sem a dívida: o lucro não paga juros, o imposto é o do regime sobre esse lucro e sai no
        # ano seguinte, com o do último ano no fechamento, como no fluxo do projeto. O giro do
        # 1º ano já está no investimento.
        lucro_sem_divida = [lucro_op_liquido[t] + juros_fin[t] for t in range(n_years)]
        csll_sd, _, irpj_sd = _impostos_do_lucro(lucro_sem_divida)
        fcff = [-inv_total_empreendimento] + [
            lucro_sem_divida[t] + depreciacao[t]
            - _imposto_em_caixa(irpj_sd, True)[t] - _imposto_em_caixa(csll_sd, inp.csll_em_caixa)[t]
            - (max(0.0, var_cap_giro[t]) if t > 0 else 0.0)
            for t in range(n_years)
        ]
        tir_projeto_fcff, _fcff_status, _fcff_raizes = self._irr_status(fcff)
        tir_acionista_fcfe = self._compute_irr([-aporte_proprio_total] + saldo_caixa) if aporte_proprio_total > 0.01 else None
        self._add_node("tir_projeto_fcff", tir_projeto_fcff, ["inv_total_empreendimento", "lucro_op_liquido", "juros_financiamento_anual", "depreciacao", "irpj", "csll", "var_cap_giro"])
        self._add_node("tir_acionista_fcfe", tir_acionista_fcfe, ["aporte_proprio_total", "saldo_caixa"])
        self._add_node("icsd_cfads", icsd_cfads_list, ["ebitda", "ir_pago", "var_cap_giro", "servico_divida"])
        # FILA-FLEUR-01: nó terminal consultivo da dinâmica de Fleuriet
        # mensal (NCG/CDG/ST, efeito tesoura, reconciliação ΔNCG→CFADS).
        self._add_node("fleuriet_mensal", fleuriet_mensal, [
            "necessidades_giro", "cred_fornec", "impostos_giro",
            "fin_total", "aporte_proprio_total", "inv_fixo_total",
            "custo_projeto_total", "tarifas_basa", "lucro_liquido",
            "depreciacao", "cronograma_mensal_divida", "var_cap_giro",
        ])

        # FILA-MENSAL-01 — Motor nativo em meses t=0..120 (camada
        # consultiva): serviço da dívida nativo com convenção de contagem
        # parametrizável (30/360, ACT/365, BUS/252), modo de juros na
        # carência PAY_INTEREST vs CAPITALIZE, fluxo de caixa mensal
        # espelhado da construção anual e reconciliação anual↔mensal.
        # Nenhum cálculo certificado é alterado (Golden Master intacto).
        cpv_variavel_ano = [
            custo_mp[t] + custo_ms[t] + custo_emb[t] + custo_energia[t] + outros_indiretos[t]
            for t in range(n_years)
        ]
        cpv_fixo_ano = [cpv_total[t] - cpv_variavel_ano[t] for t in range(n_years)]
        desp_adm_variavel_ano = [desp_adm[t] - pro_labore_anual for t in range(n_years)]
        ano_base_mensal = inp.ano_inicio_operacao or datas.hoje().year
        projecao_mensal = _engine_mensal.build_projecao_mensal(
            convencao=inp.convencao_contagem,
            modo_juros_carencia=inp.modo_juros_carencia,
            meses=inp.projecao_mensal_meses,
            curva_ocupacao_mensal=inp.curva_ocupacao_mensal or None,
            ano_base=ano_base_mensal,
            mes_base=int(inp.mes_inicio_operacao),
            desembolsos=desembolsos,
            fin_giro_assoc=fin_giro_assoc,
            taxa_juros_efetiva_aa=taxa_juros_efetiva_aa,
            fator_juros_bonus=fator_juros_bonus,
            curva_ocupacao_anual=list(inp.curva_ocupacao_capacidade),
            capacidade_anual_kg=inp.capacidade_instalada_anual_kg,
            rob=rob,
            deducoes_vendas=deducoes_vendas,
            cpv_variavel=cpv_variavel_ano,
            cpv_fixo=cpv_fixo_ano,
            desp_comerciais=desp_comerciais,
            desp_adm_variavel=desp_adm_variavel_ano,
            pro_labore_anual=pro_labore_anual,
            outras_desp_fin=outras_desp_fin,
            depreciacao_anual=depreciacao,
            csll_dre_anual=csll,
            ir_pago_anual=ir_pago,
            imposto_a_vencer=imposto_a_vencer[-1],
            csll_pago_anual=csll_pago,
            var_cap_giro_anual=var_cap_giro,
            necessidades_giro_anual=necessidades_giro,
            ebitda_anual=ebitda,
            juros_anual=juros_fin,
            amortizacao_anual=amortizacao,
            saldo_caixa_anual=saldo_caixa,
            inv_fixo_total=inv_fixo_total,
            inv_total_empreendimento=inv_total_empreendimento,
            custo_projeto_total=custo_projeto_total,
            tarifas_total=tarifas_basa_total_rs,
            aporte_proprio_total=aporte_proprio_total,
            tma_aa=tma,
            vpl_anual=vpl_liquido,
            tir_anual=tir_periodo_6y,
            csll_em_caixa=inp.csll_em_caixa,
        )
        self._add_node("projecao_mensal", projecao_mensal, [
            "rob", "deducoes_vendas", "cpv_total", "ebitda",
            "juros_financiamento_anual", "amortizacao_anual",
            "cronograma_mensal_divida", "var_cap_giro", "necessidades_giro",
            "saldo_caixa", "depreciacao", "ir_pago", "csll_pago",
            "vpl_liquido", "tir_periodo_6y", "tma_efetiva",
            "fin_total", "aporte_proprio_total", "inv_fixo_total",
            "custo_projeto_total", "tarifas_basa",
            "convencao_contagem", "modo_juros_carencia",
            "projecao_mensal_meses", "curva_ocupacao_mensal",
        ])

        _bp_irpj, _bp_csll = regimes.bases_do_presumido(inp.setor)
        # Análise comparativa de regimes tributários — consultiva; exibe as três
        # alternativas estatutárias lado a lado com o regime efetivo selecionado.
        ir_legado_ref = [
            (max(0.0, lucro_op_liquido[t]) * 0.0909) + (
                (lucro_op_liquido[t] * 0.9091) * 0.30
                if (lucro_op_liquido[t] * 0.9091) > 179_999.99
                else max(0.0, lucro_op_liquido[t] * 0.9091) * 0.25
            )
            for t in range(n_years)
        ]
        ir_lucro_real = [
            (max(0.0, lol) * 0.15 + max(0.0, lol - 240_000.0) * 0.10) + max(0.0, lol) * 0.09
            for lol in lucro_op_liquido
        ]
        # Lucro Presumido (indústria): presunção 8% (IRPJ) e 12% (CSLL) sobre a receita
        ir_lucro_presumido = [
            (r * _bp_irpj * 0.15 + max(0.0, r * _bp_irpj - 240_000.0) * 0.10) + (r * _bp_csll * 0.09)
            for r in rob
        ]
        analise_regime_tributario = {
            "regime_efetivo_selecionado": inp.regime_tributario,
            "regime_consumo_efetivo": inp.regime_consumo,
            "nota_metodologica": (
                "Comparativo consultivo (ano-base = Ano 1 plena capacidade projetada). "
                "O regime efetivo do fluxo de caixa segue o parâmetro regime_tributario "
                "('legado' reproduz a planilha auditada; demais aplicam o estatutário)."
            ),
            "carga_ir_csll_referencia_legado_rs": [mq(x, 2) for x in ir_legado_ref],
            "irpj_csll_lucro_real_rs": [mq(x, 2) for x in ir_lucro_real],
            "irpj_csll_lucro_presumido_rs": [mq(x, 2) for x in ir_lucro_presumido],
            "irpj_csll_efetivo_rs": [mq(csll[t] + irpj[t], 2) for t in range(n_years)],
            "simples_anexo_ii_aliquota_efetiva_pct": [mq(x * 100, 2) for x in simples_efetiva],
            "das_simples_anexo_ii_rs": [mq(x, 2) for x in das_simples],
            # Memória de apuração do ICMS (L7 — vault doc 15). No default
            # ("simplificado_legado") reproduz a convenção da planilha: crédito
            # de entradas à alíquota de vendas, sem CIAP e sem saldo credor.
            # Com icms_credito_detalhado=True ("detalhado_l7"): crédito de
            # entradas à aliquota_icms_compras + CIAP (1/48 avos/mês do ativo
            # imobilizado, anos 1-4) + piso zero com saldo_credor_rs.
            "icms_detalhado": {
                "convencao": "detalhado_l7" if inp.icms_credito_detalhado else "simplificado_legado",
                "aliquota_icms_vendas": inp.aliquota_icms_vendas,
                "aliquota_icms_operacao_efetiva": aliquota_icms_operacao,
                "fonte_aliquota_icms": fonte_aliquota_icms,
                "aliquota_icms_compras_efetiva": aliquota_compras_icms,
                "ciap_base_ativo_imobilizado_rs": mq(ciap_base, 2),
                "ciap_credito_mensal_rs": mq(ciap_credito_mensal, 2),
                "debito_vendas_rs": [mq(x, 2) for x in icms_debito],
                "credito_entradas_rs": [mq(x, 2) for x in icms_credito_entradas],
                "credito_ciap_rs": [mq(x, 2) for x in icms_credito_ciap],
                "recolher_rs": [mq(x, 2) for x in icms_recolher],
                "saldo_credor_rs": [mq(x, 2) for x in saldo_credor_icms],
            },
            "observacao": (
                "No Lucro Presumido, PIS/COFINS são cumulativos (3,65%) sem crédito; "
                "no Simples Anexo II o DAS unifica IRPJ, CSLL, PIS, COFINS, IPI, ICMS e CPP "
                "(aproximação: o DAS inteiro é tratado como dedução de vendas). "
                "EPP pode optar pelo Simples até R$ 4,8 mi de receita (LC 123/2006)."
            ),
        }

        # ICMS Substituição Tributária (ICMS-ST — LC nº 87/1996, art. 6º;
        # camada OPT-IN consultiva): a empresa que vende mercadoria sujeita a
        # ST para outro UF recolhe, por conta do Estado de destino, o ICMS
        # presumido da cadeia subsequente. base_st (PVPA) = receita
        # interestadual × (1 + MVA ajustada); ST a recolher = base_st ×
        # alíquota interna do destino − ICMS próprio da operação (receita
        # interestadual × alíquota interestadual). BLOCO CONSULTIVO: não
        # alimenta deducoes_vendas, DRE nem fluxo de caixa neste milestone —
        # decisão de baseline pendente.
        icms_st: Optional[Dict[str, Any]] = None
        if inp.aplicar_icms_st:
            pct_inter = min(1.0, max(0.0, inp.pct_vendas_interestaduais))
            aliq_interna_destino = (
                inp.aliquota_icms_interna_destino
                if inp.aliquota_icms_interna_destino is not None
                else inp.aliquota_icms_vendas
            )
            mva_utilizada = (
                inp.mva_ajustada_pct if inp.mva_ajustada_pct is not None else 0.40
            )
            rob_interestadual = [r * pct_inter for r in rob]
            base_st = [r * (1.0 + mva_utilizada) for r in rob_interestadual]
            icms_proprio_inter = [
                r * inp.aliquota_icms_interestadual for r in rob_interestadual
            ]
            icms_st_devido = [b * aliq_interna_destino for b in base_st]
            # Piso zero: o ICMS-ST retido nunca devolve crédito ao contribuinte
            # neste modelo simplificado (excedente não é restituível em caixa).
            icms_st_a_recolher = [
                max(0.0, icms_st_devido[t] - icms_proprio_inter[t])
                for t in range(n_years)
            ]
            if pct_inter <= 0.0:
                obs_st = (
                    "Sem vendas interestaduais (pct_vendas_interestaduais = 0): ICMS-ST "
                    "não se aplica — a substituição tributária só incide sobre "
                    "operações destinadas a outro UF. Bloco consultivo, sem efeito "
                    "em deduções de vendas, DRE ou fluxo de caixa."
                )
            else:
                obs_st = (
                    "Bloco consultivo: o ICMS-ST é apurado à parte e NÃO entra em "
                    "deduções de vendas, DRE ou fluxo de caixa neste milestone "
                    "(integrá-lo ao regime efetivo exige decisão de baseline própria). "
                    f"MVA ajustada utilizada = {mva_utilizada * 100:.0f}%"
                    + (
                        " (padrão documental de 40% — informe mva_ajustada_pct com a "
                        "MVA original do convênio/protocolo ajustada pela razão das "
                        "alíquotas para operações interestaduais)."
                        if inp.mva_ajustada_pct is None
                        else " (informada pelo usuário)."
                    )
                )
            icms_st = {
                "cnae_principal": inp.cnae_principal,
                "pct_vendas_interestaduais": pct_inter,
                "aliquota_icms_interna_destino_efetiva": aliq_interna_destino,
                "aliquota_icms_interestadual": inp.aliquota_icms_interestadual,
                "mva_utilizada": mva_utilizada,
                "aplicavel": pct_inter > 0.0,
                "rob_interestadual_rs": [mq(x, 2) for x in rob_interestadual],
                "base_st_rs": [mq(x, 2) for x in base_st],
                "icms_proprio_interestadual_rs": [mq(x, 2) for x in icms_proprio_inter],
                "icms_st_devido_rs": [mq(x, 2) for x in icms_st_devido],
                "icms_st_a_recolher_rs": [mq(x, 2) for x in icms_st_a_recolher],
                "observacao": obs_st,
            }
            self._add_node("icms_st_rob_interestadual", rob_interestadual, ["rob", "pct_vendas_interestaduais"])
            self._add_node("icms_st_base_st", base_st, ["icms_st_rob_interestadual", "mva_ajustada_pct"])
            self._add_node("icms_st_proprio_interestadual", icms_proprio_inter, ["icms_st_rob_interestadual", "aliquota_icms_interestadual"])
            self._add_node("icms_st_devido", icms_st_devido, ["icms_st_base_st", "aliquota_icms_interna_destino"])
            self._add_node("icms_st_a_recolher", icms_st_a_recolher, ["icms_st_devido", "icms_st_proprio_interestadual"])

        # Reforma Tributária do Consumo (EC 132/2023 + LC 214/2025) — bloco consultivo
        cronograma_rt = [
            {"periodo": "2026", "cbs": "0,9% (ano-teste, compensa PIS/Cofins)", "ibs": "0,1% estadual", "icms_iss": "integral"},
            {"periodo": "2027-2028", "cbs": "alíquota de referência (PIS/Cofins extintos; IPI→0)", "ibs": "0,05% est. + 0,05% mun.", "icms_iss": "integral"},
            {"periodo": "2029-2032", "cbs": "alíquota de referência", "ibs": "cresce na razão inversa", "icms_iss": "reduz a 9/10→6/10"},
            {"periodo": "2033", "cbs": "alíquota plena", "ibs": "alíquota plena", "icms_iss": "extintos"},
        ]
        carga_consumo_atual_pct = mq(
            (sum(deducoes_vendas) / sum(rob) * 100.0) if sum(rob) > 0 else 0.0, 2
        )
        # F07: revalidação da premissa da referência (data + alerta vencido).
        revalidacao_iva = rtc_tables.revalidacao_referencia_iva()
        carga_iva_dual_bruta_pct = mq(aliq_iva_dual * 100, 2)
        reforma_tributaria_consumo = {
            "base_legal": "EC nº 132/2023 (ADCT arts. 125–133) e LC nº 214/2025 (IBS, CBS, Imposto Seletivo), alterada pela LC nº 227/2026 (CGIBS)",
            "fonte_oficial": "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm",
            "fontes_primarias": [
                {"nome": "EC 132/2023 (ADCT arts. 125-133)", "url": "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm", "orgao": "Planalto"},
                {"nome": "LC 214/2025 — IBS, CBS, IS; Cesta Básica arts. 125-126 + Anexo I", "url": "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm", "orgao": "Planalto"},
                {"nome": "LC 227/2026 — CGIBS; altera a LC 214", "url": "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm", "orgao": "Planalto"},
                {"nome": "Nota Técnica SERT/MF — alíquotas de referência 26,5%", "url": "https://www.gov.br/fazenda/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria/regulamentacao-da-reforma-tributaria/lei-geral-do-ibs-da-cbs-e-do-imposto-seletivo/notas/nota-tecnica-aliquotas_2024-07-01_sertmf-1.pdf", "orgao": "Ministério da Fazenda"},
                {"nome": "Cronograma oficial de transição", "url": "https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria-do-consumo/entenda", "orgao": "Receita Federal"},
            ],
            "registro_legislativo_senado": {
                "pec_45_2019_materia_codigo": 158930,
                "plp_68_2024_materia_codigo": 164914,
                "api_dados_abertos": "https://legis.senado.leg.br/dadosabertos/materia/{codigo}.json",
                "veto": "VET 7/2025 (apreciado em 17/06/2025): vetos não afetaram a cesta básica nem a alíquota de referência",
            },
            "aliquota_referencia_status": {
                "trava_legal_pct": 26.5,
                "aliquota_oficial_fixada": revalidacao_iva["referencia_oficial_fixada"],
                "cenario_aliquota_iva": inp.cenario_aliquota_iva,
                "aliquota_referencia_cenario_pct": mq(ref_iva_cenario * 100, 2),
                "fonte_aliquota_referencia": fonte_ref_iva_cenario,
                "revalidar_apos": revalidacao_iva["revalidar_apos"],
                "alerta_vencido": revalidacao_iva["alerta_vencido"],
                "alerta_revalidacao": revalidacao_iva["alerta"],
                "estimativas_recentes_pct": "~27,9–28,1 (estimativa; TCU calculou CBS de referência 11,3% em out/2026; resolução do Senado prevista até 15/12/2026)",
                "cenario_alto_sugerido_pct": 28.0,
                "detalhe_cbs_2027_2028": "CBS de transição = alíquota de referência menos 0,1 p.p. (art. 347 LC 214/2025)",
            },
            "cronograma_transicao": cronograma_rt,
            "produto_cesta_basica_nacional": cesta_basica,
            # F08: heurística por nome nunca é apresentada como confirmada.
            "produto_cesta_basica_confirmado": cesta_confirmado,
            "produto_cesta_basica_fonte": cesta_fonte,
            "classificacao_ncm": ncm_classif,
            "regra_cesta_basica": (
                (
                    "Heurística pelo nome do produto (NÃO confirmado por NCM nem por input explícito): "
                    if cesta_fonte.startswith("heuristica") else ""
                )
                + (
                    "NCM ambíguo no snapshot (mais de um cClassTrib candidato): nenhuma redução aplicada até o enquadramento ser resolvido. "
                    if cesta_fonte == "ncm_ambiguo_sem_reducao"
                    else (
                        "Anexo I da LC 214/2025: alíquota zero de IBS e CBS para a cesta básica nacional. "
                        if cesta_basica else
                        "Fora do Anexo I: alíquota de referência do IVA dual, salvo redução setorial (ex.: Anexo VII: −60%)."
                    )
                )
            ),
            "carga_consumo_atual_pct_rob": carga_consumo_atual_pct,
            # F06: carga BRUTA do cenário pleno sobre a ROB (cenário +
            # red_fator do NCM), sem créditos — não é o IVA líquido.
            "carga_iva_dual_estimada_pct": carga_iva_dual_bruta_pct,
            "carga_iva_dual_bruta_pct": carga_iva_dual_bruta_pct,
            "carga_iva_dual_tipo": "bruta_sem_creditos",
            "carga_iva_dual_nota": (
                "Carga bruta do IVA dual (cenário pleno) sobre a ROB, já com a "
                "redução do NCM quando inequívoca, mas SEM créditos de entradas/"
                "ativo — não é o IVA líquido a recolher (apuração por fora só "
                "no modo iva_dual_transicao)."
            ),
            "impacto_estimado_na_deducao_pct": (
                mq(carga_consumo_atual_pct - carga_iva_dual_bruta_pct, 2)
            ),
            "nao_cumulatividade_plena": (
                "O IVA dual permite crédito amplo (bens, serviços e ativo imobilizado) e devolução "
                "de créditos acumulados — favorece indústria exportadora e de alimentos."
            ),
            "imposto_seletivo": "Não incide sobre alimentos básicos; incide sobre fumo, bebidas, veículos e minérios (art. 409 LC 214/2025).",
            # TRIB-6 / fatia F3 (plano RTC §7-F3): nota metodológica do
            # Simples Nacional — estritamente consultiva, nenhum nó
            # numérico criado ou alterado (golden master e paridade dual
            # preservados).
            "nota_metodologica_simples": {
                "aliquota_efetiva_interna_rbt12": (
                    "Cobre integralmente o desembolso tributário do mutuário no regime "
                    "simples_anexo_ii: _simples_efetiva aplica a fórmula oficial do "
                    "Anexo II da LC 123/2006 — alíquota efetiva = (RBT12 × alíquota "
                    "nominal − parcela a deduzir) / RBT12, com a ROB anual como proxy "
                    "da RBT12 — e o DAS unificado resultante entra como dedução de "
                    "vendas e alimenta o imposto de giro: é o driver de caixa correto "
                    "para a viabilidade bancária."
                ),
                "split_ibs_cbs_no_das": (
                    "Não computado pela plataforma: a repartição de IBS/CBS 'por dentro' "
                    "do DAS na transição é responsabilidade exclusiva do PGDAS-D, com "
                    "consulta autenticada via Receita Integra prevista para a Release 16 "
                    "(R16) da calculadora RTC do Simples Nacional — ainda não entregue. "
                    "Veredito da auditoria (plano RTC §4.2): não integrar a calculadora "
                    "RF do Simples nesta fase; os percentuais IBS/CBS pré-carregados "
                    "cobrem apenas a 1ª faixa do Anexo."
                ),
                "relevancia_bancaria": (
                    "O split interessa ao adquirente (crédito de IBS/CBS na NF-e), não "
                    "ao desembolso do mutuário — impacto nulo na viabilidade (lacuna G5, "
                    "prioridade baixa). Reavaliar quando o PGDAS-D/Receita Integra (R16) "
                    "estiver disponível."
                ),
            },
            # TRIB-5 / fatia F2 (plano RTC §7-F2 — opt-in): série anual do
            # blend de transição. Só emitida quando
            # regime_consumo="iva_dual_transicao" — ausente no baseline.
            **(
                {
                    "transicao_iva_dual": {
                        "ativa": True,
                        "ano_inicio_operacao": ano_inicio,
                        "municipio_uf": f"{inp.municipio}/{inp.uf}",
                        "codigo_ibge_municipio": codigo_ibge_resolvido,
                        "codigo_ibge_fonte": (
                            "input_codigo_ibge_municipio"
                            if inp.codigo_ibge_municipio is not None
                            else "snapshot_rfb_municipio"
                        ),
                        "cenario_aliquota_iva": inp.cenario_aliquota_iva,
                        "aliquota_referencia_efetiva": mq(ref_iva_efetiva, 4),
                        "fonte_aliquota_referencia": fonte_ref_iva,
                        "revalidar_apos": revalidacao_iva["revalidar_apos"],
                        "alerta_vencido": revalidacao_iva["alerta_vencido"],
                        "alerta_revalidacao": revalidacao_iva["alerta"],
                        "split_referencia_premissa": {
                            "cbs": mq(split_iva_ref["cbs"], 4),
                            "ibs_uf": mq(split_iva_ref["ibs_uf"], 4),
                            "ibs_mun": mq(split_iva_ref["ibs_mun"], 4),
                            "pct_cbs_sobre_iva_ref": inp.pct_cbs_sobre_iva_ref,
                            "pct_ibs_mun_sobre_ibs": inp.pct_ibs_mun_sobre_ibs,
                            "nota": "Premissa modeladora (NT SERT/MF ~CBS 8,8–9% de 26,5%; TCU CBS 11,3%) — o split oficial aguarda a fixação da referência.",
                        },
                        "aliquota_icms_operacao": {
                            "aliquota": mq(aliquota_icms_operacao, 4),
                            "fonte": fonte_aliquota_icms,
                            "tabela": rtc_tables.ICMS_UF_MODAL_FONTE,
                        },
                        "classificacao_ncm": ncm_classif,
                        "contabilizacao_iva": "por_fora_ot_cfc_1_2026",
                        "nota_por_fora_ot_cfc": (
                            "OT CFC nº 1/2026: IBS/CBS são cobrados POR FORA — o débito é "
                            "repassado ao adquirente sobre a ROB (passivo a recolher) e não "
                            "reduz a receita líquida; os créditos de entradas/ativo são "
                            "ativos recuperáveis fora do custo de estoque/imobilizado e "
                            "acumulam na conta separada iva_credito_apropriar (imobiliza "
                            "capital de giro até compensar débitos). As deduções da DRE "
                            "trazem apenas ICMS×fator da fase + PIS/COFINS×fator. Premissa: "
                            "preço de venda é líquido de IVA (IVA repassado ao adquirente)."
                        ),
                        "creditos_iva_espelham_icms": (
                            "detalhado_l7 — entradas + espelho CIAP (conservador; o IVA permite apropriação integral do ativo); excedente acumula na conta de créditos a apropriar"
                            if inp.icms_credito_detalhado
                            else "simplificado — entradas à alíquota efetiva; excedente acumula na conta de créditos a apropriar"
                        ),
                        "nota_ano_teste_2026": "CBS 0,9% + IBS 0,1% integralmente compensáveis com PIS/COFINS e ICMS devidos — efeito líquido nulo na dedução.",
                        "nota_simples": (
                            "Com regime_tributario='simples_anexo_ii' o DAS unificado substitui toda a composição — a série abaixo é apenas consultiva."
                            if inp.regime_tributario == "simples_anexo_ii" else None
                        ),
                        "serie_anual": serie_transicao,
                    }
                }
                if deducoes_transicao is not None else {}
            ),
            # TRIB-3 (fatia F4 do plano RTC): lastro oficial do Fisco —
            # calculadoras RTC publicadas pela Portaria Cotec nº 342/2026 com
            # os códigos de verificação (SHA-512/SHA-1) transcritos do DOU,
            # mais o NCM do produto quando informado. Estritamente consultivo.
            "rtc_fonte": _rtc_fonte.build_rtc_fonte(inp.ncm_produto),
        }

        cronograma_divida = []
        for t in range(n_years):
            s_ini = fin_total if t == 0 else saldo_devedor[t - 1]
            cronograma_divida.append({
                "ano": t + 1,
                "saldo_devedor_inicial_rs": mq(s_ini, 2),
                "amortizacao_principal_rs": mq(amortizacao[t], 2),
                "juros_fno_rs": mq(juros_fin[t], 2),
                "servico_total_divida_rs": mq(amortizacao[t] + juros_fin[t], 2),
                "saldo_devedor_final_rs": mq(saldo_devedor[t], 2),
            })

        dre_detalhada = {
            "anos": list(range(1, n_years + 1)),
            "receita_bruta_rs": [mq(x, 2) for x in rob],
            "deducoes_tributarias_rs": [mq(x, 2) for x in deducoes_vendas],
            "receita_liquida_rs": [mq(x, 2) for x in rol_receita_liquida],
            "custo_produtos_vendidos_rs": [mq(x, 2) for x in cpv_total],
            "lucro_bruto_rs": [mq(x, 2) for x in lucro_bruto],
            "despesas_operacionais_rs": [mq(x, 2) for x in desp_operacionais],
            "lucro_operacional_liquido_rs": [mq(x, 2) for x in lucro_op_liquido],
            "ebit_lajir_rs": [mq(x, 2) for x in ebit_lajir],
            "ebitda_lajida_rs": [mq(x, 2) for x in ebitda],
            "ebitda_lajida_real_rs": [mq(x, 2) for x in ebitda_real],
            "depreciacao_fiscal_rs": [mq(x, 2) for x in depreciacao],
            "juros_financiamento_fno_rs": [mq(x, 2) for x in juros_fin],
            "csll_rs": [mq(x, 2) for x in csll],
            "irpj_rs": [mq(x, 2) for x in irpj],
            "lucro_liquido_rs": [mq(x, 2) for x in lucro_liquido],
        }

        fluxo_caixa_detalhado = {
            "anos": list(range(1, n_years + 1)),
            # Memória de cálculo linha a linha (seção 5.7.1 do documento legado):
            # recebimentos A1-A6 e pagamentos B1-B4 desagregados.
            "lucro_liquido_fc_rs": [mq(x, 2) for x in lucro_liquido],
            "depreciacao_fc_rs": [mq(x, 2) for x in depreciacao],
            "irpj_provisionado_fc_rs": [mq(x, 2) for x in irpj],
            "geracao_operacional_caixa_rs": [mq(x, 2) for x in auto_geracao_caixa],
            "financiamento_fixo_fc_rs": [
                mq(fin_total - fin_giro_assoc, 2) if t == 0 else 0.0
                for t in range(n_years)
            ],
            "var_cap_giro_liberacao_fc_rs": [
                mq(max(0.0, -var_cap_giro[t]), 2) for t in range(n_years)
            ],
            "aporte_proprio_fc_rs": [
                mq(aporte_proprio_total, 2) if t == 0 else 0.0
                for t in range(n_years)
            ],
            "recebimentos_totais_fc_rs": [mq(x, 2) for x in recebimentos_fc],
            "aquisicao_ativo_fixo_fc_rs": [
                mq(inv_fixo_total + custo_projeto_total, 2) if t == 0 else 0.0
                for t in range(n_years)
            ],
            "tarifas_basa_fc_rs": [
                mq(tarifas_basa_total_rs, 2) if t == 0 else 0.0
                for t in range(n_years)
            ],
            "amortizacao_fc_rs": [mq(x, 2) for x in amortizacao],
            "var_cap_giro_aplicacao_fc_rs": [
                mq(max(0.0, var_cap_giro[t]), 2) for t in range(n_years)
            ],
            "pagamentos_totais_fc_rs": [mq(x, 2) for x in pagamentos_fc],
            "ir_pago_rs": [mq(x, 2) for x in ir_pago],
            "csll_pago_rs": [mq(x, 2) for x in csll_pago],
            "imposto_a_vencer_rs": [mq(x, 2) for x in imposto_a_vencer],
            "saldo_caixa_liquido_anual_rs": [mq(x, 2) for x in saldo_caixa],
            "saldo_caixa_acumulado_rs": [
                mq(sum(saldo_caixa[: t + 1]), 2) for t in range(n_years)
            ],
        }

        # Análise vertical e margem de contribuição (quadro 1 da seção de
        # análise econômico-financeira do documento legado): cada bloco de
        # custos como percentual da receita e a MC que alimenta PEO/PEF.
        analise_vertical = {
            "anos": list(range(1, n_years + 1)),
            "rob_rs": [mq(x, 2) for x in rob],
            "custos_variaveis_rs": [mq(x, 2) for x in custos_variaveis_anual],
            "custos_variaveis_pct_rob": [
                mq(custos_variaveis_anual[t] / rob[t] * 100.0, 2) if rob[t] > 0 else 0.0
                for t in range(n_years)
            ],
            "custos_fixos_rs": [mq(x, 2) for x in custos_fixos_anual],
            "custos_fixos_pct_rob": [
                mq(custos_fixos_anual[t] / rob[t] * 100.0, 2) if rob[t] > 0 else 0.0
                for t in range(n_years)
            ],
            "margem_contribuicao_rs": [mq(x, 2) for x in margem_contribuicao],
            "margem_contribuicao_pct_rob": [
                mq(margem_contribuicao[t] / rob[t] * 100.0, 2) if rob[t] > 0 else 0.0
                for t in range(n_years)
            ],
            "lucro_operacional_rs": [mq(x, 2) for x in lucro_op_liquido],
            "lucro_operacional_pct_rob": [
                mq(lucro_op_liquido[t] / rob[t] * 100.0, 2) if rob[t] > 0 else 0.0
                for t in range(n_years)
            ],
        }

        # Margens médias sobre a ROB — anos sem receita (rob == 0, ex.: ramp-up
        # atrasado em cenário de estresse) são excluídos da média para evitar
        # divisão por zero; no caso base (rob > 0 em todos os anos) o resultado
        # é idêntico à média aritmética simples dos n_years.
        margens_ebitda = [ebitda[t] / rob[t] for t in range(n_years) if rob[t] > 0]
        margens_liquidas = [lucro_liquido[t] / rob[t] for t in range(n_years) if rob[t] > 0]
        solvencia_bancaria = {
            "icsd_ano_a_ano": icsd_list,
            "media_icsd": media_icsd,
            "cfads_rs": [mq(x, 2) for x in cfads],
            "icsd_cfads_ano_a_ano": icsd_cfads_list,
            "media_icsd_cfads": media_icsd_cfads,
            "politica": politica_dscr,
            "parecer_solvencia_comite": status_aprovacao,
            "margem_ebitda_media_pct": mq(sum(margens_ebitda) / len(margens_ebitda) * 100.0, 1) if margens_ebitda else 0.0,
            "margem_liquida_media_pct": mq(sum(margens_liquidas) / len(margens_liquidas) * 100.0, 1) if margens_liquidas else 0.0,
            "invariante_usos_fontes_residuo_rs": mq(abs(usos_totais - (fin_total + rec_terceiros_giro + aporte_proprio_total)), 4),
            **(
                {
                    "deducao_scr_ativa": True,
                    "cfads_antes_scr_rs": [mq(x, 2) for x in cfads_antes_scr],
                    "servico_divida_previa_scr_rs": [mq(x, 2) for x in servico_divida_previa],
                    "icsd_capag_consolidado_ano_a_ano": icsd_capag_consolidado_list,
                }
                if deducao_scr_ativa
                else {}
            ),
        }

        trilha_auditoria = [
            "Passo 1: Validação dos 22 nós-raiz MVPS cadastrais e orçamentários (Zero alucinação)",
            "Passo 2: Enquadramento automático na Lei nº 7.827/1989 e Programação Financeira FNO 2026 (Banco da Amazônia)",
            "Passo 3: Auditoria algorítmica de 1.193 fórmulas e correção das 7 anomalias históricas da planilha legada",
            "Passo 4: Simulação tributária completa: ICMS (PROSPERAR/PROINDÚSTRIA), PIS/COFINS e Depreciação Fiscal (IN RFB 1.700/2017)",
            "Passo 5: Resolução topológica do Fluxo de Caixa Livre e Amortização da Dívida SAC/Price",
            "Passo 6: Convergência numérica da Taxa Interna de Retorno (TIR via método de Brent — brentq, resíduo < 10⁻⁷)",
            "Passo 7: Certificação da Invariante Contábil Fundamental (Total de Usos == Total de Fontes, R$ 0,00 de resíduo)",
            "Passo 8: Análise consultiva — regimes tributários (Simples/LP/LR), Reforma Tributária EC 132/2023 + LC 214/2025, TIR FCFF/FCFE e DSCR sobre CFADS",
        ]

        # AUD-MET-13 — alertas e descrição pt-BR dos casos degenerados de
        # TIR/payback (consumidos pela UI, Carta Consulta, XLSX e narrativa IA).
        def _fmt_pct_br(v: Optional[float]) -> str:
            return f"{v:.2f}".replace(".", ",") + "%" if v is not None else "—"

        alertas_viabilidade: List[str] = []
        if tir_status == "indefinida":
            alertas_viabilidade.append(
                "TIR indefinida: o fluxo de caixa não admite taxa que zere o VPL "
                "(sem inversão de sinal ou sem raiz real em r > -1). Indicador "
                "suprimido — não reportar como 0%."
            )
            descr_tir = "TIR indefinida (fluxo de caixa sem taxa de retorno determinável)"
        elif tir_status == "multiplas_raizes":
            raizes_txt = " e ".join(
                f"{r_ * 100.0:.2f}".replace(".", ",") + "%" for r_ in raizes_tir
            )
            tirm_txt = _fmt_pct_br(tir_modificada_6y * 100.0 if tir_modificada_6y is not None else None)
            alertas_viabilidade.append(
                f"{irr_solvers.MULTIPLE_IRR_WARNING} — TIR ambígua: o fluxo de "
                f"caixa não convencional admite {len(raizes_tir)} taxas internas "
                f"de retorno ({raizes_txt} a.a.) — múltiplas raízes (Hazen, 2003). "
                f"Métrica bancária canônica: TIRM {tirm_txt} a.a. (taxa de "
                "financiamento e reinvestimento = TMA); a decisão deve se "
                "basear no VPL."
            )
            descr_tir = (
                f"TIR ambígua (raízes em {raizes_txt} a.a. — Hazen, 2003; "
                f"TIRM {tirm_txt} a.a.)"
            )
        else:
            descr_tir = f"TIR de {_fmt_pct_br(tir_periodo_6y * 100.0)} ao ano"
        if payback_status == "nao_recupera":
            alertas_viabilidade.append(
                f"Payback descontado não alcançado: o investimento não é recuperado "
                f"dentro do horizonte de {n_years} anos projetado."
            )
            descr_payback = f"payback descontado não alcançado no horizonte de {n_years} anos"
        else:
            descr_payback = (
                f"payback descontado de "
                f"{f'{payback_descontado_anos:.2f}'.replace('.', ',')} anos"
            )
        tir_payback_descricao = f"{descr_tir} e {descr_payback}"

        # FILA-FLEUR-01: o alerta de efeito tesoura entra no canal canônico
        # de alertas consumido por UI, Carta Consulta e XLSX. Só é emitido
        # em cenários com ST < 0 e ΔNCG > ΔCDG — o baseline certificado da
        # planilha não dispara (lista vazia → Golden Master intacto).
        alertas_viabilidade.extend(fleuriet_mensal["alertas"])
        giro_fno = fno2026.giro_do_resultado({
            "capital_giro_detalhado": {"fco_capital_giro_associado_rs": [mq(fin_giro_assoc, 2)]},
            "usos_e_fontes": {"financiamento_fomento_rs": mq(fin_total, 2)}}, inp)
        if giro_fno and giro_fno["acima_do_teto"]:
            alertas_viabilidade.append(giro_fno["alerta"])

        # Cenários de estresse determinísticos (M-aditivo): recalcula o DAG
        # completo com choques pontuais de receita, CAPEX, insumo e ramp-up.
        # Sub-avaliações rodam com include_stress=False (sem recursão).
        analise_estresse: Dict[str, Any] = {}
        if include_stress:
            # Base = inputs efetivos já resolvidos (orçamento discriminado M30
            # consolidado nos totais agregados, sem re-derivação na sub-instância).
            base_cenario = dataclasses.replace(inp, itens_investimento=[], quadro_pessoal=[])
            cenarios = {
                "receita_-10pct": dataclasses.replace(
                    base_cenario, preco_venda_principal_kg=base_cenario.preco_venda_principal_kg * 0.90
                ),
                "capex_+15pct": dataclasses.replace(
                    base_cenario,
                    maquinas_equipamentos_total_rs=base_cenario.maquinas_equipamentos_total_rs * 1.15,
                    obras_civis_total_rs=base_cenario.obras_civis_total_rs * 1.15,
                    moveis_utensilios_total_rs=base_cenario.moveis_utensilios_total_rs * 1.15,
                ),
                "mp_+10pct": dataclasses.replace(
                    base_cenario, preco_materia_prima_kg=base_cenario.preco_materia_prima_kg * 1.10
                ),
                # Ramp-up atrasado um ano: prepend de ocupação zero e corte do
                # último ano (deslocamento da curva em +1 ano).
                "rampup_atrasado": dataclasses.replace(
                    base_cenario,
                    curva_ocupacao_capacidade=[0.0] + list(base_cenario.curva_ocupacao_capacidade)[:-1],
                ),
            }
            for nome_cenario, inp_cenario in cenarios.items():
                try:
                    ind_cenario = FinancialViabilityDAG(inp_cenario).evaluate(
                        include_stress=False
                    )["indicadores_viabilidade"]
                    analise_estresse[nome_cenario] = {
                        "vpl_liquido_rs": ind_cenario["vpl_liquido_12aa_rs"],
                        "tir_pct": ind_cenario["tir_interna_6_anos_pct"],
                        "payback_descontado_anos": ind_cenario["payback_descontado_anos"],
                        "viavel": ind_cenario["vpl_liquido_12aa_rs"] > 0,
                    }
                except Exception:
                    analise_estresse[nome_cenario] = "erro"

        out = {
            "resumo_investimento": {
                "inv_fixo_total_rs": mq(inv_fixo_total, 2),
                "inv_total_empreendimento_rs": mq(inv_total_empreendimento, 2),
                "financiamento_fomento_rs": mq(fin_total, 2),
                "carta_consulta_total_rs": mq(inv_a_realizar + custo_projeto_total + fin_giro_assoc, 2),
            },
            "projecao_anual": {
                "rob_rs": [mq(x, 2) for x in rob],
                "cpv_rs": [mq(x, 2) for x in cpv_total],
                "lucro_liquido_rs": [mq(x, 2) for x in lucro_liquido],
                "saldo_caixa_livre_rs": [mq(x, 2) for x in saldo_caixa],
                "peo_rs": [mq(x, 2) for x in peo_rs],
                "pef_rs": [mq(x, 2) for x in pef_rs],
                "necessidade_giro_rs": [mq(x, 2) for x in necessidades_giro],
            },
            "dre_detalhada": dre_detalhada,
            "fluxo_caixa_detalhado": fluxo_caixa_detalhado,
            "analise_vertical": analise_vertical,
            "cronograma_divida": cronograma_divida,
            "cronograma_mensal_divida": cronograma_mensal,
            "solvencia_bancaria": solvencia_bancaria,
            "embalagem_detalhada": {
                "saco_vacuo_30kg_rs": [mq((0.70 * q / 30.0) * 0.98, 2) for q in qtd_produzida],
                "saco_1kg_rs": [mq((0.30 * q) * 0.12, 2) for q in qtd_produzida],
                "caixa_papelao_rs": [mq((q / 30.0) * 1.50, 2) for q in qtd_produzida],
                "custo_total_rs": [mq(x, 2) for x in custo_emb],
            },
            "capa_documento": {
                "programa_fomento": inp.programa_fomento,
                # O padrão é a capital; sem local escolhido, vale o município do projeto.
                "local_documento": (
                    f"{inp.municipio}/{inp.uf}" if inp.local_documento == "Palmas/TO" else inp.local_documento
                ),
                "data_documento": inp.data_documento,
                "garantias_oferecidas": list(inp.garantias_oferecidas),
            },
            "detalhamento_capex": {
                "itens": list(inp.itens_investimento),
                "categorias_pre_operacionais_rs": {
                    "veiculo": inp.veiculo_total_rs,
                    "instalacoes": inp.instalacoes_total_rs,
                    "montagem_engenharia": inp.montagem_engenharia_total_rs,
                    "ensaios_operacionais": inp.ensaios_operacionais_total_rs,
                    "treinamento": inp.treinamento_total_rs,
                },
            },
            "detalhamento_pessoal": {
                "itens": list(inp.quadro_pessoal),
                "folha_direta_anual_rs": inp.folha_direta_anual_rs,
                "folha_indireta_anual_rs": inp.folha_indireta_anual_rs,
            },
            "capital_giro_detalhado": {
                "caixa_minimo_rs": [mq(x, 2) for x in caixa_minimo],
                "financiamento_vendas_rs": [mq(x, 2) for x in financ_vendas],
                "estoque_materia_prima_rs": [mq(x, 2) for x in estoque_mp],
                "estoque_material_secundario_rs": [mq(x, 2) for x in estoque_ms],
                "estoque_produto_acabado_rs": [mq(x, 2) for x in estoque_pa],
                "credito_fornecedores_rs": [mq(x, 2) for x in cred_fornec],
                "desconto_duplicatas_rs": [mq(x, 2) for x in desc_duplicatas],
                "impostos_a_recolher_rs": [mq(x, 2) for x in impostos_giro],
                # F09: no Simples, zero aqui (série consultiva fica na transição).
                "iva_credito_apropriar_rs": [mq(x, 2) for x in credito_iva_no_giro],
                "fco_capital_giro_associado_rs": [mq(x, 2) for x in fco_giro_recurso],
                "capital_giro_proprio_rs": [mq(x, 2) for x in cap_giro_proprio],
            },
            # FILA-FLEUR-01 (aditivo): série mensal NCG/CDG/ST de Fleuriet,
            # resumo anual, alerta de efeito tesoura e reconciliação
            # ΔNCG → CFADS (var_cap_giro).
            "fleuriet_mensal": fleuriet_mensal,
            # FILA-MENSAL-01 (aditivo): projeção nativa em meses t=0..120 —
            # cronograma da dívida com convenção de contagem e modo de
            # carência parametrizáveis, série operacional/caixa mensal,
            # KPIs mensais e reconciliação anual↔mensal auditável.
            "projecao_mensal": projecao_mensal,
            "analise_regime_tributario": analise_regime_tributario,
            "reforma_tributaria_consumo": reforma_tributaria_consumo,
            # Bloco aditivo ICMS-ST (opt-in consultivo): só existe no resultado
            # quando aplicar_icms_st=True — o default não emite a chave e
            # preserva o contrato de saída certificado.
            **({"icms_st": icms_st} if icms_st is not None else {}),
            # FILA-DEPR-01 (opt-in): memória de cálculo da depreciação por
            # item/classe na tabela Anexo III IN RFB 1.700/2017 — só existe
            # quando metodo_depreciacao="in1700_item".
            **({"depreciacao_in1700": depreciacao_in1700_detalhe}
               if depreciacao_in1700_detalhe is not None else {}),
            "analise_estresse": analise_estresse,
            "trilha_auditoria": trilha_auditoria,
            "indicadores_viabilidade": {
                "vp_fluxos_descontados_rs": mq(vp_fluxos, 2),
                "vpl_liquido_12aa_rs": retorno["vpl_liquido_12aa_rs"],
                "tir_interna_6_anos_pct": retorno["tir_interna_6_anos_pct"],
                "tir_status": tir_status,
                "tir_raizes_pct": [mq(r_ * 100.0, 2) for r_ in raizes_tir],
                "tir_modificada_6_anos_pct": mq(tir_modificada_6y * 100.0, 2) if tir_modificada_6y is not None else None,
                "irr_warnings": [irr_solvers.MULTIPLE_IRR_WARNING] if tir_status == "multiplas_raizes" else [],
                "tir_projeto_fcff_pct": mq(tir_projeto_fcff * 100.0, 2) if tir_projeto_fcff is not None else None,
                "tir_acionista_fcfe_pct": mq(tir_acionista_fcfe * 100.0, 2) if tir_acionista_fcfe is not None else None,
                "tir_por_horizonte": tir_por_horizonte,
                "payback_descontado_anos": retorno["payback_descontado_anos"],
                "payback_descontado_meses": mq(payback_descontado_anos * 12.0, 1) if payback_descontado_anos is not None else None,
                "payback_status": payback_status,
                "alertas_viabilidade": alertas_viabilidade,
                "tir_payback_descricao": tir_payback_descricao,
                "peo_equivalente_kg_mes": peo_kg_mes,
                "pef_equivalente_kg_mes": pef_kg_mes,
            },
            "usos_e_fontes": {
                "usos_total_rs": mq(usos_totais, 2),
                "financiamento_fomento_rs": mq(fin_total, 2),
                "recursos_terceiros_giro_rs": mq(rec_terceiros_giro, 2),
                "recursos_proprios_rs": mq(aporte_proprio_total, 2),
                "fontes_total_rs": mq(fin_total + rec_terceiros_giro + aporte_proprio_total, 2),
                # FILA-FNO26-01: tarifas BASA parametrizadas (uso de capital
                # com recursos próprios; zeros quando o toggle está desligado).
                "tarifa_analise_credito_rs": mq(tarifas_basa["tarifa_analise_credito_rs"], 2),
                "tarifa_avaliacao_garantias_rs": mq(tarifas_basa["tarifa_avaliacao_garantias_rs"], 2),
                "tarifas_basa_total_rs": mq(tarifas_basa_total_rs, 2),
            },
            "usos_fontes_split_realizado": {
                "usos_realizado_rs": mq(inp.terreno_realizado_rs, 2),
                "usos_a_realizar_rs": mq(usos_totais - inp.terreno_realizado_rs, 2),
                "fontes_realizado_rs": mq(inp.terreno_realizado_rs, 2),
                "fontes_a_realizar_rs": mq(fin_total + rec_terceiros_giro + aporte_proprio_total - inp.terreno_realizado_rs, 2),
            },
            "enquadramento_e_financiadores": fno2026.linhas_com_teto_oficial(legal.match_financing_lines(
                uf=inp.uf,
                setor=inp.setor,
                possui_inovacao_pdi=inp.possui_inovacao_pdi,
                rob_ano1=rob[0],
                rob_grupo_economico_rs=inp.rob_grupo_economico_rs,
                empresas_grupo_economico=_participantes_societario.merge_grupo_economico(
                    inp.grupo_economico,
                    inp.empresas_grupo_economico,
                ),
                atividade_rural_rabap=inp.atividade_rural_rabap,
                atividade_rural_redutor_50=inp.atividade_rural_redutor_50,
                outras_receitas_rurais_rs=inp.outras_receitas_rurais_rs,
                finalidade_projeto_rural=inp.finalidade_projeto_rural,
                rba_ultimo_exercicio_rs=inp.rba_ultimo_exercicio_rs,
                tipo_entidade_rural=inp.tipo_entidade_rural,
                condominos_rba_rs=inp.condominos_rba_rs,
                quadro_associados_portes=inp.quadro_associados_portes,
            ), inp),
            "auditoria_grafo": {
                "modo_corrigido": inp.corrigir_bugs_planilha_legada,
                "regime_tributario_efetivo": inp.regime_tributario,
                "regime_consumo_efetivo": inp.regime_consumo,
                "metodo_tma": inp.metodo_tma,
                "tma_efetiva_aa": mq(tma, 4),
                # Convenções vigentes da auditoria científica (vault doc 15, L2/L3/L7)
                "csll_em_caixa": inp.csll_em_caixa,
                "pro_labore_classificacao": inp.pro_labore_classificacao,
                "icms_credito_detalhado": inp.icms_credito_detalhado,
                "aliquota_icms_compras_efetiva": mq(aliquota_compras_icms, 4),
                # TRIB-5 / F2 (opt-in): convenções do modo de transição do
                # IVA dual — alíquota de ICMS derivada da UF e blend por
                # ano civil. Inativo: fonte registrada é o input manual.
                "iva_transicao_ativa": transicao_ativa,
                "iva_por_fora_ot_cfc": transicao_ativa,
                "aliquota_icms_operacao_efetiva": mq(aliquota_icms_operacao, 4),
                "fonte_aliquota_icms": fonte_aliquota_icms,
                "ano_inicio_operacao": ano_inicio,
                "codigo_ibge_municipio": codigo_ibge_resolvido,
                # ICMS-ST (opt-in): quando ativo, o bloco "icms_st" é estritamente
                # consultivo — não alimenta deduções de vendas, DRE ou caixa.
                "icms_st_consultivo": inp.aplicar_icms_st,
                # FILA-DEPR-01: método de depreciação efetivo e tabela normativa.
                "depreciacao_metodo": inp.metodo_depreciacao,
                "depreciacao_tabela": (
                    _depreciacao_in1700.DEPRECIACAO_TABELA_VERSAO
                    if inp.metodo_depreciacao == "in1700_item"
                    else "agregada_legada_taxas_fixas"
                ),
                # FILA-FNO26-01: cenário FNO 2026 efetivo (toggles e taxa aplicada).
                "bonus_adimplencia_ativo": inp.aplicar_bonus_adimplencia,
                "taxa_juros_efetiva_aa": mq(taxa_juros_efetiva_aa, 6),
                "tarifas_basa_ativas": inp.incluir_tarifas_basa,
                # FILA-FLEUR-01: camada derivada de dinâmica mensal NCG/ST —
                # sempre calculada, estritamente consultiva.
                "fleuriet_mensal_ativo": True,
                "fleuriet_efeito_tesoura_detectado": fleuriet_mensal["efeito_tesoura"]["detectado"],
                # FILA-MENSAL-01: motor nativo em meses — convenções vigentes
                # da projeção mensal (camada consultiva aditiva).
                "projecao_mensal_ativo": True,
                "motor_mensal_convencao_contagem": inp.convencao_contagem,
                "motor_mensal_modo_carencia": inp.modo_juros_carencia,
                "motor_mensal_horizonte_meses": projecao_mensal["meses"],
                "motor_mensal_reconciliado": projecao_mensal["reconciliacao"]["reconciliado"],
                # FILA-RULES-01: ruleset versionado rules/fno — vigência e
                # integridade dos atos oficiais (reporte; fail-closed em
                # load_rules/parametro).
                "regras_fno": rules_fno.regras_status(),
                "icms_st_nota": (
                    "ICMS-ST ativado como camada consultiva aditiva: apurado no "
                    "bloco 'icms_st' sem efeito em deduções de vendas, DRE ou "
                    "fluxo de caixa (baseline inalterado)."
                    if inp.aplicar_icms_st
                    else "ICMS-ST desativado (opt-in)."
                ),
                "custo_capital": {
                    "custo_equity_anual": inp.custo_equity_anual,
                    "custo_divida_pos_imposto_aa": mq(custo_divida_pos_imposto, 4),
                    "peso_equity": mq(w_equity, 4),
                    "peso_divida": mq(w_divida, 4),
                },
                "nos_calculados": len(self.nodes),
                "arestas_ativas": len(self.edges),
            },
        }
        # FILA-FNO26-01 (aditivo/opt-in): cenário Programação Financeira FNO
        # 2026 — Bônus de Adimplência (Lei nº 10.177/2001) e tarifas BASA
        # parametrizadas, com memória de cálculo e fonte normativa.
        out["fno_2026"] = {
            "bonus_adimplencia": fno2026.bloco_bonus_adimplencia(
                taxa_nominal_aa=inp.taxa_juros_anual_pos_carencia,
                aplicado=inp.aplicar_bonus_adimplencia,
                economia_juros_total_rs=economia_juros_total_rs,
            ),
            "tarifas_basa": fno2026.bloco_tarifas_basa(
                incluidas=inp.incluir_tarifas_basa,
                taxa_analise_pct=inp.taxa_analise_credito_pct,
                taxa_avaliacao_pct=inp.taxa_avaliacao_garantias_pct,
                valor_garantias_rs=inp.valor_garantias_avaliadas_rs,
                teto_avaliacao_rs=inp.teto_taxa_avaliacao_garantias_rs,
                tarifas=tarifas_basa,
            ),
        }
        # GAP-05 (aditivo/opt-in): Quadro SCR 12 colunas e restritivos na data do protocolo.
        out["endividamento_scr"] = endiv_scr
        # GAP-02 (aditivo/consultivo): Check_up BASA com as 12 travas oficiais e
        # comprometimento da disponibilidade bruta (≤ 70% FNO / ≤ 80% PRONAF).
        # Não altera nenhum cálculo do Golden Master (piso_dscr=1,30 preservado).
        checkup = _checkup_basa.build_checkup_basa(out, inp)
        solvencia_bancaria["comprometimento_disponibilidade_bruta_pct"] = checkup["comprometimento_maximo_pct"]
        solvencia_bancaria["comprometimento_basa_teto_pct"] = checkup["teto_comprometimento_pct"]
        solvencia_bancaria["dscr_minimo_basa_equivalente"] = checkup["dscr_minimo_basa_equivalente"]
        solvencia_bancaria["comprometimento_basa_veredito"] = (
            checkup["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]["veredito"]
        )
        # AUD-MET-17: dois padrões de DSCR convivem e ficam explícitos — o piso
        # da política interna (dscr_minimo_politica, default 1,30) e a trava
        # oficial do Check_up BASA (comprometimento ≤ 70% FNO ≡ DSCR ≥ 1,43×;
        # ≤ 80% PRONAF ≡ 1,25×). 'aprovado' passa a ser o sinal consolidado:
        # só é True quando os DOIS padrões aprovam (nunca 'aprovado' com
        # comprometimento 'Insatisfatório' no Check_up oficial).
        trava_comp = checkup["travas_por_codigo"]["comprometimento_disponibilidade_bruta"]
        politica_dscr["aprovado_politica_interna"] = bool(politica_dscr["aprovado"])
        politica_dscr["aprovado_checkup_basa"] = trava_comp["status"] == "OK"
        politica_dscr["piso_dscr_basa_equivalente"] = checkup["dscr_minimo_basa_equivalente"]
        politica_dscr["aprovado"] = (
            politica_dscr["aprovado_politica_interna"]
            and politica_dscr["aprovado_checkup_basa"]
        )
        # O parecer exibido na UI não pode sugerir que a política interna
        # aprovada equivale a aprovação oficial: quando os dois padrões
        # divergem, o texto nomeia cada veredito separadamente.
        if politica_dscr["aprovado_politica_interna"] and not politica_dscr["aprovado_checkup_basa"]:
            solvencia_bancaria["parecer_solvencia_comite"] = (
                f"Política interna atendida (piso ICSD {politica_dscr['piso_dscr']:.2f}x), "
                f"mas Check_up BASA {trava_comp['veredito']}: comprometimento "
                f"{checkup['comprometimento_maximo_pct']}% > teto {checkup['teto_comprometimento_pct']}%"
            )
        elif not politica_dscr["aprovado_politica_interna"] and politica_dscr["aprovado_checkup_basa"]:
            solvencia_bancaria["parecer_solvencia_comite"] = (
                f"Check_up BASA OK (comprometimento {checkup['comprometimento_maximo_pct']}% "
                f"≤ teto {checkup['teto_comprometimento_pct']}%), porém abaixo do piso da "
                f"política interna (ICSD {politica_dscr['piso_dscr']:.2f}x) — Em Análise de Risco pelo Comitê"
            )
        out["checkup_basa"] = checkup
        # GAP-06 (aditivo/opt-in): Multi-participantes, árvore societária,
        # capital social, outorga conjugal, Carta de Anuência e FIP_CONTROPER.
        out["estrutura_societaria"] = _participantes_societario.avaliar_estrutura_societaria(inp, out)
        # AUD-MET-14: valida a aciclicidade (Kahn) das arestas declaradas antes
        # de devolver — o resultado nunca sai com uma linhagem cíclica.
        self.assert_dag()
        return out

    def build_graph_payload(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Monta o payload {"nodes": [...], "edges": [...]} derivado de
        self.nodes/self.edges para persistência em graph_nodes/graph_edges.

        - INPUT_ROOT: todo nome de dep referenciado nas arestas que não é nó
          calculado, mais todos os campos do MVPS (com valores reais).
        - INTERMEDIATE: nó calculado que alimenta outros nós.
        - TERMINAL_KPI: nó calculado sem dependentes no conjunto de arestas.
        - LEGAL_RULE: nós de enquadramento legal derivados do resultado.
        """
        self.assert_dag()  # AUD-MET-14: ciclo no grafo nunca vira payload persistido
        inp = self.inp
        field_names = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}
        dep_names = {dep for dep, _ in self.edges}
        input_root_names = {d for d in dep_names if d not in self.nodes} | field_names

        enquadramento = ((result or {}).get("enquadramento_e_financiadores") or {})
        legal_nodes = {
            "enquadramento_porte": enquadramento.get("enquadramento_societario_tributario"),
            "enquadramento_fundo": enquadramento.get("fundo_constitucional_competente"),
            "enquadramento_banco": enquadramento.get("instituicao_gestora_regional"),
        }
        legal_deps = {
            "enquadramento_porte": ["rob"],
            "enquadramento_fundo": ["uf"],
            "enquadramento_banco": ["uf"],
        }

        # Arestas: mapeia deps abreviadas para nomes canônicos, remove auto-loops,
        # deduplica e mantém apenas arestas cujos extremos existem como nós.
        node_names = set(self.nodes) | input_root_names | set(legal_nodes)
        edge_set = set()
        for dep, target in self.edges:
            src = GRAPH_DEP_ALIASES.get(dep, dep)
            dst = GRAPH_DEP_ALIASES.get(target, target)
            if src == dst or src not in node_names or dst not in node_names:
                continue
            edge_set.add((src, dst))
        for lname, ldeps in legal_deps.items():
            for dep in ldeps:
                src = GRAPH_DEP_ALIASES.get(dep, dep)
                if src != lname and src in node_names:
                    edge_set.add((src, lname))
        edge_list = sorted(edge_set)

        dependents = {src for src, _ in edge_list}

        nodes = []
        for name, value in self.nodes.items():
            node_type = "INTERMEDIATE" if name in dependents else "TERMINAL_KPI"
            nodes.append({
                "node_key": name,
                "node_type": node_type,
                # FILA-CYTO-01: bloco contábil para compound nodes no Cytoscape.
                "block": graph_node_block(name),
                "formula_expr": GRAPH_FORMULA_LABELS.get(name),
                "node_value": {"value": value},
            })
        for name in sorted(input_root_names):
            if name in self.nodes or name in legal_nodes:
                continue
            value = getattr(inp, name) if name in field_names else None
            nodes.append({
                "node_key": name,
                "node_type": "INPUT_ROOT",
                "block": graph_node_block(name),
                "formula_expr": None,
                "node_value": {"value": value},
            })
        for name in sorted(legal_nodes):
            nodes.append({
                "node_key": name,
                "node_type": "LEGAL_RULE",
                "block": graph_node_block(name),
                "formula_expr": GRAPH_FORMULA_LABELS.get(name),
                "node_value": {"value": legal_nodes[name]},
            })
        edges = [
            {"source_node_key": src, "target_node_key": dst, "edge_relation": "FEEDS_INTO"}
            for src, dst in edge_list
        ]
        # Blocos efetivamente usados, na ordem do catálogo — o frontend cria um
        # compound parent por bloco no modo "Agrupar por Bloco".
        used_blocks = {n["block"] for n in nodes}
        blocks = [
            {"id": bid, "titulo": titulo}
            for bid, titulo in GRAPH_BLOCKS.items()
            if bid in used_blocks
        ]
        return {"nodes": nodes, "edges": edges, "blocks": blocks}

    @staticmethod
    def _irr_roots(
        cf: List[float],
        tol: float = irr_solvers.DEFAULT_XTOL,
        max_iter: int = 200,
        lo: float = -0.9999,
        hi: float = 50.0,
        step: float = 0.001,
    ) -> List[float]:
        """Todas as raízes reais de VPL(r) = 0 no domínio econômico r > -1.

        FILA-TIR-01: delega ao solver canônico ``src/irr_solvers.irr_roots``
        (método de Brent — ``scipy.optimize.brentq`` — substituindo o
        Newton-Raphson; ``max_iter`` permanece na assinatura por
        compatibilidade e não é mais usado).
        """
        return irr_solvers.irr_roots(cf, lo=lo, hi=hi, step=step, xtol=tol)

    @staticmethod
    def _irr_status(
        cf: List[float], tol: float = irr_solvers.DEFAULT_XTOL, max_iter: int = 200
    ) -> Tuple[Optional[float], str, List[float]]:
        """TIR + rótulo de diagnóstico.

        Retorna ``(tir, status, raizes)`` com ``status`` em
        ``{"ok", "indefinida", "multiplas_raizes"}``: ``tir`` é ``None``
        quando a taxa não existe (fluxo sem inversão de sinal ou sem raiz
        real em r > -1) ou é ambígua (múltiplas raízes — Hazen, 2003).
        """
        raizes = FinancialViabilityDAG._irr_roots(cf, tol=tol, max_iter=max_iter)
        if len(raizes) == 1:
            return raizes[0], "ok", raizes
        if not raizes:
            return None, "indefinida", raizes
        return None, "multiplas_raizes", raizes

    @staticmethod
    def _compute_irr(cf: List[float], tol: float = irr_solvers.DEFAULT_XTOL, max_iter: int = 200) -> Optional[float]:
        """TIR dos fluxos; ``None`` quando indefinida ou ambígua (ver _irr_status)."""
        tir, _status, _raizes = FinancialViabilityDAG._irr_status(cf, tol=tol, max_iter=max_iter)
        return tir

    _SENSIBILIDADE_PARAM_CATALOG = {
        "preco_venda_principal_kg": "Preço de Venda do Produto Principal (R$/kg)",
        "preco_materia_prima_kg": "Preço da Matéria-Prima Principal (R$/kg)",
        "capacidade_instalada_anual_kg": "Capacidade Instalada Anual (kg)",
        "taxa_juros_anual_pos_carencia": "Taxa de Juros do Fomento (% a.a.)",
        "maquinas_equipamentos_total_rs": "Investimento em Máquinas e Equipamentos (R$)",
        "obras_civis_total_rs": "Investimento em Obras Civis (R$)",
    }

    def _eval_vpl_tir_payback(self, overrides: Dict[str, Any]) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        """Avalia o DAG com ``overrides`` de inputs; ``None``s em cenário
        matematicamente inviável (não contamina índices nem o Tornado)."""
        try:
            res = FinancialViabilityDAG(dataclasses.replace(self.inp, **overrides)).evaluate(
                include_stress=False, somente_retorno=True
            )
            ind = res["indicadores_viabilidade"]
            return (
                ind["vpl_liquido_12aa_rs"],
                ind["tir_interna_6_anos_pct"],
                ind["payback_descontado_anos"],
            )
        except Exception:
            return (None, None, None)

    def sensitivity_analysis(
        self,
        variations: Optional[List[float]] = None,
        parameters: Optional[List[str]] = None,
        sobol_n: Optional[int] = None,
        seed: Optional[int] = 42,
    ) -> Dict[str, Any]:
        """Análise de sensibilidade global por índices de Sobol (FILA-QMC-01).

        Substitui a varredura OAT (*one-at-a-time*, Milestone M13) pelo design
        de Saltelli sobre ``scipy.stats.qmc.Sobol(scramble=True)``: cada
        parâmetro é amostrado uniformemente na faixa ``[1+v_min, 1+v_max]``
        multiplicativa sobre o valor-base, e o ranking do Tornado passa a ser
        ordenado pela **amplitude condicional** (média do VPL por faixa da
        grade de variações) junto dos índices ``S1`` (primeira ordem,
        Saltelli 2002) e ``ST`` (ordem total, Jansen 1999) com IC 95% por
        bootstrap — os mesmos estimadores do ``SALib.analyze.sobol``.

        ``variations`` define a grade de faixas e os limites do sampling;
        ``sobol_n`` é o tamanho-base desejado do design (coagido a ``2**m``,
        default 128 → ``128×(d+2)`` avaliações: A, B e um A_B^(i) por
        parâmetro). ``seed``: None → 42, inteiro ≥ 0 (F11). Sem scipy, cai
        para a varredura OAT legada (``metodo.amostrador`` registra o modo).
        """
        seed = _qmc.validar_seed(seed)
        if variations is None:
            variations = [-0.20, -0.10, 0.0, 0.10, 0.20]

        base_result = self.evaluate()
        base_vpl = base_result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
        base_tir = base_result["indicadores_viabilidade"]["tir_interna_6_anos_pct"]
        base_payback = base_result["indicadores_viabilidade"]["payback_descontado_anos"]
        base_out = {
            "vpl_rs": mq(base_vpl, 2),
            "tir_pct": mq(base_tir, 2) if base_tir is not None else None,
            "payback_anos": mq(base_payback, 2) if base_payback is not None else None,
        }

        param_catalog = self._SENSIBILIDADE_PARAM_CATALOG
        target_params = [p for p in (parameters or list(param_catalog.keys())) if p in param_catalog]

        if not _qmc.scipy_disponivel():
            return self._sensitivity_analysis_oat(base_out, variations, target_params, param_catalog, seed=seed)

        v_min = min(variations)
        v_max = max(variations)
        if v_max <= v_min:
            v_min, v_max = -abs(v_min or -0.20), abs(v_max or 0.20)
        n_base = _qmc.proxima_potencia_2(sobol_n or 128)
        n_base = min(8192, max(8, n_base))
        m = int(math.log2(n_base))
        d = len(target_params)

        base_vals = [float(getattr(self.inp, p)) for p in target_params]
        lo_vals = [bv * (1.0 + v_min) for bv in base_vals]
        hi_vals = [bv * (1.0 + v_max) for bv in base_vals]

        def _linha_para_inputs(u_row: List[float]) -> Dict[str, Any]:
            return {
                p: max(0.0, lo + u * (hi - lo))
                for p, lo, hi, u in zip(target_params, lo_vals, hi_vals, u_row)
            }

        a_m, b_m = _qmc.saltelli_design(d, m, seed=seed)

        # Avaliações: A (N), B (N) e A_B^(i) para cada parâmetro (N×d).
        f_a: List[Tuple[Optional[float], Optional[float], Optional[float]]] = [
            self._eval_vpl_tir_payback(_linha_para_inputs(row)) for row in a_m
        ]
        f_b: List[Tuple[Optional[float], Optional[float], Optional[float]]] = [
            self._eval_vpl_tir_payback(_linha_para_inputs(row)) for row in b_m
        ]
        f_ab: List[List[Tuple[Optional[float], Optional[float], Optional[float]]]] = []
        for i in range(d):
            f_ab.append([
                self._eval_vpl_tir_payback(
                    _linha_para_inputs(_qmc.ab_i(a_m[r], b_m[r], i))
                )
                for r in range(n_base)
            ])

        fa_vpl = [t[0] for t in f_a]
        fb_vpl = [t[0] for t in f_b]
        posicoes, bordas = _sobol.bordas_para_variacoes(variations)
        vs_sorted = sorted(set(variations))

        tornado_data = []
        for i, param in enumerate(target_params):
            fab_i_vpl = [t[0] for t in f_ab[i]]
            s1 = _sobol.s1_primeira_ordem(fa_vpl, fb_vpl, fab_i_vpl)
            st = _sobol.st_ordem_total(fa_vpl, fb_vpl, fab_i_vpl)
            s1_ic = _sobol.ic95_bootstrap(_sobol.s1_primeira_ordem, fa_vpl, fb_vpl, fab_i_vpl, seed=seed)
            st_ic = _sobol.ic95_bootstrap(_sobol.st_ordem_total, fa_vpl, fb_vpl, fab_i_vpl, seed=seed)

            # Nuvem de pontos do parâmetro i: coluna i de A, de B e (na
            # posição B) de A_B^(i) — médias condicionais por faixa da grade.
            xs_i = [row[i] for row in a_m] + [row[i] for row in b_m] + [b_m[r][i] for r in range(n_base)]
            ys_vpl = fa_vpl + fb_vpl + fab_i_vpl
            ys_tir = [t[1] for t in f_a] + [t[1] for t in f_b] + [t[1] for t in f_ab[i]]
            ys_pay = [t[2] for t in f_a] + [t[2] for t in f_b] + [t[2] for t in f_ab[i]]
            cond_vpl = _sobol.medias_condicionais(xs_i, ys_vpl, bordas)
            cond_tir = _sobol.medias_condicionais(xs_i, ys_tir, bordas)
            cond_pay = _sobol.medias_condicionais(xs_i, ys_pay, bordas)

            base_val = base_vals[i]
            curve = []
            for k, v in enumerate(vs_sorted):
                curve.append({
                    "variacao_pct": mq(v * 100, 1),
                    "param_valor": mq(max(0.0, base_val * (1.0 + v)), 4),
                    "vpl_rs": mq(cond_vpl[k], 2) if cond_vpl[k] is not None else None,
                    "tir_pct": mq(cond_tir[k], 2) if cond_tir[k] is not None else None,
                    "payback_anos": mq(cond_pay[k], 2) if cond_pay[k] is not None else None,
                })

            vpls_cond = [c["vpl_rs"] for c in curve if c["vpl_rs"] is not None]
            min_vpl = min(vpls_cond) if vpls_cond else None
            max_vpl = max(vpls_cond) if vpls_cond else None
            amplitude = (max_vpl - min_vpl) if (min_vpl is not None and max_vpl is not None) else 0.0

            vpl_plus10 = next(
                (c["vpl_rs"] for c in curve if abs(c["variacao_pct"] - 10.0) < 0.1 and c["vpl_rs"] is not None),
                max_vpl,
            )
            vpl_minus10 = next(
                (c["vpl_rs"] for c in curve if abs(c["variacao_pct"] - (-10.0)) < 0.1 and c["vpl_rs"] is not None),
                min_vpl,
            )
            elasticidade = (
                ((vpl_plus10 - vpl_minus10) / base_vpl) / 0.20
                if (base_vpl not in (0, None) and vpl_plus10 is not None and vpl_minus10 is not None)
                else 0.0
            )

            tornado_data.append({
                "parametro": param,
                "label": param_catalog[param],
                "valor_base": base_val,
                "amplitude_vpl_rs": mq(amplitude, 2),
                "elasticidade": mq(elasticidade, 3),
                "vpl_min": mq(min_vpl, 2) if min_vpl is not None else None,
                "vpl_max": mq(max_vpl, 2) if max_vpl is not None else None,
                "curva": curve,
                "sobol": {
                    "s1_primeira_ordem": mq(s1, 4) if s1 is not None else None,
                    "st_ordem_total": mq(st, 4) if st is not None else None,
                    "s1_ic95": [mq(s1_ic[0], 4), mq(s1_ic[1], 4)] if s1_ic else None,
                    "st_ic95": [mq(st_ic[0], 4), mq(st_ic[1], 4)] if st_ic else None,
                },
            })

        tornado_data.sort(key=lambda x: x["amplitude_vpl_rs"], reverse=True)

        # F11: avaliações reais do design = N(d+2) (A + B + d×A_B^(i));
        # falhas = avaliações sem VPL (cenário inviável), contadas à parte.
        avaliacoes_planejadas = n_base * (d + 2)
        falhas_avaliacao = (
            sum(1 for t in f_a if t[0] is None)
            + sum(1 for t in f_b if t[0] is None)
            + sum(1 for serie in f_ab for t in serie if t[0] is None)
        )
        return {
            "base": base_out,
            "tornado_ranking": tornado_data,
            "metodo": {
                "amostrador": "saltelli_sobol_scramble",
                "backend": _qmc.amostrador_nome(),
                "biblioteca": "scipy.stats.qmc.Sobol (equivalente SALib analyze.sobol)",
                "scipy_version": _qmc.scipy_version(),
                "n_base": n_base,
                "dimensoes": d,
                "avaliacoes_modelo": avaliacoes_planejadas,
                "avaliacoes_planejadas": avaliacoes_planejadas,
                "falhas_avaliacao": falhas_avaliacao,
                "indices": "S1 primeira ordem (Saltelli 2002) + ST ordem total (Jansen 1999)",
                "intervalo_confianca": "bootstrap 95% (100 reamostragens das N linhas)",
                "faixa_variacao_multiplicativa": [v_min, v_max],
                "seed": seed,
            },
        }

    def _sensitivity_analysis_oat(
        self,
        base_out: Dict[str, Any],
        variations: List[float],
        target_params: List[str],
        param_catalog: Dict[str, str],
        seed: int = 42,
    ) -> Dict[str, Any]:
        """Varredura OAT legada (M13) — fallback quando scipy não está
        instalado; o modo é registrado em ``metodo.amostrador``."""
        base_vpl = base_out["vpl_rs"]
        tornado_data = []

        for param in target_params:
            base_val = getattr(self.inp, param)
            curve = []
            vpls = []
            for var in sorted(variations):
                new_val = base_val * (1.0 + var)
                if new_val < 0:
                    new_val = 0.0
                vpl, tir, payback = self._eval_vpl_tir_payback({param: new_val})
                if vpl is None:
                    continue
                curve.append({
                    "variacao_pct": mq(var * 100, 1),
                    "param_valor": mq(new_val, 4),
                    "vpl_rs": mq(vpl, 2),
                    "tir_pct": mq(tir, 2) if tir is not None else None,
                    "payback_anos": mq(payback, 2) if payback is not None else None,
                })
                vpls.append(vpl)

            if not vpls:
                continue
            min_vpl = min(vpls)
            max_vpl = max(vpls)
            amplitude = max_vpl - min_vpl

            vpl_plus10 = next((c["vpl_rs"] for c in curve if abs(c["variacao_pct"] - 10.0) < 0.1), max_vpl)
            vpl_minus10 = next((c["vpl_rs"] for c in curve if abs(c["variacao_pct"] - (-10.0)) < 0.1), min_vpl)
            elasticidade = (
                ((vpl_plus10 - vpl_minus10) / base_vpl) / 0.20
                if base_vpl not in (0, None)
                else 0.0
            )

            tornado_data.append({
                "parametro": param,
                "label": param_catalog[param],
                "valor_base": base_val,
                "amplitude_vpl_rs": mq(amplitude, 2),
                "elasticidade": mq(elasticidade, 3),
                "vpl_min": mq(min_vpl, 2),
                "vpl_max": mq(max_vpl, 2),
                "curva": curve,
            })

        tornado_data.sort(key=lambda x: x["amplitude_vpl_rs"], reverse=True)

        return {
            "base": base_out,
            "tornado_ranking": tornado_data,
            "metodo": {
                "amostrador": "oat_fallback_sem_scipy",
                "backend": _qmc.amostrador_nome(),
                "scipy_version": _qmc.scipy_version(),
                "seed": seed,
                "observacao": "SciPy ausente — índices de Sobol indisponíveis; varredura OAT legada aplicada.",
            },
        }

    def monte_carlo_simulation(
        self,
        iterations: int = 2048,
        seed: Optional[int] = 42,
    ) -> Dict[str, Any]:
        """Simulação estocástica de risco de crédito — FILA-QMC-01.

        Substitui o Monte Carlo pseudo-aleatório (``random.Random``, M15) por
        **Quasi-Monte Carlo**: pontos ``scipy.stats.qmc.Sobol(scramble=True,
        seed=seed)`` em ``[0,1)^d`` com ``N = 2**m`` + bloco **antitético**
        ``1 − u`` (redução de variância). Cada dimensão uniforme é mapeada à
        perturbação triangular de mercado pela CDF inversa — o mesmo modelo
        probabilístico do simulador original, agora com cobertura de baixa
        discrepância (convergência ~O(log N)^d/N vs. O(1/√N) do pseudo).

        ``iterations`` é o total desejado de avaliações: coagido à potência
        de 2 imediatamente superior (metade Sobol base, metade antitética —
        o total continua sendo ``2**m``). ``metodo`` reporta o amostrador
        efetivo (``sobol_scramble_scipy`` ou ``halton_fallback`` sem scipy).
        ``seed``: None → 42, inteiro ≥ 0 (F11). Quantis por interpolação
        linear (tipo 7); VaR/CVaR rotulados no bloco ``value_at_risk`` (F10).
        """
        seed = _qmc.validar_seed(seed)
        total = max(4, _qmc.proxima_potencia_2(int(iterations) if iterations else 4))
        m_total = int(math.log2(total))
        n_base = total // 2  # Sobol base + antitético => total = 2^m_total

        base_res = self.evaluate()
        base_vpl = base_res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
        base_preco_venda = self.inp.preco_venda_principal_kg
        base_preco_mp = self.inp.preco_materia_prima_kg
        base_curva = list(self.inp.curva_ocupacao_capacidade)

        # Dimensões: choque de mercado comum + choque próprio de venda + de
        # matéria-prima + um choque por elemento da curva de ocupação.
        n_curva = len(base_curva)
        d = 3 + n_curva
        m_base = int(math.log2(n_base)) if n_base >= 2 else 0
        base_rows = _qmc.sobol_base2(d, m_base, seed=seed)
        u_rows = base_rows + _qmc.bloco_antitetico(base_rows)

        vpl_samples: List[float] = []
        tir_samples: List[float] = []
        falhas_avaliacao = 0
        falhas_tir = 0

        for u in u_rows:
            # Choque de mercado compartilhado (fator comum ~ ±10%) induz correlação
            # positiva entre preço de venda e preço da matéria-prima, refletindo o
            # repasse inflacionário de commodities — evita subestimar o risco de
            # compressão simultânea de margem, como faria a amostragem independente.
            choque_mercado = _qmc.triangular_ppf(u[0], 0.90, 1.0, 1.10)
            p_venda = base_preco_venda * choque_mercado * _qmc.triangular_ppf(u[1], 0.95, 1.0, 1.05)
            p_mp = base_preco_mp * choque_mercado * _qmc.triangular_ppf(u[2], 0.95, 1.0, 1.05)
            curva_pert = [
                min(1.0, max(0.1, c * _qmc.triangular_ppf(u[3 + k], 0.92, 1.0, 1.08)))
                for k, c in enumerate(base_curva)
            ]
            vpl_s, tir_s, _payback = self._eval_vpl_tir_payback({
                "preco_venda_principal_kg": p_venda,
                "preco_materia_prima_kg": p_mp,
                "curva_ocupacao_capacidade": curva_pert,
            })
            if vpl_s is None:
                falhas_avaliacao += 1
                continue
            vpl_samples.append(vpl_s)
            if tir_s is not None:
                tir_samples.append(tir_s)
            else:
                falhas_tir += 1

        metodo_base = {
            "amostrador": _qmc.amostrador_nome(),
            "backend": _qmc.amostrador_nome(),
            "biblioteca": (
                "scipy.stats.qmc.Sobol(scramble=True)"
                if _qmc.scipy_disponivel()
                else "halton (fallback sem scipy)"
            ),
            "scipy_version": _qmc.scipy_version(),
            "dimensoes": d,
            "n_base_pow2": n_base,
            "antiteticas": True,
            "n_total": total,
            "distribuicao_choques": "triangular via CDF inversa (mesmo modelo do MC pseudo-aleatório)",
            "quantil": "interpolacao_linear_tipo7",
            "falhas_avaliacao": falhas_avaliacao,
            "falhas_tir": falhas_tir,
            "seed": seed,
        }
        if not vpl_samples:
            return {
                "error": "Falha na amostragem estocástica",
                "iteracoes": 0,
                "iteracoes_planejadas": total,
                "falhas_avaliacao": falhas_avaliacao,
                "metodo": metodo_base,
            }

        vpl_sorted = sorted(vpl_samples)
        n = len(vpl_sorted)

        def _quantile(p: float) -> float:
            return _qmc.quantil_interpolado(vpl_sorted, p)

        media_vpl = sum(vpl_samples) / n
        var_vpl = sum((x - media_vpl) ** 2 for x in vpl_samples) / (n - 1 if n > 1 else 1)
        desvio_padrao = var_vpl ** 0.5
        vitorias = sum(1 for v in vpl_samples if v > 0)
        prob_sucesso = (vitorias / n) * 100.0

        p5 = _quantile(0.05)
        p10 = _quantile(0.10)
        p25 = _quantile(0.25)
        p50 = _quantile(0.50)
        p75 = _quantile(0.75)
        p90 = _quantile(0.90)
        p95 = _quantile(0.95)

        # F10 — VaR rotulado, sem misturar conceitos:
        # - queda_vs_base_p5: quanto o p5 cai vs o VPL base (com sinal);
        # - var_absoluto: perda no quantil vs zero, −p5 (com sinal:
        #   negativo quando o p5 ainda é positivo);
        # - cvar_95 (expected shortfall): −média da cauda (amostras ≤ p5);
        # - value_at_risk_95_rs legado = max(0, queda_vs_base_p5).
        queda_vs_base_p5_rs = base_vpl - p5
        var_absoluto_rs = -p5
        cauda = [v for v in vpl_samples if v <= p5] or [vpl_sorted[0]]
        cvar_95_rs = -(sum(cauda) / len(cauda))
        var_95_rs = max(0.0, queda_vs_base_p5_rs)
        metodo_var = (
            "queda_vs_base_p5_rs = VPL base − p5; var_absoluto_rs = −p5 "
            "(perda vs zero, com sinal); cvar_95_rs = −média do VPL nas "
            "amostras ≤ p5 (expected shortfall); value_at_risk_95_rs "
            "(legado) = max(0, queda_vs_base_p5_rs); quantis por "
            "interpolação linear (tipo 7)."
        )

        min_val = vpl_sorted[0]
        max_val = vpl_sorted[-1]
        bucket_size = (max_val - min_val) / 10 if max_val > min_val else 1.0
        buckets = []
        for i in range(10):
            b_start = min_val + i * bucket_size
            b_end = b_start + bucket_size
            count = sum(1 for v in vpl_samples if b_start <= v < b_end or (i == 9 and v == b_end))
            buckets.append({
                "faixa_inicio": mq(b_start, 2),
                "faixa_fim": mq(b_end, 2),
                "frequencia": count,
                "pct": mq((count / n) * 100, 1),
            })

        return {
            "iteracoes": n,
            "iteracoes_solicitadas": int(iterations) if iterations else 4,
            "iteracoes_planejadas": total,
            "vpl_base_rs": mq(base_vpl, 2),
            "media_vpl_rs": mq(media_vpl, 2),
            "desvio_padrao_rs": mq(desvio_padrao, 2),
            "probabilidade_vpl_positivo_pct": mq(prob_sucesso, 2),
            "value_at_risk_95_rs": mq(var_95_rs, 2),
            "queda_vs_base_p5_rs": mq(queda_vs_base_p5_rs, 2),
            "var_absoluto_rs": mq(var_absoluto_rs, 2),
            "cvar_95_rs": mq(cvar_95_rs, 2),
            "value_at_risk": {
                "queda_vs_base_p5_rs": mq(queda_vs_base_p5_rs, 2),
                "var_absoluto_rs": mq(var_absoluto_rs, 2),
                "cvar_95_rs": mq(cvar_95_rs, 2),
                "n_cauda": len(cauda),
                "metodo": metodo_var,
            },
            "falhas_avaliacao": falhas_avaliacao,
            "falhas_tir": falhas_tir,
            "taxa_falha_pct": mq((falhas_avaliacao / total * 100.0) if total else 0.0, 2),
            "percentis": {
                "p5": mq(p5, 2),
                "p10": mq(p10, 2),
                "p25": mq(p25, 2),
                "p50_mediana": mq(p50, 2),
                "p75": mq(p75, 2),
                "p90": mq(p90, 2),
                "p95": mq(p95, 2),
            },
            "histograma": buckets,
            "metodo": {**metodo_base, "value_at_risk": metodo_var},
        }


# ==============================================================================
# 4. DETECTOR DE NÓS FALTANTES (PROTOCOLO HUMAN-IN-THE-LOOP MÍNIMO)
# ==============================================================================

# Chaves lógicas do protocolo human-in-the-loop derivadas de campos MVPS.
# Permite que payloads no formato MinimumViableProjectInputs (dataclasses.asdict)
# também respondam corretamente a detect_missing_human_inputs.
_MVPS_COMPONENTS = {
    "coeficientes_insumos": (
        "coef_materia_prima_por_kg",
        "preco_materia_prima_kg",
        "coef_mat_secundario_por_kg",
        "preco_mat_secundario_kg",
    ),
    "orcamento_capex": (
        "obras_civis_total_rs",
        "maquinas_equipamentos_total_rs",
        "moveis_utensilios_total_rs",
        "obras_civis_m2",
    ),
    "quadro_pessoal": (
        "folha_direta_anual_rs",
        "folha_indireta_anual_rs",
        "pro_labore_mensal_total_rs",
    ),
}


def _logical_view(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Deriva chaves lógicas a partir de campos MVPS quando ausentes."""
    view = dict(payload)
    for logical, parts in _MVPS_COMPONENTS.items():
        if view.get(logical) not in (None, "", [], {}):
            continue
        values = {p: payload.get(p) for p in parts}
        if all(v not in (None, "", [], {}) for v in values.values()):
            view[logical] = values
    # Orçamento discriminado (M30): lista de itens preenchida já satisfaz o nó
    # lógico orcamento_capex, mesmo sem os totais agregados (o motor os deriva).
    if view.get("orcamento_capex") in (None, "", [], {}) and payload.get("itens_investimento"):
        view["orcamento_capex"] = payload["itens_investimento"]
    return view


def detect_missing_human_inputs(payload: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Avalia um dicionário parcial de projeto e retorna APENAS os nós-raiz que
    não podem ser inferidos por APIs públicas (CNPJ/IBGE/SEFAZ/Tabelas RFB)
    e precisam ser perguntados ao empreendedor.
    """
    view = _logical_view(payload)
    required_human_nodes = [
        ("cnpj_ou_cpf", "CNPJ da empresa ou CPF do produtor rural (para busca automática de dados cadastrais e CNAE)"),
        ("produto_principal", "Nome do produto ou serviço principal e unidade de venda"),
        ("capacidade_instalada_anual_kg", "Capacidade máxima anual de produção ou atendimento"),
        ("preco_venda_principal_kg", "Preço unitário estimado de venda praticado no mercado (R$)"),
        ("coeficientes_insumos", "Ficha técnica: quantidade e custo dos insumos principais por unidade produzida"),
        ("orcamento_capex", "Lista de máquinas, veículos, móveis e área de obras civis a realizar (ou orçamentos em PDF)"),
        ("quadro_pessoal", "Quantidade de funcionários diretos/indiretos e salários mensais previstos"),
    ]
    missing = []
    for key, prompt_question in required_human_nodes:
        if key not in view or view[key] in (None, "", [], {}):
            missing.append({"node_id": key, "pergunta_ao_usuario": prompt_question})
    return missing


# ==============================================================================
# 5. GUARD ANTI-CONTAMINAÇÃO DE TEMPLATE (REQUIRES_CONFIRMATION)
# ==============================================================================
#
# Todos os defaults de MinimumViableProjectInputs reproduzem o caso-base
# "Charque (kg)" (planilha anexo 3 — Duty Charque). Quando o produto do projeto
# é outro (queijo, peixe, polpa…), campos técnicos que permanecem no default —
# por herança silenciosa do dataclass (campo ausente no payload) ou por valor
# idêntico informado — são forte indício de parâmetros não revisados. Este foi
# o defeito observado em produção (projetos de pescado/carne de bode avaliados
# com coeficientes e custos de charque).
#
# O guard NÃO bloqueia o cálculo: ele etiqueta os campos como
# REQUIRES_CONFIRMATION para que a UI, o WhatsApp ou o analista exijam revisão.

_TEMPLATE_PRODUTO = "Charque (kg)"

# Cadeia produtiva do caso-base: o produto declarado pertence à mesma cadeia
# do template quando contém um destes sinônimos (espelha o grupo
# ``charque_bovino`` de ``presets_to._PRESET_KEYWORDS``). "Carne de charque
# bovina" ou "carne de sol" herdam os defaults legitimamente — são a mesma
# cadeia; "queijo coalho" ou "tilápia" já pertencem a outra.
_TEMPLATE_CADEIA_KEYWORDS = ("charque", "carne seca", "carne de sol", "jerked")


def _produto_e_cadeia_template(produto: str) -> bool:
    """True quando o produto informado pertence à cadeia do caso-base."""
    txt = (produto or "").casefold()
    return any(kw in txt for kw in _TEMPLATE_CADEIA_KEYWORDS)


# Campos técnicos sensíveis ao produto/processo (não inclui alíquotas, prazos,
# depreciação nem parâmetros normativos — esses são resolvidos por conectores).
_TEMPLATE_SENSITIVE_FIELDS = (
    "capacidade_instalada_anual_kg",
    "preco_venda_principal_kg",
    "subproduto_nome",
    "preco_venda_subproduto_kg",
    "coef_materia_prima_por_kg",
    "preco_materia_prima_kg",
    "coef_mat_secundario_por_kg",
    "preco_mat_secundario_kg",
    "consumo_energia_cap_plena_kwh",
    "tarifa_energia_kwh",
    "terreno_realizado_rs",
    "obras_civis_m2",
    "obras_civis_total_rs",
    "maquinas_equipamentos_total_rs",
    "moveis_utensilios_total_rs",
    "folha_direta_anual_rs",
    "folha_indireta_anual_rs",
    "pro_labore_mensal_total_rs",
)

# Campos de identificação que não contam como "conteúdo de negócio" ao decidir
# se um payload sem produto_principal é o caso-base puro ou um projeto real
# que herdou o produto do template por esquecimento.
_TEMPLATE_ID_FIELDS = {
    "cnpj_ou_cpf",
    "razao_social",
    "municipio",
    "uf",
    "setor",
    "vetor_tocantins_2045_code",
    "possui_inovacao_pdi",
}


def detect_template_default_inheritance(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Detecta parâmetros herdados silenciosamente do caso-base Charque (kg).

    Regras (determinísticas, fail-visible — nunca bloqueiam):

    - ``produto_principal`` informado e de outra cadeia produtiva → cada campo
      sensível ausente no payload (``AUSENTE_HERDADO``) ou presente com valor
      idêntico ao default (``IDENTICO_AO_MODELO``) vira REQUIRES_CONFIRMATION.
      Campo enviado explicitamente vazio (``""``) conta como declarado pelo
      usuário/canal — não é herança; campo ausente ou ``null`` é que herda o
      default do caso-base.
    - ``produto_principal`` ausente e o payload já traz algum campo de negócio
      → o próprio produto é sinalizado (herdou "Charque (kg)" por esquecimento).
    - Caso-base puro (produto == Charque) → nenhum suspeito.
    """
    base = MinimumViableProjectInputs()
    produto = str(payload.get("produto_principal") or "").strip()
    suspeitos: List[Dict[str, Any]] = []

    def _suspeito(campo: str, valor: Any, status: str) -> Dict[str, Any]:
        return {
            "campo": campo,
            "valor_template": valor,
            "status": "REQUIRES_CONFIRMATION",
            "origem": status,
            "motivo": (
                f"valor do caso-base '{_TEMPLATE_PRODUTO}' — confirme se se "
                "aplica ao produto do projeto"
            ),
        }

    if not produto:
        # Produto herdado do template: só sinaliza quando o payload já carrega
        # algum campo de negócio (não é a invocação do caso-base puro).
        campos_negocio = {
            k for k, v in payload.items()
            if k not in _TEMPLATE_ID_FIELDS and v not in (None, "", [], {})
        }
        if campos_negocio:
            suspeitos.append(
                _suspeito("produto_principal", _TEMPLATE_PRODUTO, "AUSENTE_HERDADO")
            )
        return {
            "produto_base_template": _TEMPLATE_PRODUTO,
            "produto_projeto": _TEMPLATE_PRODUTO,
            "contaminado": bool(suspeitos),
            "campos_suspeitos": suspeitos,
            "recomendacao": (
                "O produto não foi informado e o projeto herdou "
                f"'{_TEMPLATE_PRODUTO}' do modelo base — confirme o produto "
                "antes de avaliar ou protocolar."
            ) if suspeitos else None,
        }

    if not _produto_e_cadeia_template(produto):
        for campo in _TEMPLATE_SENSITIVE_FIELDS:
            default = getattr(base, campo)
            if campo not in payload or payload.get(campo) is None:
                suspeitos.append(_suspeito(campo, default, "AUSENTE_HERDADO"))
                continue
            valor = payload.get(campo)
            try:
                identico = abs(float(valor) - float(default)) < 1e-9
            except (TypeError, ValueError):
                identico = valor == default
            if identico:
                suspeitos.append(_suspeito(campo, default, "IDENTICO_AO_MODELO"))

    return {
        "produto_base_template": _TEMPLATE_PRODUTO,
        "produto_projeto": produto,
        "contaminado": bool(suspeitos),
        "campos_suspeitos": suspeitos,
        "recomendacao": (
            "Revise cada campo marcado antes de avaliar ou protocolar: "
            f"coeficientes, preços e custos do caso-base '{_TEMPLATE_PRODUTO}' "
            "não se aplicam automaticamente a outros produtos."
        ) if suspeitos else None,
    }


