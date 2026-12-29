package br.gov.to.desenvolve.fco.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

/**
 * Blocos calculados do contrato de saída — paridade campo a campo com o
 * dicionário {@code calculated_kpis} do motor Python ({@code src/engine.py}).
 *
 * <p>Todos os componentes usam {@link JsonProperty} em snake_case idêntico ao
 * Python: o BFF ({@code src/java_bridge.py}, SHARED_TOP_KEYS) compara bloco a
 * bloco. Escopo M67 (17 dos 22 blocos de topo): resumo_investimento,
 * usos_e_fontes, usos_fontes_split_realizado, dre_detalhada,
 * fluxo_caixa_detalhado, capital_giro_detalhado, projecao_anual,
 * analise_vertical, indicadores_viabilidade, solvencia_bancaria,
 * cronograma_divida, cronograma_mensal_divida, embalagem_detalhada,
 * detalhamento_capex, detalhamento_pessoal, capa_documento e trilha_auditoria.
 * Os 5 blocos analíticos restantes (analise_estresse, analise_regime_tributario,
 * reforma_tributaria_consumo, enquadramento_e_financiadores, auditoria_grafo)
 * são escopo do M68.</p>
 */
public final class FcoKpiDtos {

    private FcoKpiDtos() {}

    // ---- 01 resumo_investimento ----
    public record ResumoInvestimentoDto(
        @JsonProperty("inv_fixo_total_rs") BigDecimal invFixoTotalRs,
        @JsonProperty("inv_total_empreendimento_rs") BigDecimal invTotalEmpreendimentoRs,
        @JsonProperty("financiamento_fomento_rs") BigDecimal financiamentoFomentoRs,
        @JsonProperty("carta_consulta_total_rs") BigDecimal cartaConsultaTotalRs
    ) {}

    // ---- 02 usos_e_fontes ----
    public record UsosEFontesDto(
        @JsonProperty("usos_total_rs") BigDecimal usosTotalRs,
        @JsonProperty("fontes_total_rs") BigDecimal fontesTotalRs,
        @JsonProperty("recursos_proprios_rs") BigDecimal recursosPropriosRs,
        @JsonProperty("financiamento_fomento_rs") BigDecimal financiamentoFomentoRs,
        @JsonProperty("recursos_terceiros_giro_rs") BigDecimal recursosTerceirosGiroRs
    ) {}

    // ---- 03 usos_fontes_split_realizado ----
    public record UsosFontesSplitRealizadoDto(
        @JsonProperty("usos_realizado_rs") BigDecimal usosRealizadoRs,
        @JsonProperty("usos_a_realizar_rs") BigDecimal usosARealizarRs,
        @JsonProperty("fontes_realizado_rs") BigDecimal fontesRealizadoRs,
        @JsonProperty("fontes_a_realizar_rs") BigDecimal fontesARealizarRs
    ) {}

    // ---- 04 dre_detalhada ----
    public record DreDetalhadaDto(
        @JsonProperty("anos") List<Integer> anos,
        @JsonProperty("receita_bruta_rs") List<BigDecimal> receitaBrutaRs,
        @JsonProperty("deducoes_tributarias_rs") List<BigDecimal> deducoesTributariasRs,
        @JsonProperty("receita_liquida_rs") List<BigDecimal> receitaLiquidaRs,
        @JsonProperty("custo_produtos_vendidos_rs") List<BigDecimal> custoProdutosVendidosRs,
        @JsonProperty("lucro_bruto_rs") List<BigDecimal> lucroBrutoRs,
        @JsonProperty("despesas_operacionais_rs") List<BigDecimal> despesasOperacionaisRs,
        @JsonProperty("lucro_operacional_liquido_rs") List<BigDecimal> lucroOperacionalLiquidoRs,
        @JsonProperty("ebit_lajir_rs") List<BigDecimal> ebitLajirRs,
        @JsonProperty("ebitda_lajida_rs") List<BigDecimal> ebitdaLajidaRs,
        @JsonProperty("ebitda_lajida_real_rs") List<BigDecimal> ebitdaLajidaRealRs,
        @JsonProperty("depreciacao_fiscal_rs") List<BigDecimal> depreciacaoFiscalRs,
        @JsonProperty("juros_financiamento_fno_rs") List<BigDecimal> jurosFinanciamentoFnoRs,
        @JsonProperty("csll_rs") List<BigDecimal> csllRs,
        @JsonProperty("irpj_rs") List<BigDecimal> irpjRs,
        @JsonProperty("lucro_liquido_rs") List<BigDecimal> lucroLiquidoRs
    ) {}

    // ---- 05 fluxo_caixa_detalhado ----
    public record FluxoCaixaDetalhadoDto(
        @JsonProperty("anos") List<Integer> anos,
        @JsonProperty("lucro_liquido_fc_rs") List<BigDecimal> lucroLiquidoFcRs,
        @JsonProperty("depreciacao_fc_rs") List<BigDecimal> depreciacaoFcRs,
        @JsonProperty("irpj_provisionado_fc_rs") List<BigDecimal> irpjProvisionadoFcRs,
        @JsonProperty("geracao_operacional_caixa_rs") List<BigDecimal> geracaoOperacionalCaixaRs,
        @JsonProperty("financiamento_fixo_fc_rs") List<BigDecimal> financiamentoFixoFcRs,
        @JsonProperty("var_cap_giro_liberacao_fc_rs") List<BigDecimal> varCapGiroLiberacaoFcRs,
        @JsonProperty("aporte_proprio_fc_rs") List<BigDecimal> aporteProprioFcRs,
        @JsonProperty("recebimentos_totais_fc_rs") List<BigDecimal> recebimentosTotaisFcRs,
        @JsonProperty("aquisicao_ativo_fixo_fc_rs") List<BigDecimal> aquisicaoAtivoFixoFcRs,
        @JsonProperty("amortizacao_fc_rs") List<BigDecimal> amortizacaoFcRs,
        @JsonProperty("var_cap_giro_aplicacao_fc_rs") List<BigDecimal> varCapGiroAplicacaoFcRs,
        @JsonProperty("pagamentos_totais_fc_rs") List<BigDecimal> pagamentosTotaisFcRs,
        @JsonProperty("ir_pago_rs") List<BigDecimal> irPagoRs,
        @JsonProperty("csll_pago_rs") List<BigDecimal> csllPagoRs,
        @JsonProperty("imposto_a_vencer_rs") List<BigDecimal> impostoAVencerRs,
        @JsonProperty("saldo_caixa_liquido_anual_rs") List<BigDecimal> saldoCaixaLiquidoAnualRs,
        @JsonProperty("saldo_caixa_acumulado_rs") List<BigDecimal> saldoCaixaAcumuladoRs
    ) {}

    // ---- 06 capital_giro_detalhado (10 séries + Modelo Dinâmico de Fleuriet) ----
    /**
     * Convenção Fleuriet adotada (aditiva ao contrato Python):
     * NCG = necessidades operacionais − recursos operacionais de terceiros
     * (sem o giro associado FNO, que é fonte de longo prazo);
     * Saldo de Tesouraria (ST) = saldo de caixa acumulado;
     * CDG = NCG + ST (identidade T = CDG − NCG).
     */
    public record CapitalGiroDetalhadoDto(
        @JsonProperty("caixa_minimo_rs") List<BigDecimal> caixaMinimoRs,
        @JsonProperty("financiamento_vendas_rs") List<BigDecimal> financiamentoVendasRs,
        @JsonProperty("estoque_materia_prima_rs") List<BigDecimal> estoqueMateriaPrimaRs,
        @JsonProperty("estoque_material_secundario_rs") List<BigDecimal> estoqueMaterialSecundarioRs,
        @JsonProperty("estoque_produto_acabado_rs") List<BigDecimal> estoqueProdutoAcabadoRs,
        @JsonProperty("credito_fornecedores_rs") List<BigDecimal> creditoFornecedoresRs,
        @JsonProperty("impostos_a_recolher_rs") List<BigDecimal> impostosARecolherRs,
        @JsonProperty("desconto_duplicatas_rs") List<BigDecimal> descontoDuplicatasRs,
        @JsonProperty("fco_capital_giro_associado_rs") List<BigDecimal> fcoCapitalGiroAssociadoRs,
        @JsonProperty("capital_giro_proprio_rs") List<BigDecimal> capitalGiroProprioRs,
        @JsonProperty("ncg_rs") List<BigDecimal> ncgRs,
        @JsonProperty("cdg_rs") List<BigDecimal> cdgRs,
        @JsonProperty("saldo_tesouraria_rs") List<BigDecimal> saldoTesourariaRs
    ) {}

    // ---- 07 projecao_anual ----
    public record ProjecaoAnualDto(
        @JsonProperty("rob_rs") List<BigDecimal> robRs,
        @JsonProperty("cpv_rs") List<BigDecimal> cpvRs,
        @JsonProperty("lucro_liquido_rs") List<BigDecimal> lucroLiquidoRs,
        @JsonProperty("saldo_caixa_livre_rs") List<BigDecimal> saldoCaixaLivreRs,
        @JsonProperty("peo_rs") List<BigDecimal> peoRs,
        @JsonProperty("pef_rs") List<BigDecimal> pefRs,
        @JsonProperty("necessidade_giro_rs") List<BigDecimal> necessidadeGiroRs
    ) {}

    // ---- 08 analise_vertical ----
    public record AnaliseVerticalDto(
        @JsonProperty("anos") List<Integer> anos,
        @JsonProperty("rob_rs") List<BigDecimal> robRs,
        @JsonProperty("custos_variaveis_rs") List<BigDecimal> custosVariaveisRs,
        @JsonProperty("custos_variaveis_pct_rob") List<BigDecimal> custosVariaveisPctRob,
        @JsonProperty("custos_fixos_rs") List<BigDecimal> custosFixosRs,
        @JsonProperty("custos_fixos_pct_rob") List<BigDecimal> custosFixosPctRob,
        @JsonProperty("margem_contribuicao_rs") List<BigDecimal> margemContribuicaoRs,
        @JsonProperty("margem_contribuicao_pct_rob") List<BigDecimal> margemContribuicaoPctRob,
        @JsonProperty("lucro_operacional_rs") List<BigDecimal> lucroOperacionalRs,
        @JsonProperty("lucro_operacional_pct_rob") List<BigDecimal> lucroOperacionalPctRob
    ) {}

    // ---- 09 indicadores_viabilidade ----
    /**
     * TIR delegada ao sidecar Python ({@code python-analytics-worker}) pelo
     * método de Brent (brentq — FILA-TIR-01), com fallback interno de mesmo
     * algoritmo ({@code src/irr_solvers.py}). Quando o
     * {@code PythonAnalyticsClient} não está disponível, os campos de TIR
     * ficam {@code null} e são omitidos do JSON
     * ({@link JsonInclude.Include#NON_NULL}).
     * {@code tir_por_horizonte}, {@code tir_projeto_fcff_pct} e
     * {@code tir_acionista_fcfe_pct} são escopo do M68 (batch IRR no sidecar).
     * FILA-TIR-01: {@code tir_status} ∈ {ok, indefinida, multiplas_raizes},
     * {@code tir_raizes_pct} com todas as raízes reais,
     * {@code tir_modificada_6_anos_pct} (TIRM/MIRR — métrica bancária canônica,
     * taxas = TMA efetiva) e {@code irr_warnings} (MULTIPLE_IRR_WARNING).
     */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record IndicadoresViabilidadeDto(
        @JsonProperty("vp_fluxos_descontados_rs") BigDecimal vpFluxosDescontadosRs,
        @JsonProperty("vpl_liquido_12aa_rs") BigDecimal vplLiquido12aaRs,
        @JsonProperty("tir_interna_6_anos_pct") BigDecimal tirInterna6AnosPct,
        @JsonProperty("tir_status") String tirStatus,
        @JsonProperty("tir_raizes_pct") List<BigDecimal> tirRaizesPct,
        @JsonProperty("tir_modificada_6_anos_pct") BigDecimal tirModificada6AnosPct,
        @JsonProperty("irr_warnings") List<String> irrWarnings,
        @JsonProperty("tir_projeto_fcff_pct") BigDecimal tirProjetoFcffPct,
        @JsonProperty("tir_acionista_fcfe_pct") BigDecimal tirAcionistaFcfePct,
        @JsonProperty("tir_por_horizonte") List<Map<String, Object>> tirPorHorizonte,
        @JsonProperty("payback_descontado_anos") BigDecimal paybackDescontadoAnos,
        @JsonProperty("payback_descontado_meses") BigDecimal paybackDescontadoMeses,
        @JsonProperty("peo_equivalente_kg_mes") List<BigDecimal> peoEquivalenteKgMes,
        @JsonProperty("pef_equivalente_kg_mes") List<BigDecimal> pefEquivalenteKgMes
    ) {}

    // ---- 10 solvencia_bancaria ----
    public record PoliticaDscrDto(
        @JsonProperty("aprovado") boolean aprovado,
        @JsonProperty("piso_dscr") BigDecimal pisoDscr,
        @JsonProperty("dscr_minimo_observado") BigDecimal dscrMinimoObservado,
        @JsonProperty("anos_abaixo_do_piso") List<Integer> anosAbaixoDoPiso
    ) {}

    public record SolvenciaBancariaDto(
        @JsonProperty("icsd_ano_a_ano") List<BigDecimal> icsdAnoAAno,
        @JsonProperty("media_icsd") BigDecimal mediaIcsd,
        @JsonProperty("cfads_rs") List<BigDecimal> cfadsRs,
        @JsonProperty("icsd_cfads_ano_a_ano") List<BigDecimal> icsdCfadsAnoAAno,
        @JsonProperty("media_icsd_cfads") BigDecimal mediaIcsdCfads,
        @JsonProperty("politica") PoliticaDscrDto politica,
        @JsonProperty("parecer_solvencia_comite") String parecerSolvenciaComite,
        @JsonProperty("margem_ebitda_media_pct") BigDecimal margemEbitdaMediaPct,
        @JsonProperty("margem_liquida_media_pct") BigDecimal margemLiquidaMediaPct,
        @JsonProperty("invariante_usos_fontes_residuo_rs") BigDecimal invarianteUsosFontesResiduoRs
    ) {}

    // ---- 11 cronograma_divida (anual, 6 objetos) ----
    public record CronogramaDividaAnoDto(
        @JsonProperty("ano") int ano,
        @JsonProperty("saldo_devedor_inicial_rs") BigDecimal saldoDevedorInicialRs,
        @JsonProperty("amortizacao_principal_rs") BigDecimal amortizacaoPrincipalRs,
        @JsonProperty("juros_fno_rs") BigDecimal jurosFnoRs,
        @JsonProperty("servico_total_divida_rs") BigDecimal servicoTotalDividaRs,
        @JsonProperty("saldo_devedor_final_rs") BigDecimal saldoDevedorFinalRs
    ) {}

    // ---- 12 cronograma_mensal_divida (72 objetos) ----
    public record CronogramaMensalDividaDto(
        @JsonProperty("mes") int mes,
        @JsonProperty("fase") String fase,
        @JsonProperty("desembolso_rs") BigDecimal desembolsoRs,
        @JsonProperty("juros_rs") BigDecimal jurosRs,
        @JsonProperty("amortizacao_rs") BigDecimal amortizacaoRs,
        @JsonProperty("saldo_devedor_rs") BigDecimal saldoDevedorRs
    ) {}

    // ---- 13 embalagem_detalhada ----
    public record EmbalagemDetalhadaDto(
        @JsonProperty("saco_1kg_rs") List<BigDecimal> saco1kgRs,
        @JsonProperty("saco_vacuo_30kg_rs") List<BigDecimal> sacoVacuo30kgRs,
        @JsonProperty("caixa_papelao_rs") List<BigDecimal> caixaPapelaoRs,
        @JsonProperty("custo_total_rs") List<BigDecimal> custoTotalRs
    ) {}

    // ---- 18 detalhamento_capex ----
    public record CategoriasPreOperacionaisDto(
        @JsonProperty("veiculo") BigDecimal veiculo,
        @JsonProperty("instalacoes") BigDecimal instalacoes,
        @JsonProperty("montagem_engenharia") BigDecimal montagemEngenharia,
        @JsonProperty("ensaios_operacionais") BigDecimal ensaiosOperacionais,
        @JsonProperty("treinamento") BigDecimal treinamento
    ) {}

    public record DetalhamentoCapexDto(
        @JsonProperty("itens") List<Map<String, Object>> itens,
        @JsonProperty("categorias_pre_operacionais_rs") CategoriasPreOperacionaisDto categoriasPreOperacionaisRs
    ) {}

    // ---- 19 detalhamento_pessoal ----
    public record DetalhamentoPessoalDto(
        @JsonProperty("itens") List<Map<String, Object>> itens,
        @JsonProperty("folha_direta_anual_rs") BigDecimal folhaDiretaAnualRs,
        @JsonProperty("folha_indireta_anual_rs") BigDecimal folhaIndiretaAnualRs
    ) {}

    // ---- 20 capa_documento (pass-through de metadados documentais) ----
    public record CapaDocumentoDto(
        @JsonProperty("local_documento") String localDocumento,
        @JsonProperty("data_documento") String dataDocumento,
        @JsonProperty("programa_fomento") String programaFomento,
        @JsonProperty("garantias_oferecidas") List<String> garantiasOferecidas
    ) {}

    // =====================================================================
    // M68 — blocos analíticos restantes do contrato Python (22/22)
    // =====================================================================

    // ---- 14 analise_estresse: um cenário {viavel, tir_pct, vpl, payback} ----
    /**
     * Resultado de um cenário de estresse determinístico (motor re-executado
     * com inputs clonados e mutados). O bloco de topo é um
     * {@code Map<String, Object>} indexado pelo nome do cenário
     * ({@code receita_-10pct}, {@code capex_+15pct}, {@code mp_+10pct},
     * {@code rampup_atrasado}) — o valor pode ser {@code "erro"} quando a
     * sub-avaliação falha (paridade com o motor Python).
     */
    public record CenarioEstresseDto(
        @JsonProperty("vpl_liquido_rs") BigDecimal vplLiquidoRs,
        @JsonProperty("tir_pct") BigDecimal tirPct,
        @JsonProperty("payback_descontado_anos") BigDecimal paybackDescontadoAnos,
        @JsonProperty("viavel") boolean viavel
    ) {}

    // ---- 15 analise_regime_tributario: memória de apuração do ICMS (L7) ----
    public record IcmsDetalhadoDto(
        @JsonProperty("convencao") String convencao,
        @JsonProperty("aliquota_icms_vendas") BigDecimal aliquotaIcmsVendas,
        @JsonProperty("aliquota_icms_compras_efetiva") BigDecimal aliquotaIcmsComprasEfetiva,
        @JsonProperty("ciap_base_ativo_imobilizado_rs") BigDecimal ciapBaseAtivoImobilizadoRs,
        @JsonProperty("ciap_credito_mensal_rs") BigDecimal ciapCreditoMensalRs,
        @JsonProperty("debito_vendas_rs") List<BigDecimal> debitoVendasRs,
        @JsonProperty("credito_entradas_rs") List<BigDecimal> creditoEntradasRs,
        @JsonProperty("credito_ciap_rs") List<BigDecimal> creditoCiapRs,
        @JsonProperty("recolher_rs") List<BigDecimal> recolherRs,
        @JsonProperty("saldo_credor_rs") List<BigDecimal> saldoCredorRs
    ) {}

    /** Comparativo consultivo dos regimes tributários (legado × LR × LP × Simples Anexo II). */
    public record AnaliseRegimeTributarioDto(
        @JsonProperty("regime_efetivo_selecionado") String regimeEfetivoSelecionado,
        @JsonProperty("regime_consumo_efetivo") String regimeConsumoEfetivo,
        @JsonProperty("nota_metodologica") String notaMetodologica,
        @JsonProperty("carga_ir_csll_referencia_legado_rs") List<BigDecimal> cargaIrCsllReferenciaLegadoRs,
        @JsonProperty("irpj_csll_lucro_real_rs") List<BigDecimal> irpjCsllLucroRealRs,
        @JsonProperty("irpj_csll_lucro_presumido_rs") List<BigDecimal> irpjCsllLucroPresumidoRs,
        @JsonProperty("irpj_csll_efetivo_rs") List<BigDecimal> irpjCsllEfetivoRs,
        @JsonProperty("simples_anexo_ii_aliquota_efetiva_pct") List<BigDecimal> simplesAnexoIiAliquotaEfetivaPct,
        @JsonProperty("das_simples_anexo_ii_rs") List<BigDecimal> dasSimplesAnexoIiRs,
        @JsonProperty("icms_detalhado") IcmsDetalhadoDto icmsDetalhado,
        @JsonProperty("observacao") String observacao
    ) {}

    // ---- 17 enquadramento_e_financiadores (porte de src/legal.py) ----
    public record LinhaElegivelDto(
        @JsonProperty("linha") String linha,
        @JsonProperty("amparo_legal") String amparoLegal,
        @JsonProperty("url_fonte") String urlFonte,
        @JsonProperty("teto_financiavel_pct") BigDecimal tetoFinanciavelPct,
        @JsonProperty("garantias_aceitas") List<String> garantiasAceitas
    ) {}

    public record EnquadramentoFinanciadoresDto(
        @JsonProperty("uf_empreendimento") String ufEmpreendimento,
        @JsonProperty("fundo_constitucional_competente") String fundoConstitucionalCompetente,
        @JsonProperty("instituicao_gestora_regional") String instituicaoGestoraRegional,
        @JsonProperty("enquadramento_societario_tributario") String enquadramentoSocietarioTributario,
        @JsonProperty("classificacao_bndes") String classificacaoBndes,
        @JsonProperty("porte_fno_codigo") String porteFnoCodigo,
        @JsonProperty("porte_fno_label") String porteFnoLabel,
        @JsonProperty("enquadramento_detalhado") Map<String, Object> enquadramentoDetalhado,
        @JsonProperty("alerta_jurisdicao_planilha") String alertaJurisdicaoPlanilha,
        @JsonProperty("linhas_elegiveis") List<LinhaElegivelDto> linhasElegiveis
    ) {}

    // ---- 21 auditoria_grafo: metadados do DAG + custo de capital ----
    public record CustoCapitalDto(
        @JsonProperty("custo_equity_anual") BigDecimal custoEquityAnual,
        @JsonProperty("custo_divida_pos_imposto_aa") BigDecimal custoDividaPosImpostoAa,
        @JsonProperty("peso_equity") BigDecimal pesoEquity,
        @JsonProperty("peso_divida") BigDecimal pesoDivida
    ) {}

    public record AuditoriaGrafoDto(
        @JsonProperty("modo_corrigido") boolean modoCorrigido,
        @JsonProperty("regime_tributario_efetivo") String regimeTributarioEfetivo,
        @JsonProperty("regime_consumo_efetivo") String regimeConsumoEfetivo,
        @JsonProperty("metodo_tma") String metodoTma,
        @JsonProperty("tma_efetiva_aa") BigDecimal tmaEfetivaAa,
        @JsonProperty("csll_em_caixa") boolean csllEmCaixa,
        @JsonProperty("pro_labore_classificacao") String proLaboreClassificacao,
        @JsonProperty("icms_credito_detalhado") boolean icmsCreditoDetalhado,
        @JsonProperty("aliquota_icms_compras_efetiva") BigDecimal aliquotaIcmsComprasEfetiva,
        @JsonProperty("icms_st_consultivo") boolean icmsStConsultivo,
        @JsonProperty("icms_st_nota") String icmsStNota,
        @JsonProperty("custo_capital") CustoCapitalDto custoCapital,
        @JsonProperty("nos_calculados") int nosCalculados,
        @JsonProperty("arestas_ativas") int arestasAtivas
    ) {}
}
