package br.gov.to.desenvolve.fco.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

/**
 * Resultado do motor FCO/FNO. Além das séries internas (camelCase), expõe os
 * blocos calculados em snake_case idêntico ao {@code calculated_kpis} do motor
 * Python — o BFF ({@code src/java_bridge.py}, SHARED_TOP_KEYS) compara bloco a
 * bloco. Escopo M67: 17 dos 22 blocos de topo; o M68 completa os 5 blocos
 * analíticos restantes (analise_estresse, analise_regime_tributario,
 * reforma_tributaria_consumo, enquadramento_e_financiadores, auditoria_grafo)
 * atingindo 22/22, mais o bloco aditivo opt-in {@code icms_st}.
 */
public record FcoCalculationResult(
    boolean legacyExcelMode,
    // Totais de Investimento e Carta Consulta
    BigDecimal totalInvestimentosFixos,
    BigDecimal capitalGiroTotalEmpreendimento,
    BigDecimal gastoProjetoTotal,
    BigDecimal totalInvestimentos,
    BigDecimal bensServicosCartaConsulta,
    BigDecimal totalCartaConsulta,
    BigDecimal financiamentoFcoTotal,
    BigDecimal recursosPropriosTotal,
    BigDecimal recursosTerceirosGiroAno1,

    // Séries anuais dos Módulos 1 a 9
    List<BigDecimal> receitaOperacionalBruta,
    List<BigDecimal> deducoesSobreVendas,
    List<BigDecimal> receitaOperacionalLiquida,
    List<BigDecimal> custoProdutosVendidos,
    List<BigDecimal> lucroOperacionalBruto,
    List<BigDecimal> despesasOperacionais,
    List<BigDecimal> lucroOperacionalLiquido,
    List<BigDecimal> provisaoCsll,
    List<BigDecimal> lair,
    List<BigDecimal> provisaoIrpj,
    List<BigDecimal> lucroLiquidoFinal,

    // Capital de Giro (NCG)
    List<BigDecimal> totalNecessidadesGiro,
    List<BigDecimal> totalRecursosGiro,
    List<BigDecimal> capitalGiroProprio,
    List<BigDecimal> variacaoAnualNcg,

    // Fluxo de Caixa
    List<BigDecimal> autogeracaoCaixa,
    List<BigDecimal> amortizacaoFco,
    List<BigDecimal> jurosFco,
    List<BigDecimal> saldoLiquidoCaixa,
    List<BigDecimal> saldoAcumuladoCaixa,

    // Ponto de Equilíbrio
    List<BigDecimal> margemContribuicao,
    List<BigDecimal> custosFixos,
    List<BigDecimal> peoReais,
    List<BigDecimal> pefReais,

    // Retorno e VPL
    BigDecimal fluxoAnoZero,
    List<BigDecimal> fluxoCaixaDescontado,
    BigDecimal vplSomaFluxos1a6,
    BigDecimal vplLiquido,

    // =====================================================================
    // Blocos M67 em snake_case — paridade com o contrato Python (22 chaves)
    // =====================================================================
    @JsonProperty("resumo_investimento") FcoKpiDtos.ResumoInvestimentoDto resumoInvestimento,
    @JsonProperty("usos_e_fontes") FcoKpiDtos.UsosEFontesDto usosEFontes,
    @JsonProperty("usos_fontes_split_realizado") FcoKpiDtos.UsosFontesSplitRealizadoDto usosFontesSplitRealizado,
    @JsonProperty("dre_detalhada") FcoKpiDtos.DreDetalhadaDto dreDetalhada,
    @JsonProperty("fluxo_caixa_detalhado") FcoKpiDtos.FluxoCaixaDetalhadoDto fluxoCaixaDetalhado,
    @JsonProperty("capital_giro_detalhado") FcoKpiDtos.CapitalGiroDetalhadoDto capitalGiroDetalhado,
    @JsonProperty("projecao_anual") FcoKpiDtos.ProjecaoAnualDto projecaoAnual,
    @JsonProperty("analise_vertical") FcoKpiDtos.AnaliseVerticalDto analiseVertical,
    @JsonProperty("indicadores_viabilidade") FcoKpiDtos.IndicadoresViabilidadeDto indicadoresViabilidade,
    @JsonProperty("solvencia_bancaria") FcoKpiDtos.SolvenciaBancariaDto solvenciaBancaria,
    @JsonProperty("cronograma_divida") List<FcoKpiDtos.CronogramaDividaAnoDto> cronogramaDivida,
    @JsonProperty("cronograma_mensal_divida") List<FcoKpiDtos.CronogramaMensalDividaDto> cronogramaMensalDivida,
    @JsonProperty("embalagem_detalhada") FcoKpiDtos.EmbalagemDetalhadaDto embalagemDetalhada,
    @JsonProperty("detalhamento_capex") FcoKpiDtos.DetalhamentoCapexDto detalhamentoCapex,
    @JsonProperty("detalhamento_pessoal") FcoKpiDtos.DetalhamentoPessoalDto detalhamentoPessoal,
    @JsonProperty("capa_documento") FcoKpiDtos.CapaDocumentoDto capaDocumento,
    @JsonProperty("trilha_auditoria") List<String> trilhaAuditoria,

    // =====================================================================
    // Blocos M68 — paridade com o contrato Python (22/22 chaves)
    // =====================================================================
    /** Mapa nome → {@link FcoKpiDtos.CenarioEstresseDto} (ou a string {@code "erro"}). */
    @JsonProperty("analise_estresse") Map<String, Object> analiseEstresse,
    @JsonProperty("analise_regime_tributario") FcoKpiDtos.AnaliseRegimeTributarioDto analiseRegimeTributario,
    /** Catálogo normativo heterogêneo da Reforma do Consumo (LC 214/2025 + EC 132/2023 + LC 227/2026). */
    @JsonProperty("reforma_tributaria_consumo") Map<String, Object> reformaTributariaConsumo,
    @JsonProperty("enquadramento_e_financiadores") FcoKpiDtos.EnquadramentoFinanciadoresDto enquadramentoEFinanciadores,
    @JsonProperty("auditoria_grafo") FcoKpiDtos.AuditoriaGrafoDto auditoriaGrafo,
    /** Bloco aditivo opt-in ICMS-ST: emitido somente quando {@code aplicar_icms_st=true}. */
    @JsonInclude(JsonInclude.Include.NON_NULL)
    @JsonProperty("icms_st") Map<String, Object> icmsSt
) {}
