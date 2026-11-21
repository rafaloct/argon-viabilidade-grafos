package br.gov.to.desenvolve.fco.dto;

import com.fasterxml.jackson.annotation.JsonAlias;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

/**
 * Nós-raiz de entrada do motor FCO/FNO — espelho do MVPS Python
 * ({@code MinimumViableProjectInputs} em {@code src/engine.py}).
 *
 * <p>Todos os campos adicionados no M67 possuem defaults no construtor compacto,
 * de modo que payloads mínimos (ex.: só identificação + CAPEX + capacidade)
 * continuam válidos. Cada componente aceita também o nome snake_case do
 * dicionário Python ({@code mvps_inputs}) via {@link JsonAlias}, para o contrato
 * de shadow/paridade do BFF ({@code src/java_bridge.py}).</p>
 *
 * <p><b>Dual-mode:</b> {@code legacyExcelMode=true} reproduz a planilha legada
 * (Golden Master VPL R$ 457.413,06); {@code legacyExcelMode=false} aplica as
 * correções das 7 anomalias (VPL R$ 417.339,34). O alias Python
 * {@code corrigir_bugs_planilha_legada} (semântica invertida) também é aceito:
 * quando informado, sobrepõe {@code legacyExcelMode}.</p>
 */
public record FcoProjectInputs(
    @JsonAlias("razao_social") String proponenteRazaoSocial,
    @JsonAlias("cnpj_ou_cpf") String cnpjCpf,
    String municipio,
    String uf,
    String setor,
    @JsonAlias("legacy_excel_mode") boolean legacyExcelMode,
    @JsonAlias("terreno_realizado_rs") BigDecimal terrenoRealizado,
    @JsonAlias("obras_civis_total_rs") BigDecimal obrasCivisTotal,
    @JsonAlias("maquinas_equipamentos_total_rs") BigDecimal maquinasEquipamentosTotal,
    @JsonAlias("moveis_utensilios_total_rs") BigDecimal moveisUtensiliosTotal,
    @JsonAlias("capacidade_instalada_anual_kg") BigDecimal capacidadeInstaladaAnualKg,
    @JsonAlias("preco_venda_principal_kg") BigDecimal precoVendaPrincipalKg,
    @JsonAlias("preco_venda_subproduto_kg") BigDecimal precoVendaSubprodutoKg,
    @JsonAlias("coef_materia_prima_por_kg") BigDecimal coefMateriaPrima,
    @JsonAlias("preco_materia_prima_kg") BigDecimal precoMateriaPrimaKg,
    @JsonAlias("coef_mat_secundario_por_kg") BigDecimal coefMaterialSecundario,
    @JsonAlias("preco_mat_secundario_kg") BigDecimal precoMaterialSecundarioKg,
    @JsonAlias("tma_desconto_anual") BigDecimal taxaDescontoTma,
    @JsonAlias("curva_ocupacao_capacidade") List<BigDecimal> curvaOcupacaoCapacidade,

    // ---- M67: paridade de inputs com o MVPS Python (defaults no construtor) ----
    @JsonAlias("corrigir_bugs_planilha_legada") Boolean corrigirBugsPlanilhaLegada,
    @JsonAlias("folha_direta_anual_rs") BigDecimal folhaDiretaAnualRs,
    @JsonAlias("folha_indireta_anual_rs") BigDecimal folhaIndiretaAnualRs,
    @JsonAlias("encargos_sociais_pct") BigDecimal encargosSociaisPct,
    @JsonAlias("pro_labore_mensal_total_rs") BigDecimal proLaboreMensalTotalRs,
    @JsonAlias("aliquota_icms_vendas") BigDecimal aliquotaIcmsVendas,
    @JsonAlias("aliquota_pis_cofins_vendas") BigDecimal aliquotaPisCofinsVendas,
    @JsonAlias("pct_financiamento_fomento") BigDecimal pctFinanciamentoFomento,
    @JsonAlias("pct_capital_giro_associado") BigDecimal pctCapitalGiroAssociado,
    @JsonAlias("taxa_elaboracao_projeto_pct_fin") BigDecimal taxaElaboracaoProjetoPctFin,
    @JsonAlias("taxa_juros_anual_pos_carencia") BigDecimal taxaJurosAnualPosCarencia,
    @JsonAlias("pct_vendas_a_prazo") BigDecimal pctVendasAPrazo,
    @JsonAlias("prazo_medio_vendas_dias") BigDecimal prazoMedioVendasDias,
    @JsonAlias("prazo_estoque_mp_dias") BigDecimal prazoEstoqueMpDias,
    @JsonAlias("prazo_estoque_ms_dias") BigDecimal prazoEstoqueMsDias,
    @JsonAlias("prazo_estoque_pa_dias") BigDecimal prazoEstoquePaDias,
    @JsonAlias("prazo_caixa_minimo_dias") BigDecimal prazoCaixaMinimoDias,
    @JsonAlias("prazo_fornecedores_dias") BigDecimal prazoFornecedoresDias,
    @JsonAlias("pct_rob_desconto_duplicatas") BigDecimal pctRobDescontoDuplicatas,
    @JsonAlias("prazo_desconto_duplicatas_dias") BigDecimal prazoDescontoDuplicatasDias,
    @JsonAlias("outros_indiretos_adicionais_anual_rs") BigDecimal outrosIndiretosAdicionaisAnualRs,
    @JsonAlias("consumo_energia_cap_plena_kwh") BigDecimal consumoEnergiaCapPlenaKwh,
    @JsonAlias("tarifa_energia_kwh") BigDecimal tarifaEnergiaKwh,
    @JsonAlias("aliquota_icms_energia") BigDecimal aliquotaIcmsEnergia,

    // CAPEX adicional / pré-operacional (M30 do motor Python)
    @JsonAlias("veiculo_total_rs") BigDecimal veiculoTotalRs,
    @JsonAlias("instalacoes_total_rs") BigDecimal instalacoesTotalRs,
    @JsonAlias("montagem_engenharia_total_rs") BigDecimal montagemEngenhariaTotalRs,
    @JsonAlias("ensaios_operacionais_total_rs") BigDecimal ensaiosOperacionaisTotalRs,
    @JsonAlias("treinamento_total_rs") BigDecimal treinamentoTotalRs,

    // Orçamento discriminado (itens derivam os totais agregados quando presentes)
    @JsonAlias("itens_investimento") List<Map<String, Object>> itensInvestimento,
    @JsonAlias("quadro_pessoal") List<Map<String, Object>> quadroPessoal,

    // Opt-ins e política de crédito
    @JsonAlias("csll_em_caixa") boolean csllEmCaixa,
    @JsonAlias("dscr_minimo_politica") BigDecimal dscrMinimoPolitica,

    // Capa do documento (pass-through para capa_documento)
    @JsonAlias("programa_fomento") String programaFomento,
    @JsonAlias("local_documento") String localDocumento,
    @JsonAlias("data_documento") String dataDocumento,
    @JsonAlias("garantias_oferecidas") List<String> garantiasOferecidas,

    // ---- M68: produto, PD&I e cesta básica (reforma tributária LC 214/2025) ----
    @JsonAlias("produto_principal") String produtoPrincipal,
    @JsonAlias("subproduto_nome") String subprodutoNome,
    @JsonAlias("produto_cesta_basica") Boolean produtoCestaBasica,
    @JsonAlias("aliquota_referencia_iva") BigDecimal aliquotaReferenciaIva,
    @JsonAlias("possui_inovacao_pdi") boolean possuiInovacaoPdi,

    // ---- M68: modos de cálculo efetivos (M28 do motor Python) ----
    // regime_tributario: legado | lucro_real | lucro_presumido | simples_anexo_ii
    @JsonAlias("regime_tributario") String regimeTributario,
    // regime_consumo: legado (ICMS+PIS/COFINS) | iva_dual (IBS+CBS cenário 2033)
    @JsonAlias("regime_consumo") String regimeConsumo,

    // ---- M68: apuração detalhada do ICMS (opt-in L7 — CIAP 48 avos) ----
    @JsonAlias("icms_credito_detalhado") boolean icmsCreditoDetalhado,
    @JsonAlias("aliquota_icms_compras") BigDecimal aliquotaIcmsCompras,
    @JsonAlias("capex_gera_credito_icms_pct") BigDecimal capexGeraCreditoIcmsPct,

    // ---- M68: ICMS Substituição Tributária + diferencial interestadual ----
    @JsonAlias("cnae_principal") String cnaePrincipal,
    @JsonAlias("pct_vendas_interestaduais") BigDecimal pctVendasInterestaduais,
    @JsonAlias("aplicar_icms_st") boolean aplicarIcmsSt,
    @JsonAlias("mva_ajustada_pct") BigDecimal mvaAjustadaPct,
    @JsonAlias("aliquota_icms_interna_destino") BigDecimal aliquotaIcmsInternaDestino,
    @JsonAlias("aliquota_icms_interestadual") BigDecimal aliquotaIcmsInterestadual,

    // ---- M68: custo de capital e TMA (metodo_tma = fixo | wacc | selic) ----
    @JsonAlias("metodo_tma") String metodoTma,
    @JsonAlias("premio_risco_selic") BigDecimal premioRiscoSelic,
    @JsonAlias("custo_equity_anual") BigDecimal custoEquityAnual,
    @JsonAlias("aliquota_irpj_efetiva") BigDecimal aliquotaIrpjEfetiva,

    // ---- M68: classificação do pró-labore no ponto de equilíbrio (opt-in L3) ----
    @JsonAlias("pro_labore_classificacao") String proLaboreClassificacao,

    // ---- GAP-04 / DIV-04: Enquadramento oficial de porte (Grupo Econômico + RABAP rural) ----
    @JsonAlias("rob_grupo_economico_rs") BigDecimal robGrupoEconomicoRs,
    @JsonAlias("empresas_grupo_economico") List<Map<String, Object>> empresasGrupoEconomico,
    @JsonAlias("atividade_rural_rabap") String atividadeRuralRabap,
    @JsonAlias("atividade_rural_redutor_50") boolean atividadeRuralRedutor50,
    @JsonAlias("outras_receitas_rurais_rs") BigDecimal outrasReceitasRuraisRs,
    @JsonAlias("finalidade_projeto_rural") String finalidadeProjetoRural,
    @JsonAlias("rba_ultimo_exercicio_rs") BigDecimal rbaUltimoExercicioRs,
    @JsonAlias("tipo_entidade_rural") String tipoEntidadeRural,
    @JsonAlias("condominos_rba_rs") List<Object> condominosRbaRs,
    @JsonAlias("quadro_associados_portes") Map<String, Integer> quadroAssociadosPortes
) {
    /** Defaults idênticos ao caso canônico Duty Charque (MVPS Python). */
    public FcoProjectInputs {
        // O alias Python corrigir_bugs_planilha_legada (True = modo corrigido)
        // sobrepõe legacyExcelMode quando explicitamente informado.
        if (corrigirBugsPlanilhaLegada != null) {
            legacyExcelMode = !corrigirBugsPlanilhaLegada;
        }
        if (proponenteRazaoSocial == null) proponenteRazaoSocial = "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda.";
        if (cnpjCpf == null) cnpjCpf = "";
        if (municipio == null) municipio = "Palmas";
        if (uf == null) uf = "TO";
        if (setor == null) setor = "INDUSTRIA";
        if (terrenoRealizado == null) terrenoRealizado = new BigDecimal("18000.00");
        if (obrasCivisTotal == null) obrasCivisTotal = new BigDecimal("134221.86");
        if (maquinasEquipamentosTotal == null) maquinasEquipamentosTotal = new BigDecimal("78623.50");
        if (moveisUtensiliosTotal == null) moveisUtensiliosTotal = new BigDecimal("8064.00");
        if (capacidadeInstaladaAnualKg == null) capacidadeInstaladaAnualKg = new BigDecimal("2000000.00");
        if (precoVendaPrincipalKg == null) precoVendaPrincipalKg = new BigDecimal("2.20");
        if (precoVendaSubprodutoKg == null) precoVendaSubprodutoKg = new BigDecimal("0.05");
        if (coefMateriaPrima == null) coefMateriaPrima = new BigDecimal("1.54");
        if (precoMateriaPrimaKg == null) precoMateriaPrimaKg = new BigDecimal("1.00");
        if (coefMaterialSecundario == null) coefMaterialSecundario = new BigDecimal("0.02");
        if (precoMaterialSecundarioKg == null) precoMaterialSecundarioKg = new BigDecimal("0.12");
        if (taxaDescontoTma == null) taxaDescontoTma = new BigDecimal("0.12");
        if (curvaOcupacaoCapacidade == null) {
            curvaOcupacaoCapacidade = List.of(
                new BigDecimal("0.50"), new BigDecimal("0.60"), new BigDecimal("0.70"),
                new BigDecimal("0.80"), new BigDecimal("0.90"), new BigDecimal("0.90"));
        }
        if (folhaDiretaAnualRs == null) folhaDiretaAnualRs = new BigDecimal("29900.00");
        if (folhaIndiretaAnualRs == null) folhaIndiretaAnualRs = new BigDecimal("3406.00");
        if (encargosSociaisPct == null) encargosSociaisPct = new BigDecimal("0.60");
        if (proLaboreMensalTotalRs == null) proLaboreMensalTotalRs = new BigDecimal("2400.00");
        if (aliquotaIcmsVendas == null) aliquotaIcmsVendas = new BigDecimal("0.17");
        if (aliquotaPisCofinsVendas == null) aliquotaPisCofinsVendas = new BigDecimal("0.0265");
        if (pctFinanciamentoFomento == null) pctFinanciamentoFomento = new BigDecimal("0.80");
        if (pctCapitalGiroAssociado == null) pctCapitalGiroAssociado = new BigDecimal("0.30");
        if (taxaElaboracaoProjetoPctFin == null) taxaElaboracaoProjetoPctFin = new BigDecimal("0.02");
        if (taxaJurosAnualPosCarencia == null) taxaJurosAnualPosCarencia = new BigDecimal("0.08");
        if (pctVendasAPrazo == null) pctVendasAPrazo = new BigDecimal("0.30");
        if (prazoMedioVendasDias == null) prazoMedioVendasDias = new BigDecimal("20.0");
        if (prazoEstoqueMpDias == null) prazoEstoqueMpDias = new BigDecimal("15.0");
        if (prazoEstoqueMsDias == null) prazoEstoqueMsDias = new BigDecimal("15.0");
        if (prazoEstoquePaDias == null) prazoEstoquePaDias = new BigDecimal("15.0");
        if (prazoCaixaMinimoDias == null) prazoCaixaMinimoDias = new BigDecimal("5.0");
        if (prazoFornecedoresDias == null) prazoFornecedoresDias = new BigDecimal("10.0");
        if (pctRobDescontoDuplicatas == null) pctRobDescontoDuplicatas = new BigDecimal("0.70");
        if (prazoDescontoDuplicatasDias == null) prazoDescontoDuplicatasDias = new BigDecimal("5.0");
        if (outrosIndiretosAdicionaisAnualRs == null) outrosIndiretosAdicionaisAnualRs = BigDecimal.ZERO;
        if (consumoEnergiaCapPlenaKwh == null) consumoEnergiaCapPlenaKwh = new BigDecimal("57440.0");
        if (tarifaEnergiaKwh == null) tarifaEnergiaKwh = new BigDecimal("0.05236");
        if (aliquotaIcmsEnergia == null) aliquotaIcmsEnergia = new BigDecimal("0.33");
        if (veiculoTotalRs == null) veiculoTotalRs = BigDecimal.ZERO;
        if (instalacoesTotalRs == null) instalacoesTotalRs = BigDecimal.ZERO;
        if (montagemEngenhariaTotalRs == null) montagemEngenhariaTotalRs = BigDecimal.ZERO;
        if (ensaiosOperacionaisTotalRs == null) ensaiosOperacionaisTotalRs = BigDecimal.ZERO;
        if (treinamentoTotalRs == null) treinamentoTotalRs = BigDecimal.ZERO;
        if (itensInvestimento == null) itensInvestimento = List.of();
        if (quadroPessoal == null) quadroPessoal = List.of();
        if (dscrMinimoPolitica == null) dscrMinimoPolitica = new BigDecimal("1.30");
        if (programaFomento == null) programaFomento = "FNO";
        if (localDocumento == null) localDocumento = "Palmas/TO";
        if (dataDocumento == null) dataDocumento = "";
        if (garantiasOferecidas == null) {
            garantiasOferecidas = List.of("Aval dos sócios", "Alienação fiduciária dos bens financiados");
        }
        // Defaults M68 (paridade com MinimumViableProjectInputs do Python)
        if (produtoPrincipal == null) produtoPrincipal = "Charque (kg)";
        if (subprodutoNome == null) subprodutoNome = "Ossos (kg)";
        if (aliquotaReferenciaIva == null) aliquotaReferenciaIva = new BigDecimal("0.265");
        if (regimeTributario == null) regimeTributario = "legado";
        if (regimeConsumo == null) regimeConsumo = "legado";
        if (capexGeraCreditoIcmsPct == null) capexGeraCreditoIcmsPct = BigDecimal.ONE;
        if (pctVendasInterestaduais == null) pctVendasInterestaduais = BigDecimal.ZERO;
        if (aliquotaIcmsInterestadual == null) aliquotaIcmsInterestadual = new BigDecimal("0.04");
        if (metodoTma == null) metodoTma = "fixo";
        if (premioRiscoSelic == null) premioRiscoSelic = new BigDecimal("0.02");
        if (custoEquityAnual == null) custoEquityAnual = new BigDecimal("0.15");
        if (aliquotaIrpjEfetiva == null) aliquotaIrpjEfetiva = new BigDecimal("0.34");
        if (proLaboreClassificacao == null) proLaboreClassificacao = "variavel";
        // Defaults GAP-04 (opt-in; preservam integralmente o Golden Master)
        if (empresasGrupoEconomico == null) empresasGrupoEconomico = List.of();
        if (outrasReceitasRuraisRs == null) outrasReceitasRuraisRs = BigDecimal.ZERO;
        if (finalidadeProjetoRural == null) finalidadeProjetoRural = "IMPLANTACAO";
        if (tipoEntidadeRural == null) tipoEntidadeRural = "INDIVIDUAL";
        if (condominosRbaRs == null) condominosRbaRs = List.of();
        if (quadroAssociadosPortes == null) quadroAssociadosPortes = Map.of();
    }

    /** Semântica do motor Python: {@code corrigir_bugs_planilha_legada} (inverso de legacyExcelMode). */
    public boolean modoCorrigido() {
        return !legacyExcelMode;
    }

    public static FcoProjectInputs defaultDutyCharque(boolean legacyExcelMode) {
        return new FcoProjectInputs(
            "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda.",
            "00.000.000/0001-91",
            "Palmas",
            "TO",
            "INDUSTRIA",
            legacyExcelMode,
            new BigDecimal("18000.00"),
            new BigDecimal("134221.86"),
            new BigDecimal("78623.50"),
            new BigDecimal("8064.00"),
            new BigDecimal("2000000.00"),
            new BigDecimal("2.20"),
            new BigDecimal("0.05"),
            new BigDecimal("1.54"),
            new BigDecimal("1.00"),
            new BigDecimal("0.02"),
            new BigDecimal("0.12"),
            new BigDecimal("0.12"),
            List.of(
                new BigDecimal("0.50"),
                new BigDecimal("0.60"),
                new BigDecimal("0.70"),
                new BigDecimal("0.80"),
                new BigDecimal("0.90"),
                new BigDecimal("0.90")
            ),
            null,   // corrigirBugsPlanilhaLegada (não informado → usa legacyExcelMode)
            null,   // folhaDiretaAnualRs
            null,   // folhaIndiretaAnualRs
            null,   // encargosSociaisPct
            null,   // proLaboreMensalTotalRs
            null,   // aliquotaIcmsVendas
            null,   // aliquotaPisCofinsVendas
            null,   // pctFinanciamentoFomento
            null,   // pctCapitalGiroAssociado
            null,   // taxaElaboracaoProjetoPctFin
            null,   // taxaJurosAnualPosCarencia
            null,   // pctVendasAPrazo
            null,   // prazoMedioVendasDias
            null,   // prazoEstoqueMpDias
            null,   // prazoEstoqueMsDias
            null,   // prazoEstoquePaDias
            null,   // prazoCaixaMinimoDias
            null,   // prazoFornecedoresDias
            null,   // pctRobDescontoDuplicatas
            null,   // prazoDescontoDuplicatasDias
            null,   // outrosIndiretosAdicionaisAnualRs
            null,   // consumoEnergiaCapPlenaKwh
            null,   // tarifaEnergiaKwh
            null,   // aliquotaIcmsEnergia
            null,   // veiculoTotalRs
            null,   // instalacoesTotalRs
            null,   // montagemEngenhariaTotalRs
            null,   // ensaiosOperacionaisTotalRs
            null,   // treinamentoTotalRs
            null,   // itensInvestimento
            null,   // quadroPessoal
            false,  // csllEmCaixa
            null,   // dscrMinimoPolitica
            null,   // programaFomento
            null,   // localDocumento
            null,   // dataDocumento
            null,   // garantiasOferecidas
            null,   // produtoPrincipal
            null,   // subprodutoNome
            null,   // produtoCestaBasica
            null,   // aliquotaReferenciaIva
            false,  // possuiInovacaoPdi
            null,   // regimeTributario
            null,   // regimeConsumo
            false,  // icmsCreditoDetalhado
            null,   // aliquotaIcmsCompras
            null,   // capexGeraCreditoIcmsPct
            null,   // cnaePrincipal
            null,   // pctVendasInterestaduais
            false,  // aplicarIcmsSt
            null,   // mvaAjustadaPct
            null,   // aliquotaIcmsInternaDestino
            null,   // aliquotaIcmsInterestadual
            null,   // metodoTma
            null,   // premioRiscoSelic
            null,   // custoEquityAnual
            null,   // aliquotaIrpjEfetiva
            null,   // proLaboreClassificacao
            null,   // robGrupoEconomicoRs
            null,   // empresasGrupoEconomico
            null,   // atividadeRuralRabap
            false,  // atividadeRuralRedutor50
            null,   // outrasReceitasRuraisRs
            null,   // finalidadeProjetoRural
            null,   // rbaUltimoExercicioRs
            null,   // tipoEntidadeRural
            null,   // condominosRbaRs
            null    // quadroAssociadosPortes
        );
    }
}
