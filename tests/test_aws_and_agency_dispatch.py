"""Testes para o Agent Toolkit for AWS / Amazon Bedrock Governance ($200 USD FinOps)
e para o módulo de Revisão Trabalhista, Cofre de Acúmulo de Arquivos Obrigatórios,
4 Minutas por Entidade (incluindo Termo Tripartite Unitins/UFT/FAPTO/SICS) e
Despacho Preparado para Agências Competentes (Fechamento do Ciclo da Tabela Inicial).
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import openpyxl
from fastapi.testclient import TestClient

from src import aws_bedrock, despacho_agencia, documents, export_pacote, export_xlsx
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

client = TestClient(app)


def test_aws_governance_status_endpoint():
    resp = client.get("/aws/governance-status")
    assert resp.status_code == 200
    data = resp.json()

    tk = data["agent_toolkit"]
    assert tk["configured"] is True
    assert tk["experience"] == "new_aws_experience_project"
    assert tk["selected_region"] == "sa-east-1"
    assert tk["profile_name"] == "desenvolveto-aws"

    finops = data["finops_budget_200usd"]
    assert finops["budget_total_usd"] == 200.0
    total_allocated = sum(item["orcamento_usd"] for item in finops["allocations"])
    assert total_allocated == 200.0

    roster_names = {r["service"] for r in data["dokploy_production_roster"]}
    assert {"desenvolveto-prod", "desenvolveto-core-java", "obsidian-livesync"} <= roster_names


def test_sigv4_headers_deterministic():
    hdrs = aws_bedrock._sign_sigv4_headers(
        method="POST",
        url="https://bedrock-runtime.sa-east-1.amazonaws.com/model/amazon.nova-lite-v1:0/converse",
        headers={"Content-Type": "application/json"},
        body=b'{"messages":[]}',
        region="sa-east-1",
        service="bedrock",
        access_key="AKIAIOSFODNN7EXAMPLE",
        secret_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
    )
    assert "Authorization" in hdrs
    assert hdrs["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKIAIOSFODNN7EXAMPLE/")
    assert "sa-east-1/bedrock/aws4_request" in hdrs["Authorization"]
    assert "X-Amz-Date" in hdrs


def test_agency_dispatch_direct_json_and_md():
    payload = {
        "inputs": {
            "razao_social": "Agroindústria Cerrado Tocantinense Ltda",
            "cnpj_ou_cpf": "12.345.678/0001-99",
            "municipio": "Araguaína",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Charque Bovino Embalado",
            "regime_tributario": "simples_nacional",
            "encargos_sociais_pct": 0.68,
        }
    }
    resp = client.post("/projects/agency-dispatch", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    # 1. Revisão trabalhista, simulação CLT e otimização de encargos no Simples Nacional
    trab = data["revisao_plano_e_processos_trabalhistas"]
    assert trab["empregos_diretos_formais"] >= 1
    assert trab["empregos_indiretos_estimados_to1993"] >= 1
    codigos_obrig = {o["codigo"] for o in trab["obrigacoes_trabalhistas"]}
    assert {"CNDT_TST", "CRF_FGTS", "CND_RFB_INSS", "QUADRO_PESSOAL_ENCARGOS", "SST_E_TRABALHO_DIGNO"} == codigos_obrig
    assert any("Simples Nacional" in p["eixo"] for p in trab["pontos_revisao_plano"])

    sim_otim = trab["simulacao_otimizacao_trabalhista"]
    assert sim_otim["regime_avaliado"] == "simples_nacional"
    assert sim_otim["economia_ou_ajuste_anual_caixa_rs"] > 0
    assert len(sim_otim["checklist_prevencao_passivo_trabalhista"]) == 5

    # 2. Cofre de acúmulo de arquivos obrigatórios
    cofre = data["cofre_acumulo_arquivos_obrigatorios"]
    assert cofre["total_ja_acumulados"] >= 3
    assert cofre["total_emissao_imediata_digital"] >= 3
    assert 0 < cofre["indice_acumulo_pct"] <= 100

    # 3. Roteiro regionalizado de agências competentes (Araguaína -> Polo Norte)
    agencias = data["roteiro_agencias_competentes"]
    assert len(agencias) == 4
    assert "Araguaína" in agencias[-1]["entidade_competente"]

    # 4. 4 Minutas específicas por entidade (incluindo Termo Tripartite Unitins/UFT/FAPTO/SICS)
    despachos_ent = data["despachos_por_entidade"]
    assert len(despachos_ent) == 4
    ids_desp = {d["id"] for d in despachos_ent}
    assert "DESPACHO_03_TRIPARTITE_TOCANTINS_2045" in ids_desp
    assert "DESPACHO_04_AGENCIA_FINANCEIRA_PROTOCOLO" in ids_desp

    # 5. Fechamento do ciclo da Tabela Inicial (1993 -> 2026 -> 2045)
    ciclo = data["fechamento_ciclo_tabela_inicial"]
    assert ciclo["total_etapas"] == 5
    assert ciclo["etapas_concluidas"] >= 3

    # 6. Formato Markdown com canhoto de protocolo presencial e Termo Tripartite
    resp_md = client.post("/projects/agency-dispatch?formato=md", json=payload)
    assert resp_md.status_code == 200
    md_text = resp_md.text
    assert "DESPACHO EXECUTIVO DE ENCAMINHAMENTO À AGÊNCIA COMPETENTE" in md_text
    assert "TERMO DE CHANCELAMENTO TÉCNICO-EXTENSIONISTA — TOCANTINS 2045" in md_text
    assert "CANHOTO DE PROTOCOLO PRESENCIAL" in md_text
    assert "Agência BASA Araguaína" in md_text


def test_export_pacote_xlsx_and_definitivo_include_agency_dispatch():
    inp = MinimumViableProjectInputs()
    kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)

    # ZIP pacote
    blob = export_pacote.build_pacote_zip(kpis, inp, meta={"project_id": "proj-123"})
    with zipfile.ZipFile(io.BytesIO(blob), "r") as zf:
        names = set(zf.namelist())
        assert "00_REVISAO_BANCARIA/Parecer_Pre_Protocolo.md" in names
        assert "00_REVISAO_BANCARIA/Despacho_Preparado_Agencia_Competente.md" in names
        content = zf.read("00_REVISAO_BANCARIA/Despacho_Preparado_Agencia_Competente.md").decode("utf-8")
        assert "CANHOTO DE PROTOCOLO PRESENCIAL" in content
        assert "DESPACHO_03_TRIPARTITE_TOCANTINS_2045" in content

    # XLSX aba Despacho Agencias
    xlsx_buf = export_xlsx.generate_viability_xlsx(kpis, inp)
    wb = openpyxl.load_workbook(xlsx_buf)
    assert "Despacho Agencias" in wb.sheetnames

    # HTML Projeto Definitivo preserva seção 26 Auditoria do Grafo e adiciona seção 27
    html_def = documents.render_projeto_definitivo(kpis, inp)
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html_def
    assert '<h2><span class="sec-num">27.</span> Revisão Trabalhista, Cofre de Arquivos e Despacho para Agências</h2>' in html_def


def test_cloudformation_and_provision_script_exist():
    root = Path(__file__).resolve().parent.parent
    cfn = root / "infra" / "aws" / "cloudformation-desenvolveto-sa-east-1.yaml"
    sh = root / "scripts" / "aws" / "provision_budget_and_bedrock.sh"
    assert cfn.exists()
    assert sh.exists()
    cfn_text = cfn.read_text(encoding="utf-8")
    assert "AWS::S3::Bucket" in cfn_text
    assert "AWS::Bedrock::Guardrail" in cfn_text
    assert "AWS::Budgets::Budget" in cfn_text


def test_task_tier_routing_and_run_e2e_cycle_endpoint(monkeypatch):
    # Verifica matriz de roteamento inteligente por complexidade
    gov = client.get("/aws/governance-status").json()["bedrock_governance"]
    assert gov["primary_model"] == "mistral.mistral-large-3-675b-instruct"
    matrix = gov["task_routing_matrix"]
    assert matrix["reasoning"][0] == "mistral.mistral-large-3-675b-instruct"
    assert matrix["extraction"][0] == "deepseek.v3.2"
    assert matrix["vision"][0] == "qwen.qwen3-vl-235b-a22b"
    assert matrix["deep_audit"][0] == "global.anthropic.claude-sonnet-4-6"

    # Executa o ciclo ponta a ponta paralelo (offline determinístico quando AWS_BEDROCK_ENABLED ausente)
    monkeypatch.delenv("AWS_BEDROCK_ENABLED", raising=False)
    resp = client.post(
        "/projects/run-e2e-cycle",
        json={
            "transcript": "produzo 500 kg de queijo por mes em Palmas e vendo a 30 reais o quilo",
            "inputs": {"razao_social": "Laticínio Serra do Estrondo Ltda", "cnpj_ou_cpf": "12.345.678/0001-99"},
            "archive_s3": False,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "COMPLETED_E2E"
    assert body["dossie_zip_size_bytes"] > 10000
    assert body["resumo_projeto"]["municipio"] == "Palmas"
    assert body["preset_anchoring"]["matched"] is True
    assert body["preset_anchoring"]["preset_id"] == "queijo_coalho"
    assert body["resumo_projeto"]["vpl_rs"] > 0
    assert len(body["despachos_por_entidade"]) == 4
    assert "total_wall_clock_ms" in body["timings_ms"]


def test_bodmer_dscr_cushion_and_batch_anexos_analysis(monkeypatch):
    from src import anexo_analise, credit_review, processos

    # 1. Folga de Caixa Tolerável de Bodmer no Golden Master (DSCR_min = 2.97 -> 66.33%)
    inp = MinimumViableProjectInputs()
    kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    rev = credit_review.build_credit_review(kpis, inp)
    pkg = despacho_agencia.build_agency_dispatch_package(kpis, inp)
    assert rev["resumo"]["folga_caixa_toleravel_bodmer_pct"] == 66.33
    assert pkg["resumo_projeto"]["folga_caixa_toleravel_bodmer_pct"] == 66.33
    assert "Folga de Caixa Tolerável Bodmer: 66.33%" in pkg["minuta_despacho_agencia_md"]

    # 2. Análise paralela em lote de anexos do processo (pula já analisados, analisa pendentes)
    class FakeClient:
        def __init__(self):
            self.anexos = [
                {"id": "a1", "processo_id": "p1", "nome_arquivo": "cndt.txt", "mime": "text/plain", "storage_path": "p1/cndt.txt", "doc_id": None, "analise": None},
                {"id": "a2", "processo_id": "p1", "nome_arquivo": "crf.txt", "mime": "text/plain", "storage_path": "p1/crf.txt", "doc_id": "fno_basa:certidao_de_regularidade_do_fgts_crf", "analise": {"analisado_em": "2026-11-16T00:00:00Z"}},
            ]
            self.movs = []

        def select(self, table, params=None):
            if table == "processos":
                return [{"id": "p1", "project_id": "proj1"}]
            if table == "projects":
                return [{"id": "proj1", "mvps_inputs": {"cnpj_ou_cpf": "12345678000199"}, "calculated_kpis": kpis, "documentacao_status": {}}]
            if table == "processo_anexos":
                if params and "id" in params:
                    aid = params["id"].replace("eq.", "")
                    return [a for a in self.anexos if a["id"] == aid]
                return list(self.anexos)
            return []

        def update(self, table, match, values):
            return [values]

        def insert(self, table, values):
            self.movs.append(values)
            return [values]

    monkeypatch.setattr(processos, "download_anexo", lambda anexo, token=None: b"Certidao Negativa de Debitos Trabalhistas TST CNPJ 12.345.678/0001-99")
    monkeypatch.setattr(
        anexo_analise,
        "_classificar_texto",
        lambda txt, docs, nome: (
            {
                "doc_id_sugerido": docs[0]["doc_id"],
                "tipo_documento": "CNDT",
                "confianca": 0.92,
                "campos": {"cnpj": "12345678000199", "data_validade": "2027-05-01"},
                "inconsistencias": [],
            },
            "bedrock:deepseek.v3.2",
        ),
    )

    fc = FakeClient()
    lote = anexo_analise.analisar_lote_anexos(fc, "p1", autor="operador@to.gov.br", forcar=False)
    assert lote["total_anexos"] == 2
    assert lote["analisados_agora"] == 1
    assert lote["pulados_ja_analisados"] == 1
    assert lote["auto_vinculados"] == 1
    assert lote["com_inconsistencia"] == 0


def test_expiry_window_guard_15_days_non_blocking():
    from datetime import timedelta
    from src import anexo_analise, datas

    vence_em_7d = (datas.hoje() + timedelta(days=7)).isoformat()
    analise = {
        "campos": {"cnpj": "12345678000199", "data_validade": vence_em_7d},
        "inconsistencias": [],
    }
    anexo_analise._regras_deterministicas(analise, {"mvps_inputs": {"cnpj_ou_cpf": "12.345.678/0001-99"}})
    # Não bloqueia como vencido, mas gera aviso preventivo de renovação para o comitê
    assert analise["inconsistencias"] == []
    assert analise["dias_ate_vencimento"] == 7
    assert len(analise["avisos_renovacao"]) == 1
    assert "7 dia(s)" in analise["avisos_renovacao"][0]


def test_agency_dispatch_whatsapp_summary_format():
    resp = client.post("/projects/agency-dispatch?formato=whatsapp", json={"inputs": {}})
    assert resp.status_code == 200
    assert "text/plain" in resp.headers.get("content-type", "")
    txt = resp.text
    assert "ROTEIRO DO PORTADOR — DESENVOLVE TO" in txt
    assert "Usos ≡ Fontes" in txt
    assert "PASSO A PASSO NAS AGÊNCIAS COMPETENTES" in txt
    assert "Folga Bodmer: 66.3%" in txt


def test_solvency_stress_sensitivity_in_agency_dispatch():
    resp = client.post("/projects/agency-dispatch", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    sens = data["revisao_plano_e_processos_trabalhistas"]["sensibilidade_solvencia_estresse"]
    assert sens["piso_dscr_politica"] == 1.3
    assert sens["base"]["dscr_min"] == 2.97
    assert sens["base"]["folga_bodmer_pct"] == 66.33
    assert "receita_-10pct" in sens["cenarios"]
    assert "mp_+10pct" in sens["cenarios"]
    # Na indústria de charque (margem estreita e 80% de custo de carne in natura),
    # choque de -10% no preço de venda reduz o DSCR abaixo de 1.30x e aciona o
    # alerta preventivo de estresse de solvência para o comitê:
    assert sens["cenarios"]["receita_-10pct"]["atende_piso_bancario"] is False
    assert sens["resiliente_todos_choques"] is False
    assert "DSCR" in sens["diagnostico_comite"]
    eixos = [p["eixo"] for p in data["revisao_plano_e_processos_trabalhistas"]["pontos_revisao_plano"]]
    assert any("Estresse de Solvência" in e for e in eixos)
    # Score de prontidão para protocolo bancário (M120):
    sc = data["score_prontidao_protocolo"]
    assert sc["pilares"]["fechamento_contabil_e_vpl_25"] == 25.0
    assert sc["pilares"]["solvencia_dscr_bodmer_25"] == 25.0
    assert sc["score_0_100"] >= 60.0
    assert sc["faixa_prontidao"] in (
        "APTO_COM_EMISSAO_DIGITAL_DE_CERTIDOES",
        "PRONTO_PARA_PROTOCOLO_IMEDIATO",
    )


def test_cobertura_garantias_bancarias_fno_130pct_and_fundo_garantidor():
    from src import despacho_agencia
    from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

    inp_base = MinimumViableProjectInputs()
    kpis_base = FinancialViabilityDAG(inp_base).evaluate(include_stress=False)
    gar_base = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_base, kpis_base)

    assert gar_base["financiamento_pleiteado_rs"] == 224900.92
    assert gar_base["composicao_garantias_reais"]["imovel_terreno_obras_total_rs"] == 152221.86
    assert gar_base["composicao_garantias_reais"]["alienacao_maquinas_equipamentos_total_rs"] == 78623.50
    assert gar_base["garantias_reais_totais_rs"] == 230845.36
    assert gar_base["piso_normativo_fno_basa_pct"] == 130.0
    assert gar_base["garantia_minima_exigida_130pct_rs"] == 292371.20
    assert gar_base["indice_cobertura_garantias_pct"] == 102.64
    assert gar_base["atende_piso_130pct"] is False
    assert gar_base["exige_aval_fundo_garantidor"] is True
    assert gar_base["hiato_garantia_real_rs"] == 61525.84
    assert gar_base["status_cobertura"] == "EXIGE_AVAL_COMPLEMENTAR_FUNDO_GARANTIDOR"

    fg = gar_base["fundo_garantidor_complementar"]
    assert fg["exigido"] is True
    assert fg["cobertura_maxima_normativa_pct"] == 80.0
    assert fg["aval_complementar_recomendado_rs"] == 61525.84
    assert fg["indice_cobertura_combinada_pct"] == 130.0
    codigos_fg = {op["codigo"] for op in fg["opcoes_fundos_garantidores"]}
    assert {"FGI_BNDES", "FAMPE_SEBRAE", "FGO_PRONAMPE"} == codigos_fg

    pkg = despacho_agencia.build_agency_dispatch_package(kpis_base, inp_base)
    assert "cobertura_garantias_bancarias" in pkg
    assert pkg["cobertura_garantias_bancarias"]["indice_cobertura_garantias_pct"] == 102.64
    assert "102.64%" in pkg["minuta_despacho_agencia_md"]

    inp_forte = MinimumViableProjectInputs(terreno_realizado_rs=120_000.0)
    kpis_forte = FinancialViabilityDAG(inp_forte).evaluate(include_stress=False)
    gar_forte = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp_forte, kpis_forte)

    assert gar_forte["indice_cobertura_garantias_pct"] >= 130.0
    assert gar_forte["atende_piso_130pct"] is True
    assert gar_forte["exige_aval_fundo_garantidor"] is False
    assert gar_forte["hiato_garantia_real_rs"] == 0.0
    assert gar_forte["status_cobertura"] == "SUFICIENTE_GARANTIA_REAL_130PCT"


def test_state_tax_incentives_prosperar_proindustria_in_agency_dispatch():
    payload = {
        "inputs": {
            "razao_social": "Frigorífico e Charqueada Norte Tocantins S.A.",
            "cnpj_ou_cpf": "12.345.678/0001-99",
            "municipio": "Araguatins",
            "uf": "TO",
            "setor": "INDUSTRIA",
            "produto_principal": "Charque Bovino Curado",
        }
    }
    resp = client.post("/projects/agency-dispatch", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert "enquadramento_incentivos_estaduais_to" in data
    inc = data["enquadramento_incentivos_estaduais_to"]
    assert inc["municipio"] == "Araguatins"
    assert inc["uf"] == "TO"
    assert "Baixa Renda" in inc["tipologia_pndr"]
    assert inc["elegivel_incentivo_estadual"] is True
    assert inc["elegivel_proindustria"] is True
    # GAP-01 / DIV-01: PROSPERAR (Lei 1.355/2002) é restrito a Turismo — indústria não é elegível
    assert inc["elegivel_prosperar"] is False
    assert "1.385/2003" in inc["base_legal_proindustria"]
    assert "1.355/2002" in inc["base_legal_prosperar"]
    assert "PROINDÚSTRIA" in inc["programas_elegiveis"]
    assert "PROSPERAR" not in inc["programas_elegiveis"]
    assert inc["aliquota_efetiva_com_proindustria_pct"] == 4.25
    assert inc["economia_icms_anual_estimada_rs"] > 0
    assert "PROINDÚSTRIA" in inc["beneficio_estimado"]
    assert inc["alerta_transicao_ibs_2029_2032"]["periodo_transicao"] == "2029-2032"
    assert inc["incentivo_federal_finam_sudam"]["elegivel"] is False

    desp_01 = next(
        d for d in data["despachos_por_entidade"]
        if d["id"] == "DESPACHO_01_MUNICIPAL_FISCAL_TRABALHISTA"
    )
    assert "SICS-TO" in desp_01["destinatario"]
    assert "PROINDÚSTRIA" in desp_01["finalidade"]
    assert "PROSPERAR" not in desp_01["finalidade"]
    assert "TARE-TO" in desp_01["minuta_texto"]
    assert "1.385/2003" in desp_01["minuta_texto"]
    assert "1.355/2002" not in desp_01["minuta_texto"]
    assert "2029" in desp_01["minuta_texto"] and "2032" in desp_01["minuta_texto"]
    assert inc["tipologia_pndr"] in desp_01["minuta_texto"]


def test_fleuriet_working_capital_cycle_in_agency_dispatch():
    resp = client.post("/projects/agency-dispatch", json={"inputs": {}})
    assert resp.status_code == 200
    data = resp.json()
    cg = data["ciclo_financeiro_capital_giro"]
    assert cg["modelo"].startswith("Fleuriet")
    assert cg["ncg_ano1_rs"] > 0
    assert cg["ncg_maturidade_rs"] >= cg["ncg_ano1_rs"]
    assert cg["financiamento_giro_associado_rs"] > 0
    assert cg["dias_faturamento_cobertos_ano1"] > 0
    assert len(cg["recomendacoes_comite"]) >= 1
    assert "Modelo Fleuriet" in data["minuta_despacho_agencia_md"]


def test_auditoria_prazos_carencia_amortizacao_e_payback_fno():
    from src import despacho_agencia
    from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

    inp_base = MinimumViableProjectInputs()
    kpis_base = FinancialViabilityDAG(inp_base).evaluate(include_stress=False)

    aud = despacho_agencia.auditar_prazos_carencia_e_payback(inp_base, kpis_base)
    assert aud["carencia_meses"] == 12.0
    assert aud["carencia_anos"] == 1.0
    assert aud["prazo_amortizacao_meses"] == 60.0
    assert aud["prazo_total_financiamento_anos"] == 6.0
    assert aud["atinge_70pct_no_horizonte"] is True
    assert aud["ano_atinge_70pct"] == 3
    assert aud["meses_ate_70pct"] == 36.0
    assert aud["carencia_cobre_rampup_70pct"] is False
    assert aud["hiato_carencia_rampup_meses"] == 24.0
    assert aud["payback_dentro_prazo_financiamento"] is True
    assert aud["folga_quitacao_anos"] > 0.0
    assert aud["status_auditoria_prazos"] == "ATENCAO_CARENCIA_CURTA_OU_FOLGA_ESTREITA"
    assert len(aud["recomendacoes_carta_consulta"]) >= 2

    inp_dict = {
        "carencia_meses": 36,
        "prazo_amortizacao_meses": 60,
        "curva_ocupacao_capacidade": [0.50, 0.60, 0.70, 0.80, 0.90, 0.90],
    }
    aud_ok = despacho_agencia.auditar_prazos_carencia_e_payback(inp_dict, kpis_base)
    assert aud_ok["carencia_cobre_rampup_70pct"] is True
    assert aud_ok["hiato_carencia_rampup_meses"] == 0.0
    assert aud_ok["prazo_total_financiamento_anos"] == 8.0
    assert aud_ok["status_auditoria_prazos"] == "PRAZOS_EQUILIBRADOS_FNO"

    pkg = despacho_agencia.build_agency_dispatch_package(kpis_base, inp_base)
    assert "auditoria_prazos_carencia_payback" in pkg
    assert "### 2.7 Auditoria de Carência, Amortização FNO e Payback Descontado vs. Ramp-Up" in pkg["minuta_despacho_agencia_md"]


def test_xlsx_despacho_agencias_includes_prontidao_garantias_incentivos_e_fleuriet():
    import openpyxl
    from src import despacho_agencia, export_xlsx
    from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

    inp = MinimumViableProjectInputs()
    kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    pkg = despacho_agencia.build_agency_dispatch_package(kpis, inp)

    xlsx_buf = export_xlsx.generate_viability_xlsx(kpis, inp)
    wb = openpyxl.load_workbook(xlsx_buf)
    assert "Despacho Agencias" in wb.sheetnames

    ws = wb["Despacho Agencias"]
    conteudo = "\n".join(
        str(c.value)
        for row in ws.iter_rows()
        for c in row
        if c.value is not None
    )

    assert "PRONTIDÃO BANCÁRIA, GARANTIAS REAIS, INCENTIVOS TO E CICLO FLEURIET" in conteudo
    sc = pkg["score_prontidao_protocolo"]
    assert f"{sc['score_0_100']:.1f}/100" in conteudo
    assert sc["faixa_prontidao"] in conteudo

    assert "102.64%" in conteudo
    assert "Piso 130%" in conteudo
    assert "FGO" in conteudo and "FGI" in conteudo and "FAMPE" in conteudo

    assert "PROINDÚSTRIA" in conteudo
    assert "TARE-TO" in conteudo
    assert "2029–2032" in conteudo
    assert "Economia ICMS estimada" in conteudo

    cg_fl = pkg["ciclo_financeiro_capital_giro"]
    assert "Ciclo Financeiro Fleuriet" in conteudo
    assert cg_fl["ncg_ano1_fmt"] in conteudo
    assert cg_fl["ncg_maturidade_fmt"] in conteudo
    assert f"{cg_fl['ciclo_financeiro_dias']:.1f} dias" in conteudo










