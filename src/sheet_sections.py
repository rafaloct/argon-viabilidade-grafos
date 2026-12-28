"""Módulo de decomposição e mapeamento do Mega-Painel Vertical da Planilha.

Conforme auditoria empírica e validação de campo, a planilha empresarial
legada ('anexo 3 planilhas para apoio de elaboração a projetos empresariais.xls')
não possui abas físicas adicionais separadas: ela é estruturada como um
MEGA-PAINEL VERTICAL CONTÍNUO na folha 1, onde cada seção empilhada
funciona conceitualmente como uma "aba virtual" interligada por células-âncora
fundamentais (ex: D3 para móveis e utensílios, FC14 para giro de estoque,
GV9/GX9 para serviço da dívida e HU12 para ponto de equilíbrio financeiro).

Este módulo adota o padrão arquitetural K-Dense AI (Knowledge-Dense Cognitive Architecture)
para segmentar, auditar e expor essas seções virtuais com rigor formal.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class SheetSection:
    """Representa uma seção/bloco funcional do painel vertical da planilha."""
    id: str
    numero: int
    titulo: str
    nome_aba_virtual: str
    descricao: str
    celulas_ancora: List[str]
    inputs_humanos_mvps: List[str]
    kpis_produzidos: List[str]
    anomalias_relacionadas: List[str]
    explicacao_didatica: str
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "numero": self.numero,
            "titulo": self.titulo,
            "nome_aba_virtual": self.nome_aba_virtual,
            "descricao": self.descricao,
            "celulas_ancora": self.celulas_ancora,
            "inputs_humanos_mvps": self.inputs_humanos_mvps,
            "kpis_produzidos": self.kpis_produzidos,
            "anomalias_relacionadas": self.anomalias_relacionadas,
            "explicacao_didatica": self.explicacao_didatica,
            "tags": self.tags,
        }


# Catálogo formal das 14 Seções Virtuais do Mega-Painel da Folha 1
SHEET_SECTIONS: List[SheetSection] = [
    SheetSection(
        id="sec_01_identificacao",
        numero=1,
        titulo="Identificação do Empreendimento e Localização",
        nome_aba_virtual="01. Identificação & Cadastro",
        descricao="Dados cadastrais da proponente, CNPJ/CPF, município sede no Tocantins e enquadramento PNDR.",
        celulas_ancora=["B2:E6"],
        inputs_humanos_mvps=["razao_social", "cnpj_ou_cpf", "municipio", "porte_basa"],
        kpis_produzidos=["enquadramento_pndr", "vetor_estrategico_to2045"],
        anomalias_relacionadas=[],
        explicacao_didatica="Ponto de partida do projeto. Vincula a empresa à tipologia territorial do Tocantins 2045 e define o teto de fomento FNO/BASA.",
        tags=["cadastro", "territorio", "pndr"],
    ),
    SheetSection(
        id="sec_02_capacidade_receitas",
        numero=2,
        titulo="Capacidade Instalada, Produção e Receita Bruta",
        nome_aba_virtual="02. Mercado & Receitas",
        descricao="Projeção física da capacidade instalada (kg/ano), cronograma de evolução operacional (Anos 1 a 6) e preço unitário.",
        celulas_ancora=["B8:H14", "GR3"],
        inputs_humanos_mvps=["capacidade_instalada_anual_kg", "preco_venda_principal_kg", "curva_producao_percentual"],
        kpis_produzidos=["receita_bruta_ano1_rs", "receita_bruta_estabilizada_rs"],
        anomalias_relacionadas=[],
        explicacao_didatica="Define a escala de vendas do negócio. Na agroindústria tocantinense, a evolução típica é 60% no Ano 1 até 100% no Ano 4.",
        tags=["mercado", "receita", "producao"],
    ),
    SheetSection(
        id="sec_03_investimentos_fixos",
        numero=3,
        titulo="Investimentos Fixos (CAPEX: Obras e Máquinas)",
        nome_aba_virtual="03. Obras Civis & Máquinas",
        descricao="Detalhamento físico das obras civis, instalações e rol de máquinas/equipamentos industriais.",
        celulas_ancora=["B16:F35", "B37:F60"],
        inputs_humanos_mvps=["obras_civis_total_rs", "maquinas_equipamentos_total_rs", "equipamentos_detalhados"],
        kpis_produzidos=["subtotal_capex_fixo_rs", "depreciacao_obras_rs", "depreciacao_maquinas_rs"],
        anomalias_relacionadas=["Anomalia 2: Distorção de Depreciação Fiscal (IN RFB 1.700/2017)"],
        explicacao_didatica="Obras e maquinário constituem a base dos Usos de Capital Fixo. A depreciação fiscal gera crédito redutor de IRPJ na DRE.",
        tags=["capex", "investimento", "depreciacao"],
    ),
    SheetSection(
        id="sec_04_moveis_utensilios_d3",
        numero=4,
        titulo="Móveis, Utensílios e Instalações Administrativas (Link D3)",
        nome_aba_virtual="04. Móveis & Utensílios",
        descricao="Cálculo e totalização do investimento administrativo na célula D3, conectando-se diretamente ao quadro consolidado de Usos.",
        celulas_ancora=["D3", "B62:F75"],
        inputs_humanos_mvps=["moveis_utensilios_total_rs"],
        kpis_produzidos=["subtotal_moveis_rs", "depreciacao_moveis_rs"],
        anomalias_relacionadas=[],
        explicacao_didatica="A célula D3 consolida os móveis e instalações de escritório, servindo de elo vital entre o orçamento detalhado e a matriz de Usos.",
        tags=["moveis", "link_d3", "administracao"],
    ),
    SheetSection(
        id="sec_05_financiamento_fomento_gv9",
        numero=5,
        titulo="Estruturação Financeira e Amortização de Dívida (Links GV9 e GX9)",
        nome_aba_virtual="05. Financiamento FNO & Dívida",
        descricao="Condições de crédito (taxa, carência, amortização) com cálculo dos serviços da dívida e liquidação de juros.",
        celulas_ancora=["GV9", "GX9", "B77:N92"],
        inputs_humanos_mvps=["taxa_juros_anual_fno", "carencia_anos", "amortizacao_anos"],
        kpis_produzidos=["financiamento_fomento_rs", "saldo_devedor_projetado", "juros_anuais_rs", "amortizacao_anual_rs"],
        anomalias_relacionadas=["Anomalia 1: Deslocamento de Referência de Amortização (GV9/GX9)"],
        explicacao_didatica="Linhas FNO do Banco da Amazônia exigem cronograma SAC/Price preciso. O motor corrigiu o erro de deslocamento temporal da planilha legada.",
        tags=["financiamento", "fno", "amortizacao", "link_gv9"],
    ),
    SheetSection(
        id="sec_06_custos_mp_fc14",
        numero=6,
        titulo="Custos de Matéria-Prima e Giro de Estoques (Link FC14)",
        nome_aba_virtual="06. Matéria-Prima & Estoques",
        descricao="Custos diretos de aquisição de insumos agropecuários e cálculo do estoque de giro nas células FC14:FH14.",
        celulas_ancora=["FC14", "FC14:FH14", "B94:H110"],
        inputs_humanos_mvps=["preco_materia_prima_kg", "dias_estoque_mp"],
        kpis_produzidos=["custo_anual_materia_prima_rs", "capital_giro_estoque_mp_rs"],
        anomalias_relacionadas=["Anomalia 3: Superdimensionamento do Estoque de Matéria-Prima (15 dias vs 1 dia)"],
        explicacao_didatica="A célula FC14 dimensiona o giro de estoques. A planilha antiga inflava o capital imobilizado em 15x; o motor calibra para a perecibilidade real.",
        tags=["insumos", "materia_prima", "estoque", "link_fc14"],
    ),
    SheetSection(
        id="sec_07_mao_de_obra",
        numero=7,
        titulo="Quadro de Pessoal, Salários e Encargos Sociais",
        nome_aba_virtual="07. Mão de Obra & Encargos",
        descricao="Composição da mão de obra direta (chão de fábrica) e indireta (gerência, vendas, ADM) com encargos CLT de 68%.",
        celulas_ancora=["B112:G140"],
        inputs_humanos_mvps=["mao_de_obra_detalhada", "salario_operador_piso", "encargos_sociais_percentual"],
        kpis_produzidos=["total_empregos_diretos", "folha_anual_com_encargos_rs"],
        anomalias_relacionadas=[],
        explicacao_didatica="Reflete o impacto social de geração de empregos no Tocantins. A folha com encargos alimenta o CPV e as despesas operacionais da DRE.",
        tags=["pessoal", "empregos", "encargos", "social"],
    ),
    SheetSection(
        id="sec_08_dre_projetada",
        numero=8,
        titulo="Demonstrativo de Resultado do Exercício (DRE Projetada)",
        nome_aba_virtual="08. DRE Projetada (6 Anos)",
        descricao="Cálculo escalonado: Receita Bruta - Impostos - CPV = Lucro Bruto - Despesas Operacionais e Financeiras = Lucro Operacional Líquido - CSLL - IRPJ = Lucro Líquido. A depreciação está no CPV e os juros, nas despesas.",
        celulas_ancora=["B142:H175"],
        inputs_humanos_mvps=["aliquota_icms", "aliquota_pis_cofins", "aliquota_irpj_csll"],
        kpis_produzidos=["ebitda_ano1_rs", "ebitda_estabilizado_rs", "lucro_liquido_ano1_rs", "lucro_liquido_estabilizado_rs"],
        anomalias_relacionadas=["Anomalia 2: Depreciação Fiscal", "Anomalia 7: Créditos do PIS/COFINS"],
        explicacao_didatica="A DRE comprova a lucratividade do projeto e a capacidade contábil de absorver os encargos operacionais e fiscais.",
        tags=["dre", "ebitda", "lucro", "resultado"],
    ),
    SheetSection(
        id="sec_09_capital_giro_ncg",
        numero=9,
        titulo="Necessidade de Capital de Giro (NCG) e Giro Próprio",
        nome_aba_virtual="09. Capital de Giro & NCG",
        descricao="Dimensionamento do ciclo operacional: contas a receber, estoques de insumos/produtos acabados e crédito de fornecedores. Inclui a dinâmica de Fleuriet mensal (NCG = ACC − PCC, ST = CDG − NCG) com alerta de efeito tesoura.",
        celulas_ancora=["B177:H195"],
        inputs_humanos_mvps=["prazo_medio_vendas_dias", "prazo_medio_compras_dias"],
        kpis_produzidos=["ncg_total_rs", "capital_giro_proprio_rs", "giro_financiado_fno_rs", "fleuriet_ncg_mensal_rs", "fleuriet_saldo_tesouraria_mensal_rs", "fleuriet_efeito_tesoura_meses"],
        anomalias_relacionadas=["Anomalia 3: Estoque MP", "Anomalia 6: Inconsistência de Caixa Mínimo"],
        explicacao_didatica="Garante que o empreendimento não sofra de asfixia financeira na partida operacional. Parte do giro pode ser associado ao financiamento FNO. A série mensal de Fleuriet (12×n_anos) expõe o saldo de tesouraria mês a mês e sinaliza o efeito tesoura (ST < 0 com ΔNCG > ΔCDG), cuja ΔNCG alimenta o CFADS.",
        tags=["ncg", "giro", "ciclo_operacional"],
    ),
    SheetSection(
        id="sec_10_fluxo_caixa_livre",
        numero=10,
        titulo="Demonstrativo do Fluxo de Caixa Livre do Projeto",
        nome_aba_virtual="10. Fluxo de Caixa Livre",
        descricao="Reconciliação caixa: Lucro Líquido + Depreciação (não-caixa) - Variação NCG - CAPEX + Financiamento - Amortizações.",
        celulas_ancora=["B197:H225"],
        inputs_humanos_mvps=["taxa_desconto_wacc_anual"],
        kpis_produzidos=["fluxo_caixa_ano0_rs", "fluxo_caixa_operacional_anos", "saldo_acumulado_caixa_rs"],
        anomalias_relacionadas=[],
        explicacao_didatica="O fluxo de caixa livre descontado é a métrica padrão-ouro exigida pelo BASA e BNDES para atestar viabilidade e solvência.",
        tags=["fluxo_caixa", "fcl", "solvencia"],
    ),
    SheetSection(
        id="sec_11_peo_pef_hu12",
        numero=11,
        titulo="Pontos de Equilíbrio Operacional e Financeiro (Link HU12)",
        nome_aba_virtual="11. Ponto de Equilíbrio",
        descricao="Cálculo do PEO (cobertura de custos operacionais) e PEF (cobertura incluindo serviço da dívida) na célula-âncora HU12.",
        celulas_ancora=["HU12", "B227:H245"],
        inputs_humanos_mvps=[],
        kpis_produzidos=["ponto_equilibrio_operacional_kg", "ponto_equilibrio_financeiro_kg", "margem_seguranca_percentual"],
        anomalias_relacionadas=["Anomalia 4: Referência Cruzada Inválida no PEF (HU12)"],
        explicacao_didatica="A célula HU12 calculava o PEF com referência ao faturamento defasado de outro ano. Corrigida, expressa a produção mínima para honrar a dívida.",
        tags=["peo", "pef", "equilibrio", "link_hu12"],
    ),
    SheetSection(
        id="sec_12_indicadores_vpl_tir",
        numero=12,
        titulo="Indicadores Terminais de Retorno: VPL, TIR e Payback",
        nome_aba_virtual="12. VPL, TIR & Payback",
        descricao="Cálculo do Valor Presente Líquido (VPL), Taxa Interna de Retorno (TIR anual via método de Brent — brentq) e Payback Descontado.",
        celulas_ancora=["B247:F265"],
        inputs_humanos_mvps=[],
        kpis_produzidos=["vpl_rs", "tir_anual_percentual", "payback_descontado_anos", "indice_lucratividade"],
        anomalias_relacionadas=[],
        explicacao_didatica="O VPL > 0 e a TIR > WACC determinam a aprovação do crédito bancário e provam que o capital remunera acima da taxa livre de risco.",
        tags=["vpl", "tir", "payback", "kpis"],
    ),
    SheetSection(
        id="sec_13_usos_fontes_invariante",
        numero=13,
        titulo="Quadro Consolidado de Usos e Fontes (Invariante Contábil)",
        nome_aba_virtual="13. Usos & Fontes",
        descricao="Equilíbrio estrito onde Total de Usos (Investimentos Fixos + NCG + Despesas Pré-op) == Total de Fontes (Próprios + Financiamento). Resíduo: R$ 0,00.",
        celulas_ancora=["B267:G285"],
        inputs_humanos_mvps=["recursos_proprios_rs", "taxa_elaboracao_projeto_rs"],
        kpis_produzidos=["total_usos_rs", "total_fontes_rs", "diferenca_usos_fontes_rs", "percentual_financiado"],
        anomalias_relacionadas=["Anomalia 5: Base de Cálculo da Taxa de Elaboração de Projetos"],
        explicacao_didatica="Invariante contábil fundamental. Se Usos != Fontes, o projeto é sumariamente rejeitado pelo comitê de crédito do banco.",
        tags=["usos_e_fontes", "invariante", "balanco"],
    ),
    SheetSection(
        id="sec_14_enquadramento_fno",
        numero=14,
        titulo="Enquadramento Bancário, Portes e Políticas Regionais",
        nome_aba_virtual="14. Enquadramento & Fomento",
        descricao="Classificação do porte da empresa (Receita Bruta FNO/BNDES), incentivos estaduais (PROSPERAR/PROINDÚSTRIA) e geração de documentos e-FNO.",
        celulas_ancora=["B287:H310"],
        inputs_humanos_mvps=["enquadramento_fiscal"],
        kpis_produzidos=["porte_oficial_fno", "taxa_efetiva_fno", "elegivel_fno", "incentivos_fiscais_aplicaveis"],
        anomalias_relacionadas=[],
        explicacao_didatica="Determina as condições contratuais do financiamento: prazo de até 12 anos, carência de até 3 anos e bonificação de adimplência de 15%.",
        tags=["enquadramento", "fno", "basa", "bndes", "incentivos"],
    ),
]


def list_sheet_sections() -> List[SheetSection]:
    """Retorna todas as 14 seções do mega-painel vertical da planilha."""
    return SHEET_SECTIONS


def get_section_by_id(section_id: str) -> Optional[SheetSection]:
    """Busca uma seção específica pelo ID."""
    for sec in SHEET_SECTIONS:
        if sec.id == section_id:
            return sec
    return None


def get_section_by_cell(cell_ref: str) -> Optional[SheetSection]:
    """Identifica qual seção é responsável por uma determinada célula-âncora."""
    ref_upper = cell_ref.strip().upper()
    for sec in SHEET_SECTIONS:
        for ancora in sec.celulas_ancora:
            if ref_upper in ancora.upper():
                return sec
    return None


def get_anchor_cells_map() -> Dict[str, Dict[str, Any]]:
    """Mapeia as principais células-âncora da planilha aos seus blocos e descrições."""
    return {
        "D3": {
            "secao_id": "sec_04_moveis_utensilios_d3",
            "nome": "Móveis e Utensílios Consolidados",
            "papel": "Conecta o subtotal de móveis ao quadro de Usos de Capital Fixo",
            "status": "Auditado e Mapeado",
        },
        "FC14": {
            "secao_id": "sec_06_custos_mp_fc14",
            "nome": "Estoque de Matéria-Prima no Giro",
            "papel": "Calcula a necessidade de capital de giro para estoque de insumos",
            "status": "Anomalia 3 Corrigida (15 dias -> 1 dia calibrado)",
        },
        "GV9": {
            "secao_id": "sec_05_financiamento_fomento_gv9",
            "nome": "Serviço da Dívida e Amortização de Financiamento",
            "papel": "Controla a liquidação anual de principal e juros do FNO/BASA",
            "status": "Anomalia 1 Corrigida (Deslocamento temporal alinhado a SAC/Price)",
        },
        "GX9": {
            "secao_id": "sec_05_financiamento_fomento_gv9",
            "nome": "Saldo Devedor Residual",
            "papel": "Garante a convergência do saldo devedor a zero no fim do prazo",
            "status": "Auditado e Integrado ao Fluxo de Caixa",
        },
        "HU12": {
            "secao_id": "sec_11_peo_pef_hu12",
            "nome": "Ponto de Equilíbrio Financeiro (PEF)",
            "papel": "Calcula faturamento e volume mínimo para cobrir custos e serviço da dívida",
            "status": "Anomalia 4 Corrigida (Referência do ano corrente restabelecida)",
        },
        "GR3": {
            "secao_id": "sec_02_capacidade_receitas",
            "nome": "Faturamento Operacional do Ano 1",
            "papel": "Base de cálculo para projeção de margem e receita",
            "status": "Auditado e Mapeado",
        },
    }
