"""Testes do gerador de planilhas Excel auditadas (.xlsx)."""

import io
import openpyxl
from fastapi.testclient import TestClient

from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx


def test_generate_viability_xlsx_structure():
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
        obras_civis_total_rs=134221.86,
        maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00,
        capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20,
        preco_materia_prima_kg=1.00,
    )
    dag = FinancialViabilityDAG(inp)
    result = dag.evaluate()

    buffer = generate_viability_xlsx(result, inp)
    assert isinstance(buffer, io.BytesIO)
    assert buffer.getbuffer().nbytes > 1000

    # Carrega com openpyxl e valida as 6 abas
    wb = openpyxl.load_workbook(buffer)
    expected_sheets = [
        "1. Resumo Executivo",
        "2. Usos e Fontes",
        "3. DRE 6 Anos",
        "4. Fluxo de Caixa",
        "5. Cronograma da Dívida",
        "6. Solvência Bancária (ICSD)",
    ]
    for sheet_name in expected_sheets:
        assert sheet_name in wb.sheetnames, f"Aba '{sheet_name}' não encontrada na planilha gerada"

    ws_resumo = wb["1. Resumo Executivo"]
    assert "GOVERNO DO ESTADO DO TOCANTINS" in ws_resumo["A1"].value
    assert ws_resumo["B5"].value == "Duty Indústria de Charque Ltda"

    ws_uf = wb["2. Usos e Fontes"]
    assert ws_uf["B11"].value == "Usos - Fontes = R$ 0,00 (PERFEITO)"


def test_generate_viability_xlsx_legacy_sections():
    """Cobertura das 9 seções do documento legado: abas novas e valores-chave do motor."""
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
        obras_civis_total_rs=134221.86,
        maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00,
        capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20,
        preco_materia_prima_kg=1.00,
    )
    result = FinancialViabilityDAG(inp).evaluate()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)

    expected_sheets = [
        "Capa",
        "Orçamento CAPEX",
        "Quadro Pessoal",
        "3. DRE 6 Anos",
        "Capital de Giro",
        "Embalagem",
        "4. Fluxo de Caixa",
        "Dívida Mensal",
        "TIR Horizonte",
        "Estresse",
    ]
    for sheet_name in expected_sheets:
        assert sheet_name in wb.sheetnames, f"Aba '{sheet_name}' não encontrada na planilha gerada"

    # Capa: programa de fomento, local e razão social
    ws_capa = wb["Capa"]
    capa_vals = {ws_capa.cell(r, 1).value: ws_capa.cell(r, 2).value for r in range(4, 12)}
    assert capa_vals["Programa de Fomento:"] == "FNO"
    assert capa_vals["Proponente / Razão Social:"] == "Duty Indústria de Charque Ltda"
    garantias = [ws_capa.cell(r, 1).value for r in range(13, 20) if ws_capa.cell(r, 1).value]
    assert any("Aval dos sócios" in g for g in garantias)

    # Orçamento CAPEX: total do investimento fixo = valor do motor
    ws_capex = wb["Orçamento CAPEX"]
    capex_map = {}
    for r in range(4, 30):
        label = ws_capex.cell(r, 1).value
        if label:
            capex_map[label] = ws_capex.cell(r, 2).value
    assert capex_map["TOTAL INVESTIMENTO FIXO (CAPEX)"] == result["resumo_investimento"]["inv_fixo_total_rs"]

    # Quadro Pessoal: folha direta anual presente
    ws_pes = wb["Quadro Pessoal"]
    pes_map = {ws_pes.cell(r, 1).value: ws_pes.cell(r, 2).value for r in range(4, 20) if ws_pes.cell(r, 1).value}
    assert pes_map["Mão de Obra Direta (MOD)"] == result["detalhamento_pessoal"]["folha_direta_anual_rs"]

    # DRE: receita líquida ano 1 = valor do motor (numérico, não string)
    ws_dre = wb["3. DRE 6 Anos"]
    dre_map = {ws_dre.cell(r, 1).value: ws_dre.cell(r, 2).value for r in range(4, 16) if ws_dre.cell(r, 1).value}
    rol = dre_map["(=) Receita Operacional Líquida (ROL)"]
    assert isinstance(rol, (int, float))
    assert rol == result["dre_detalhada"]["receita_liquida_rs"][0]

    # Capital de Giro: NCG ano 1 = projeção do motor
    ws_cg = wb["Capital de Giro"]
    cg_map = {ws_cg.cell(r, 1).value: ws_cg.cell(r, 2).value for r in range(4, 20) if ws_cg.cell(r, 1).value}
    assert cg_map["Necessidade de Capital de Giro (NCG)"] == result["projecao_anual"]["necessidade_giro_rs"][0]

    # Embalagem: custo total ano 1 = valor do motor
    ws_emb = wb["Embalagem"]
    emb_map = {ws_emb.cell(r, 1).value: ws_emb.cell(r, 2).value for r in range(4, 10) if ws_emb.cell(r, 1).value}
    assert emb_map["CUSTO TOTAL DE EMBALAGEM"] == result["embalagem_detalhada"]["custo_total_rs"][0]

    # Fluxo de Caixa: saldo líquido ano 1 + PEO presente
    ws_fc = wb["4. Fluxo de Caixa"]
    fc_map = {ws_fc.cell(r, 1).value: ws_fc.cell(r, 2).value for r in range(4, 32) if ws_fc.cell(r, 1).value}
    assert fc_map["(=) Saldo de Caixa Líquido Anual"] == result["fluxo_caixa_detalhado"]["saldo_caixa_liquido_anual_rs"][0]
    assert fc_map["Ponto de Equilíbrio Operacional — PEO (R$)"] == result["projecao_anual"]["peo_rs"][0]

    # Dívida Mensal: 72 meses e saldo final zerado
    ws_dm = wb["Dívida Mensal"]
    assert ws_dm.cell(4, 1).value == 1
    assert ws_dm.cell(75, 1).value == 72
    assert ws_dm.cell(75, 6).value == result["cronograma_mensal_divida"][-1]["saldo_devedor_rs"]

    # TIR Horizonte: 4 horizontes e TIR anual 6a coerente com o motor
    ws_tir = wb["TIR Horizonte"]
    horizontes = [ws_tir.cell(r, 1).value for r in range(4, 8)]
    assert horizontes == [3, 4, 5, 6]
    tir_6a_sheet = ws_tir.cell(7, 3).value
    tir_6a_engine = result["indicadores_viabilidade"]["tir_por_horizonte"][3]["tir_anual_pct"] / 100.0
    assert abs(tir_6a_sheet - tir_6a_engine) < 1e-4

    # Estresse: cenário receita_-10pct com VPL do motor
    ws_est = wb["Estresse"]
    est_map = {ws_est.cell(r, 1).value: ws_est.cell(r, 2).value for r in range(4, 10) if ws_est.cell(r, 1).value}
    assert est_map["Queda de 10% na receita (preço de venda)"] == result["analise_estresse"]["receita_-10pct"]["vpl_liquido_rs"]


def test_api_export_xlsx_endpoint():
    client = TestClient(app)
    payload = {
        "inputs": {
            "razao_social": "Frigorífico Norte Ltda",
            "municipio": "Araguaína",
            "obras_civis_total_rs": 100000.0,
            "maquinas_equipamentos_total_rs": 50000.0,
            "moveis_utensilios_total_rs": 10000.0,
            "capacidade_instalada_anual_kg": 500000.0,
            "preco_venda_principal_kg": 5.0,
            "preco_materia_prima_kg": 2.0,
        }
    }
    response = client.post("/projects/export/xlsx", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert len(response.content) > 1000


def test_xlsx_usos_fontes_split_real_fno():
    """O split Financiamento/Próprio deve usar pct_financiamento_fomento real (0.80),
    não 70/30 hardcoded — auditoria M44."""
    inp = MinimumViableProjectInputs(
        razao_social="Teste FNO", municipio="Palmas",
        obras_civis_total_rs=100000.0, maquinas_equipamentos_total_rs=50000.0,
        moveis_utensilios_total_rs=10000.0, capacidade_instalada_anual_kg=500000.0,
        preco_venda_principal_kg=5.0, preco_materia_prima_kg=2.0,
        pct_financiamento_fomento=0.80,
    )
    result = FinancialViabilityDAG(inp).evaluate()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    ws = wb["2. Usos e Fontes"]
    # Linha 4 = Obras Civis: col C = financiamento = 80% de 100000
    assert abs(ws.cell(row=4, column=3).value - 80000.0) < 0.01
    assert abs(ws.cell(row=4, column=4).value - 20000.0) < 0.01
    # TOTAL linha: col C soma == financiamento total do motor
    total_row = 9
    for r in range(4, 12):
        if ws.cell(row=r, column=1).value == "TOTAL DOS USOS DO PROJETO":
            total_row = r
    finan = result["usos_e_fontes"]["financiamento_fomento_rs"]
    assert abs(ws.cell(row=total_row, column=3).value - finan) < 1.0


def test_xlsx_parecer_condicional_vpl_negativo():
    """VPL < 0 é dito como tal, sem emoji e sem parecer que não é nosso (auditoria M44)."""
    inp = MinimumViableProjectInputs(
        razao_social="Teste Inviável", municipio="Palmas",
        obras_civis_total_rs=900000.0, maquinas_equipamentos_total_rs=800000.0,
        moveis_utensilios_total_rs=100000.0, capacidade_instalada_anual_kg=100000.0,
        preco_venda_principal_kg=0.50, preco_materia_prima_kg=5.0,
    )
    result = FinancialViabilityDAG(inp).evaluate()
    if result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] < 0:
        buffer = generate_viability_xlsx(result, inp)
        wb = openpyxl.load_workbook(buffer)
        ws = wb["1. Resumo Executivo"]
        textos = [
            str(ws.cell(row=r, column=c).value)
            for r in range(1, 60) for c in range(1, 8)
            if ws.cell(row=r, column=c).value
        ]
        parecer = " ".join(textos)
        assert "abaixo do ponto de corte para viabilidade" in parecer and "NEGATIVO" in textos
        assert "NÃO É PARECER DO BANCO" in parecer
        assert "✅" not in parecer and "FAVORÁVEL" not in parecer


def test_xlsx_icms_st_consultivo_block():
    """Bloco 'ICMS-ST (Consultivo)' é emitido na aba Capital de Giro apenas
    quando aplicar_icms_st=True (opt-in; sem efeito no baseline)."""
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda", municipio="Palmas",
        aplicar_icms_st=True, pct_vendas_interestaduais=0.30,
    )
    result = FinancialViabilityDAG(inp).evaluate()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    ws = wb["Capital de Giro"]

    rotulos = {
        str(ws.cell(row=r, column=1).value): r
        for r in range(1, ws.max_row + 1)
        if ws.cell(row=r, column=1).value
    }
    assert any("ICMS SUBSTITUIÇÃO TRIBUTÁRIA" in rotulo for rotulo in rotulos)

    st = result["icms_st"]
    for rotulo, key in [
        ("ROB Interestadual (outros UFs)", "rob_interestadual_rs"),
        ("Base ST — PVPA (receita × (1 + MVA))", "base_st_rs"),
        ("(-) ICMS Próprio Interestadual", "icms_proprio_interestadual_rs"),
        ("ICMS-ST Devido (base × alíquota interna)", "icms_st_devido_rs"),
        ("(=) ICMS-ST a Recolher (piso zero)", "icms_st_a_recolher_rs"),
    ]:
        assert rotulo in rotulos, f"Linha '{rotulo}' ausente na aba Capital de Giro"
        r = rotulos[rotulo]
        for i, v in enumerate(st[key]):
            assert abs(ws.cell(row=r, column=2 + i).value - v) < 0.01

    # Nota consultiva (observacao do motor) presente no rodapé do bloco
    textos = [
        str(ws.cell(row=r, column=1).value)
        for r in range(1, ws.max_row + 1)
        if ws.cell(row=r, column=1).value
    ]
    assert any("MVA ajustada" in t for t in textos)
    assert any(t.startswith("Nota:") and "consultivo" in t.lower() for t in textos)

    # Sem a flag o bloco não é emitido
    buffer_off = generate_viability_xlsx(*_default_result_inputs())
    wb_off = openpyxl.load_workbook(buffer_off)
    ws_off = wb_off["Capital de Giro"]
    rotulos_off = [
        str(ws_off.cell(row=r, column=1).value)
        for r in range(1, ws_off.max_row + 1)
        if ws_off.cell(row=r, column=1).value
    ]
    assert not any("ICMS SUBSTITUIÇÃO TRIBUTÁRIA" in t for t in rotulos_off)
    assert "(=) ICMS-ST a Recolher (piso zero)" not in rotulos_off


def _default_result_inputs():
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda", municipio="Palmas",
    )
    return FinancialViabilityDAG(inp).evaluate(), inp


def test_xlsx_piso_dscr_politica():
    """Coluna 'Piso Mínimo' na aba ICSD deve refletir dscr_minimo_politica (1.30), não 1.20x."""
    inp = MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda", municipio="Palmas",
        obras_civis_total_rs=134221.86, maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00, capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20, preco_materia_prima_kg=1.10,
    )
    result = FinancialViabilityDAG(inp).evaluate()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    ws = wb["6. Solvência Bancária (ICSD)"]
    pisos = [ws.cell(row=r, column=3).value for r in range(4, 12)]
    assert all(p == "1.30x" for p in pisos if p)


def test_xlsx_tributos_auditoria_sheet():
    """Aba 'Tributos & Auditoria': matriz anual do comparativo de regimes
    (analise_regime_tributario), key-values da Reforma do Consumo e escalares
    da auditoria_grafo — com guarda quando os blocos estão vazios."""
    result, inp = _default_result_inputs()
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    assert "Tributos & Auditoria" in wb.sheetnames
    ws = wb["Tributos & Auditoria"]

    rotulos = {
        str(ws.cell(row=r, column=1).value): r
        for r in range(1, ws.max_row + 1)
        if ws.cell(row=r, column=1).value
    }

    # Matriz anual: séries de IRPJ+CSLL por regime == valores do motor
    art = result["analise_regime_tributario"]
    for rotulo, key in [
        ("IRPJ+CSLL — Regime Efetivo do Fluxo de Caixa", "irpj_csll_efetivo_rs"),
        ("IRPJ+CSLL — Referência da Planilha Legada", "carga_ir_csll_referencia_legado_rs"),
        ("IRPJ+CSLL — Lucro Real", "irpj_csll_lucro_real_rs"),
        ("IRPJ+CSLL — Lucro Presumido", "irpj_csll_lucro_presumido_rs"),
        ("DAS — Simples Nacional (Anexo II)", "das_simples_anexo_ii_rs"),
    ]:
        assert rotulo in rotulos, f"Linha '{rotulo}' ausente na aba Tributos & Auditoria"
        r = rotulos[rotulo]
        for i, v in enumerate(art[key]):
            assert abs(ws.cell(row=r, column=2 + i).value - v) < 0.01

    # Alíquota efetiva do Simples gravada como fração (formato %)
    r_aliq = rotulos["Alíquota Efetiva do Simples (% s/ RBT)"]
    assert abs(
        ws.cell(row=r_aliq, column=2).value
        - art["simples_anexo_ii_aliquota_efetiva_pct"][0] / 100.0
    ) < 1e-4

    # Key-values da Reforma Tributária do Consumo
    rt = result["reforma_tributaria_consumo"]
    r_carga = rotulos["Carga sobre consumo atual (% da ROB)"]
    assert abs(ws.cell(row=r_carga, column=2).value - rt["carga_consumo_atual_pct_rob"] / 100.0) < 1e-4
    r_iva = rotulos["Carga estimada do IVA dual (% da ROB)"]
    assert abs(ws.cell(row=r_iva, column=2).value - rt["carga_iva_dual_estimada_pct"] / 100.0) < 1e-4
    assert any("Cronograma de transição" in rotulo for rotulo in rotulos)

    # Key-values escalares da auditoria do grafo
    aud = result["auditoria_grafo"]
    assert ws.cell(row=rotulos["Método de desconto da TMA"], column=2).value == aud["metodo_tma"]
    assert abs(
        ws.cell(row=rotulos["TMA efetiva (% a.a.)"], column=2).value - aud["tma_efetiva_aa"]
    ) < 1e-6
    assert ws.cell(row=rotulos["Regime tributário efetivo"], column=2).value == aud["regime_tributario_efetivo"]
    assert ws.cell(row=rotulos["Regime de consumo efetivo"], column=2).value == aud["regime_consumo_efetivo"]

    # Guarda: sem os três blocos a aba não é criada
    buffer_vazio = generate_viability_xlsx({}, inp)
    wb_vazio = openpyxl.load_workbook(buffer_vazio)
    assert "Tributos & Auditoria" not in wb_vazio.sheetnames
