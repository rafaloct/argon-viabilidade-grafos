package br.gov.to.desenvolve.fco.dto;

import java.math.BigDecimal;
import java.util.List;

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
    BigDecimal vplLiquido
) {}
