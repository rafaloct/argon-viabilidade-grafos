package br.gov.to.desenvolve.fco;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

@DisplayName("Golden Master Test - Paridade Centavo a Centavo com a Planilha FCO Original")
public class DutyCharqueGoldenMasterTest {

    private final FcoCalculationEngineService engine = new FcoCalculationEngineService();

    private void assertSeries(String metric, List<BigDecimal> actual, double[] expected) {
        assertThat(actual).hasSize(expected.length);
        for (int i = 0; i < expected.length; i++) {
            BigDecimal valRounded = actual.get(i).setScale(2, RoundingMode.HALF_UP);
            BigDecimal expVal = BigDecimal.valueOf(expected[i]).setScale(2, RoundingMode.HALF_UP);
            assertThat(valRounded)
                .as("%s no Ano %d", metric, i + 1)
                .isEqualByComparingTo(expVal);
        }
    }

    @Test
    @DisplayName("Validação Integral da Tabela Oficial Golden Master (Modo Legado FCO)")
    void testDutyCharqueGoldenMasterLegacyMode() {
        FcoProjectInputs inputs = FcoProjectInputs.defaultDutyCharque(true);
        FcoCalculationResult res = engine.calculate(inputs);

        // 1. Totais de Investimento e Carta Consulta
        assertThat(res.totalInvestimentosFixos().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("238909.36"));

        assertThat(res.capitalGiroTotalEmpreendimento().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("108375.93"));

        assertThat(res.gastoProjetoTotal().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("4427.18"));

        assertThat(res.totalInvestimentos().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("351712.47"));

        assertThat(res.bensServicosCartaConsulta().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("225336.54"));

        assertThat(res.totalCartaConsulta().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("276419.43"));

        assertThat(res.financiamentoFcoTotal().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("224900.92"));

        // 2. DRE Projetada 6 Anos
        assertSeries("Receita Operacional Bruta", res.receitaOperacionalBruta(),
            new double[]{2227000.00, 2672400.00, 3117800.00, 3563200.00, 4008600.00, 4008600.00});

        assertSeries("Deduções sobre Vendas", res.deducoesSobreVendas(),
            new double[]{156550.17, 187860.19, 219170.23, 250480.26, 281790.29, 281790.29});

        assertSeries("Receita Operacional Líquida", res.receitaOperacionalLiquida(),
            new double[]{2070449.83, 2484539.81, 2898629.77, 3312719.74, 3726809.71, 3726809.71});

        assertSeries("Custo dos Produtos Vendidos (CPV)", res.custoProdutosVendidos(),
            new double[]{1729343.82, 2060001.19, 2390658.53, 2721315.87, 3051973.21, 3051973.21});

        assertSeries("Lucro Operacional Bruto", res.lucroOperacionalBruto(),
            new double[]{341106.01, 424538.61, 507971.24, 591403.87, 674836.50, 674836.50});

        assertSeries("Despesas Operacionais", res.despesasOperacionais(),
            new double[]{145575.82, 171058.67, 187683.14, 204917.88, 222152.62, 218676.26});

        assertSeries("Lucro Operacional Líquido", res.lucroOperacionalLiquido(),
            new double[]{195530.20, 253479.94, 320288.10, 386485.99, 452683.88, 456160.24});

        assertSeries("Provisão CSLL", res.provisaoCsll(),
            new double[]{17773.69, 23041.33, 29114.19, 35131.58, 41148.96, 41464.97});

        assertSeries("Lucro Antes do IR (LAIR)", res.lair(),
            new double[]{177756.50, 230438.61, 291173.91, 351354.41, 411534.91, 414695.27});

        assertSeries("Provisão para IRPJ", res.provisaoIrpj(),
            new double[]{44439.13, 69131.58, 87352.17, 105406.32, 123460.47, 124408.58});

        assertSeries("Lucro Líquido Final", res.lucroLiquidoFinal(),
            new double[]{133317.38, 161307.03, 203821.74, 245948.09, 288074.44, 290286.69});

        // 3. Capital de Giro (NCG)
        assertSeries("Total Necessidades Giro", res.totalNecessidadesGiro(),
            new double[]{177024.44, 211660.23, 246296.01, 280931.79, 315567.57, 315567.57});

        assertSeries("Total Recursos Giro", res.totalRecursosGiro(),
            new double[]{119731.40, 82371.58, 96094.65, 109817.72, 123540.78, 123540.78});

        assertSeries("Capital de Giro Próprio", res.capitalGiroProprio(),
            new double[]{57293.04, 129288.64, 150201.36, 171114.08, 192026.79, 192026.79});

        assertSeries("Variação Anual NCG", res.variacaoAnualNcg(),
            new double[]{57293.04, 20912.72, 20912.72, 20912.72, 20912.72, 0.00});

        // 4. Fluxo de Caixa
        assertSeries("Autogeração de Caixa", res.autogeracaoCaixa(),
            new double[]{191794.13, 244476.24, 305211.54, 365392.04, 425572.54, 428732.90});

        assertSeries("Saldo Líquido de Caixa", res.saldoLiquidoCaixa(),
            new double[]{191794.13, 128041.51, 171712.73, 213672.64, 255798.99, 261817.91});

        assertSeries("Saldo Acumulado de Caixa", res.saldoAcumuladoCaixa(),
            new double[]{191794.13, 319835.63, 491548.36, 705221.00, 961019.99, 1222837.90});

        assertSeries("Fluxo de Caixa Descontado (TMA 12%)", res.fluxoCaixaDescontado(),
            new double[]{171244.75, 102073.91, 122221.73, 135792.82, 145147.22, 132645.10});

        // 5. Retorno e VPL
        assertThat(res.vplSomaFluxos1a6().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("809125.53"));

        assertThat(res.vplLiquido().setScale(2, RoundingMode.HALF_UP))
            .isEqualByComparingTo(new BigDecimal("457413.06"));
    }
}
