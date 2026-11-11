"""
Argon Viability Graph Engine (package module).

Motor em Teoria dos Grafos (DAG de Calculo Financeiro) construido a partir da
engenharia reversa e correcao algoritmica da planilha 'anexo 3 planilhas para
apoio de elaboracao a projetos empresariais.xls'. A logica numerica e
byte-for-byte equivalente ao script legado em legacy/.
"""

from __future__ import annotations
import dataclasses
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from src import legal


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
    razao_social: str = "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda."
    municipio: str = "Palmas"
    uf: str = "TO"
    setor: str = "INDUSTRIA"  # INDUSTRIA, COMERCIO, SERVICOS, AGROPECUARIA, INOVACAO_CTI
    possui_inovacao_pdi: bool = False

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

    # Flag de modo: se True, aplica as correções algorítmicas dos 7 bugs da planilha original
    corrigir_bugs_planilha_legada: bool = True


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

    def _add_node(self, name: str, value: Any, deps: Optional[List[str]] = None) -> Any:
        self.nodes[name] = value
        if deps:
            for d in deps:
                self.edges.append((d, name))
        return value

    def evaluate(self) -> Dict[str, Any]:
        inp = self.inp
        n_years = len(inp.curva_ocupacao_capacidade)

        # 1. Nós de Investimento Fixo e Financiamento (Seções 3 e 4)
        inv_a_realizar = inp.maquinas_equipamentos_total_rs + inp.moveis_utensilios_total_rs + inp.obras_civis_total_rs
        self._add_node("inv_fixo_a_realizar", inv_a_realizar, ["maquinas", "moveis", "obras_civis"])
        inv_fixo_total = inp.terreno_realizado_rs + inv_a_realizar
        self._add_node("inv_fixo_total", inv_fixo_total, ["terreno", "inv_fixo_a_realizar"])

        fin_obras = inp.obras_civis_total_rs * inp.pct_financiamento_fomento
        fin_maq = inp.maquinas_equipamentos_total_rs * inp.pct_financiamento_fomento
        fin_giro_assoc = inp.pct_capital_giro_associado * (fin_obras + fin_maq)
        custo_projeto_total = inp.taxa_elaboracao_projeto_pct_fin * (fin_obras + fin_maq + fin_giro_assoc)
        fin_projeto = custo_projeto_total * inp.pct_financiamento_fomento
        fin_total = fin_obras + fin_maq + fin_giro_assoc + fin_projeto

        self._add_node("fin_obras", fin_obras, ["obras_civis", "pct_fin"])
        self._add_node("fin_maq", fin_maq, ["maquinas", "pct_fin"])
        self._add_node("fin_giro_assoc", fin_giro_assoc, ["fin_obras", "fin_maq"])
        self._add_node("custo_projeto_total", custo_projeto_total, ["fin_obras", "fin_maq", "fin_giro_assoc"])
        self._add_node("fin_total", fin_total, ["fin_obras", "fin_maq", "fin_giro_assoc", "fin_projeto"])

        # Cronograma de Desembolso, Amortização e Juros (Anos 1 a 6)
        # No 1º ano: carência de principal; juros de implantação conforme planilha (R$ 13.220,32)
        w1 = (fin_obras / 2.0) + fin_projeto
        w2 = (fin_obras / 2.0) + (fin_maq / 2.0)
        w3 = (fin_maq / 2.0) + fin_giro_assoc
        z3 = w1
        z4 = z3 + w2
        z5 = z4 + w3
        juros_ano1 = (z3 * 0.00643) + (z3 * 0.00643) + (z4 * 0.00643) + (z5 * 0.00643 * 8.0)

        amortizacao = [0.0] * n_years
        juros_fin = [0.0] * n_years
        saldo_devedor = [0.0] * n_years

        amortizacao[0] = 0.0
        juros_fin[0] = juros_ano1
        saldo_devedor[0] = fin_total

        # Ano 2 amortiza o giro associado (carência 12m + amortização 12m)
        amortizacao[1] = fin_giro_assoc
        juros_fin[1] = inp.taxa_juros_anual_pos_carencia * saldo_devedor[0]
        saldo_devedor[1] = saldo_devedor[0] - amortizacao[1]

        # Anos 3 a 6 amortizam o investimento fixo em 4 parcelas anuais iguais (48 meses)
        for t in range(2, n_years):
            amortizacao[t] = saldo_devedor[1] / 4.0
            juros_fin[t] = inp.taxa_juros_anual_pos_carencia * saldo_devedor[t - 1]
            saldo_devedor[t] = max(0.0, saldo_devedor[t - 1] - amortizacao[t])

        self._add_node("amortizacao_anual", amortizacao, ["fin_total", "fin_giro_assoc"])
        self._add_node("juros_financiamento_anual", juros_fin, ["fin_total", "amortizacao_anual"])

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
        depreciacao_val = (
            (inp.moveis_utensilios_total_rs * 0.10)
            + (inp.obras_civis_total_rs * 0.04)
            + (inp.maquinas_equipamentos_total_rs * 0.10)
        )
        depreciacao = [depreciacao_val] * n_years
        transporte = [6_000.0] * n_years
        sub_indiretos = [
            moi_anual[t] + enc_moi_anual[t] + custo_energia[t] + manutencao[t] + seguros[t] + depreciacao[t] + transporte[t]
            for t in range(n_years)
        ]
        outros_indiretos = [0.01 * s for s in sub_indiretos]
        custos_indiretos = [sub_indiretos[t] + outros_indiretos[t] for t in range(n_years)]
        cpv_total = [custos_diretos[t] + custos_indiretos[t] for t in range(n_years)]

        self._add_node("custo_mp", custo_mp, ["capacidade", "coef_mp", "preco_mp"])
        self._add_node("custo_emb", custo_emb, ["capacidade"])
        self._add_node("depreciacao", depreciacao, ["obras_civis", "maquinas", "moveis"])
        self._add_node("cpv_total", cpv_total, ["custo_mp", "custo_emb", "depreciacao"])

        # 3. Receita Operacional Bruta (ROB), Tributos e DRE (Seções 5.4 e 5.5)
        rec_principal = [q * inp.preco_venda_principal_kg for q in qtd_produzida]
        rec_subproduto = [(mp_kg[t] - qtd_produzida[t]) * inp.preco_venda_subproduto_kg for t in range(n_years)]
        rob = [rec_principal[t] + rec_subproduto[t] for t in range(n_years)]

        icms_debito = [r * inp.aliquota_icms_vendas for r in rob]
        gastos_gerais_icms = [custo_mp[t] + custo_ms[t] + custo_emb[t] + custo_energia[t] for t in range(n_years)]
        icms_credito = [g * inp.aliquota_icms_vendas for g in gastos_gerais_icms]
        icms_recolher = [icms_debito[t] - icms_credito[t] for t in range(n_years)]
        pis_cofins = [r * inp.aliquota_pis_cofins_vendas for r in rob]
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
        csll = [lol * 0.0909 for lol in lucro_op_liquido]
        llair = [lucro_op_liquido[t] - csll[t] for t in range(n_years)]
        irpj = [val * 0.30 if val > 179_999.99 else val * 0.25 for val in llair]
        lucro_liquido = [llair[t] - irpj[t] for t in range(n_years)]

        self._add_node("rob", rob, ["capacidade", "preco_venda"])
        self._add_node("deducoes_vendas", deducoes_vendas, ["rob", "custo_mp", "custo_emb"])
        self._add_node("desp_operacionais", desp_operacionais, ["rob", "juros_financiamento_anual"])
        self._add_node("lucro_liquido", lucro_liquido, ["rob", "cpv_total", "desp_operacionais"])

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
        necessidades_giro = [
            caixa_minimo[t] + financ_vendas[t] + estoque_mp[t] + estoque_ms[t] + estoque_pa[t]
            for t in range(n_years)
        ]

        cred_fornec = [
            ((custo_mp[t] + custo_ms[t] + custo_energia[t] + manutencao[t]) * inp.prazo_fornecedores_dias) / 360.0
            for t in range(n_years)
        ]
        desc_duplicatas = [(rob[t] * 0.70 * 5.0) / 360.0 for t in range(n_years)]
        impostos_giro = [(icms_recolher[t] * 15.0) / 360.0 for t in range(n_years)]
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
        self._add_node("inv_total_empreendimento", inv_total_empreendimento, ["inv_fixo_total", "var_cap_giro", "custo_projeto_total"])

        # 5. Fluxo de Caixa, PEO, PEF, VPL e TIR (Seção 5.7 e Seção V)
        auto_geracao_caixa = [lucro_liquido[t] + depreciacao[t] + irpj[t] for t in range(n_years)]
        usos_totais = inv_fixo_total + necessidades_giro[0] + custo_projeto_total
        rec_terceiros_giro = recursos_giro[0] - fin_giro_assoc
        aporte_proprio_total = usos_totais - fin_total - rec_terceiros_giro

        recebimentos_fc = [
            auto_geracao_caixa[t] + ((fin_total - fin_giro_assoc) if t == 0 else 0.0) + (aporte_proprio_total if t == 0 else 0.0)
            for t in range(n_years)
        ]
        ir_pago = [0.0 if t == 0 else irpj[t - 1] for t in range(n_years)]
        pagamentos_fc = [
            ((inv_fixo_total + custo_projeto_total) if t == 0 else 0.0) + amortizacao[t] + ir_pago[t] + max(0.0, var_cap_giro[t])
            for t in range(n_years)
        ]
        saldo_caixa = [recebimentos_fc[t] - pagamentos_fc[t] for t in range(n_years)]

        # Análise Vertical, Margem de Contribuição e Ponto de Equilíbrio (PEO e PEF)
        custos_fixos_anual = [
            transporte[t] + mod_anual[t] + moi_anual[t] + enc_mod_anual[t] + enc_moi_anual[t] + manutencao[t] + seguros[t] + depreciacao[t]
            for t in range(n_years)
        ]

        custos_variaveis_anual = []
        for t in range(n_years):
            emb_val = custo_emb[t]
            # Bug 1 da planilha legada: GV9 (Ano 3) lê AL6 (Ano 4) e GX9 (Ano 4) lê AM6 (Ano 5)
            if not inp.corrigir_bugs_planilha_legada and t in (2, 3):
                emb_val = custo_emb[t + 1]
            cv = deducoes_vendas[t] + custo_mp[t] + custo_ms[t] + custo_energia[t] + emb_val + desp_operacionais[t] + outros_indiretos[t]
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

        # VPL, TIR e Payback Descontado
        fluxo_descontado = [saldo_caixa[t] / ((1.0 + inp.tma_desconto_anual) ** (t + 1)) for t in range(n_years)]
        vp_fluxos = sum(fluxo_descontado)
        vpl_liquido = vp_fluxos - inv_total_empreendimento

        # Cálculo de TIR (Newton-Raphson) para 6 anos
        cashflows_6y = [-inv_total_empreendimento] + saldo_caixa
        tir_periodo_6y = self._compute_irr(cashflows_6y)
        tir_anual_6y = ((1.0 + tir_periodo_6y) ** (1.0 / n_years)) - 1.0 if tir_periodo_6y > -1.0 else 0.0

        # Payback Descontado exato por interpolação
        acum_desc = -inv_total_empreendimento
        payback_descontado_anos = float(n_years)
        for t, fd in enumerate(fluxo_descontado):
            prev = acum_desc
            acum_desc += fd
            if prev < 0 and acum_desc >= 0:
                payback_descontado_anos = t + (abs(prev) / fd)
                break

        self._add_node("peo_rs", peo_rs, ["custos_fixos", "margem_contribuicao", "rob"])
        self._add_node("pef_rs", pef_rs, ["custos_fixos", "amortizacao_anual", "margem_contribuicao", "rob"])
        self._add_node("vpl_liquido", vpl_liquido, ["inv_total_empreendimento", "saldo_caixa"])
        self._add_node("tir_periodo_6y", tir_periodo_6y, ["inv_total_empreendimento", "saldo_caixa"])

        return {
            "resumo_investimento": {
                "inv_fixo_total_rs": round(inv_fixo_total, 2),
                "inv_total_empreendimento_rs": round(inv_total_empreendimento, 2),
                "financiamento_fomento_rs": round(fin_total, 2),
                "carta_consulta_total_rs": round(inv_a_realizar + custo_projeto_total + fin_giro_assoc, 2),
            },
            "projecao_anual": {
                "rob_rs": [round(x, 2) for x in rob],
                "cpv_rs": [round(x, 2) for x in cpv_total],
                "lucro_liquido_rs": [round(x, 2) for x in lucro_liquido],
                "saldo_caixa_livre_rs": [round(x, 2) for x in saldo_caixa],
                "peo_rs": [round(x, 2) for x in peo_rs],
                "pef_rs": [round(x, 2) for x in pef_rs],
                "necessidade_giro_rs": [round(x, 2) for x in necessidades_giro],
            },
            "indicadores_viabilidade": {
                "vp_fluxos_descontados_rs": round(vp_fluxos, 2),
                "vpl_liquido_12aa_rs": round(vpl_liquido, 2),
                "tir_interna_6_anos_pct": round(tir_periodo_6y * 100.0, 2),
                "payback_descontado_anos": round(payback_descontado_anos, 2),
            },
            "usos_e_fontes": {
                "usos_total_rs": round(usos_totais, 2),
                "financiamento_fomento_rs": round(fin_total, 2),
                "recursos_terceiros_giro_rs": round(rec_terceiros_giro, 2),
                "recursos_proprios_rs": round(aporte_proprio_total, 2),
                "fontes_total_rs": round(fin_total + rec_terceiros_giro + aporte_proprio_total, 2),
            },
            "enquadramento_e_financiadores": legal.match_financing_lines(
                uf=inp.uf,
                setor=inp.setor,
                possui_inovacao_pdi=inp.possui_inovacao_pdi,
                rob_ano1=rob[0],
            ),
            "auditoria_grafo": {
                "modo_corrigido": inp.corrigir_bugs_planilha_legada,
                "nos_calculados": len(self.nodes),
                "arestas_ativas": len(self.edges),
            },
        }

    @staticmethod
    def _compute_irr(cf: List[float], tol: float = 1e-7, max_iter: int = 200) -> float:
        rate = 0.20
        for _ in range(max_iter):
            npv = sum(c / ((1.0 + rate) ** i) for i, c in enumerate(cf))
            d_npv = sum(-i * c / ((1.0 + rate) ** (i + 1)) for i, c in enumerate(cf) if i > 0)
            if abs(d_npv) < 1e-12:
                break
            new_rate = rate - (npv / d_npv)
            if abs(new_rate - rate) < tol:
                return new_rate
            rate = max(-0.95, new_rate)
        return rate


# ==============================================================================
# 4. DETECTOR DE NÓS FALTANTES (PROTOCOLO HUMAN-IN-THE-LOOP MÍNIMO)
# ==============================================================================

def detect_missing_human_inputs(payload: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Avalia um dicionário parcial de projeto e retorna APENAS os nós-raiz que
    não podem ser inferidos por APIs públicas (CNPJ/IBGE/SEFAZ/Tabelas RFB)
    e precisam ser perguntados ao empreendedor.
    """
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
        if key not in payload or payload[key] in (None, "", [], {}):
            missing.append({"node_id": key, "pergunta_ao_usuario": prompt_question})
    return missing


