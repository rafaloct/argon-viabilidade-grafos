package br.gov.to.desenvolve.fco;

import br.gov.to.desenvolve.fco.client.PythonAnalyticsClient;
import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoKpiDtos;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@DisplayName("Golden Master Test - Paridade Centavo a Centavo com a Planilha FCO Original (dual-mode M67)")
public class DutyCharqueGoldenMasterTest {

    private final FcoCalculationEngineService engine = new FcoCalculationEngineService();

    private void assertSeries(String metric, List<BigDecimal> actual, double[] expected) {
        assertThat(actual).hasSize(expected.length);
        for (int i = 0; i < expected.length; i++) {
            BigDecimal valRounded = actual.get(i).setScale(2, RoundingMode.HALF_EVEN);
            BigDecimal expVal = BigDecimal.valueOf(expected[i]).setScale(2, RoundingMode.HALF_EVEN);
            assertThat(valRounded)
                .as("%s no Ano %d", metric, i + 1)
                .isEqualByComparingTo(expVal);
        }
    }

    private static void assertRs(BigDecimal actual, String expected) {
        assertThat(actual.setScale(2, RoundingMode.HALF_EVEN))
            .isEqualByComparingTo(new BigDecimal(expected));
    }

    private static FcoCalculationEngineService engineComTir(String irrPeriodPct) {
        PythonAnalyticsClient client = mock(PythonAnalyticsClient.class);
        when(client.calculateIrrMetrics(anyList())).thenReturn(Map.of(
            "metrics", Map.of("6_years", Map.of("irr_period_pct", Double.parseDouble(irrPeriodPct)))));
        return new FcoCalculationEngineService(client);
    }

    /**
     * Asserções dos blocos M67 comuns aos dois modos (valores idênticos em
     * legado e corrigido, exceto onde o modo altera o cálculo).
     */
    private void assertBlocosInvariantes(FcoCalculationResult res, boolean legacy) {
        // cronograma_mensal_divida: 72 objetos, fases e saldos certificados
        List<FcoKpiDtos.CronogramaMensalDividaDto> cm = res.cronogramaMensalDivida();
        assertThat(cm).hasSize(72);
        assertThat(cm.get(0).mes()).isEqualTo(1);
        assertThat(cm.get(0).fase()).isEqualTo("implantacao");
        assertRs(cm.get(0).desembolsoRs(), "57230.49");
        assertRs(cm.get(0).jurosRs(), "367.99");
        assertRs(cm.get(0).saldoDevedorRs(), "57230.49");
        assertThat(cm.get(2).fase()).isEqualTo("implantacao");
        assertRs(cm.get(2).desembolsoRs(), "85138.14");
        assertRs(cm.get(2).saldoDevedorRs(), "142368.63");
        assertRs(cm.get(3).desembolsoRs(), "82532.29");
        assertRs(cm.get(3).jurosRs(), "1446.11");
        assertRs(cm.get(3).saldoDevedorRs(), "224900.92");
        assertThat(cm.get(11).fase()).isEqualTo("carencia");
        assertRs(cm.get(11).jurosRs(), "0.00");
        assertRs(cm.get(11).saldoDevedorRs(), "224900.92");
        assertThat(cm.get(12).fase()).isEqualTo("amortizacao_giro");
        assertRs(cm.get(12).jurosRs(), "1447.02");
        assertRs(cm.get(12).amortizacaoRs(), "4256.91");
        assertRs(cm.get(12).saldoDevedorRs(), "220644.01");
        assertRs(cm.get(23).saldoDevedorRs(), "173818.03");
        assertThat(cm.get(24).fase()).isEqualTo("amortizacao_fixo");
        assertRs(cm.get(24).jurosRs(), "1118.35");
        assertRs(cm.get(24).amortizacaoRs(), "3621.21");
        assertRs(cm.get(24).saldoDevedorRs(), "170196.83");
        assertRs(cm.get(71).saldoDevedorRs(), "0.00");

        // cronograma_divida anual (6 objetos)
        List<FcoKpiDtos.CronogramaDividaAnoDto> cd = res.cronogramaDivida();
        assertThat(cd).hasSize(6);
        assertRs(cd.get(0).saldoDevedorInicialRs(), "224900.92");
        assertRs(cd.get(0).jurosFnoRs(), "13220.32");
        assertRs(cd.get(1).amortizacaoPrincipalRs(), "51082.89");
        assertRs(cd.get(1).servicoTotalDividaRs(), "69074.96");
        assertRs(cd.get(5).saldoDevedorFinalRs(), "0.00");

        // embalagem_detalhada
        assertSeries("saco_vacuo_30kg", res.embalagemDetalhada().sacoVacuo30kgRs(),
            new double[]{22866.67, 27440.00, 32013.33, 36586.67, 41160.00, 41160.00});
        assertSeries("saco_1kg", res.embalagemDetalhada().saco1kgRs(),
            new double[]{36000.00, 43200.00, 50400.00, 57600.00, 64800.00, 64800.00});
        assertSeries("caixa_papelao", res.embalagemDetalhada().caixaPapelaoRs(),
            new double[]{50000.00, 60000.00, 70000.00, 80000.00, 90000.00, 90000.00});
        assertSeries("custo_embalagem_total", res.embalagemDetalhada().custoTotalRs(),
            new double[]{108866.67, 130640.00, 152413.33, 174186.67, 195960.00, 195960.00});

        // detalhamento_pessoal / detalhamento_capex / capa_documento
        assertRs(res.detalhamentoPessoal().folhaDiretaAnualRs(), "29900.00");
        assertRs(res.detalhamentoPessoal().folhaIndiretaAnualRs(), "3406.00");
        assertThat(res.detalhamentoPessoal().itens()).isEmpty();
        assertThat(res.detalhamentoCapex().itens()).isEmpty();
        assertRs(res.detalhamentoCapex().categoriasPreOperacionaisRs().veiculo(), "0.00");
        assertRs(res.detalhamentoCapex().categoriasPreOperacionaisRs().instalacoes(), "0.00");
        assertRs(res.detalhamentoCapex().categoriasPreOperacionaisRs().montagemEngenharia(), "0.00");
        assertRs(res.detalhamentoCapex().categoriasPreOperacionaisRs().ensaiosOperacionais(), "0.00");
        assertRs(res.detalhamentoCapex().categoriasPreOperacionaisRs().treinamento(), "0.00");
        assertThat(res.capaDocumento().programaFomento()).isEqualTo("FNO");
        assertThat(res.capaDocumento().localDocumento()).isEqualTo("Palmas/TO");
        assertThat(res.capaDocumento().garantiasOferecidas())
            .containsExactly("Aval dos sócios", "Alienação fiduciária dos bens financiados");

        // trilha_auditoria: 8 passos determinísticos
        assertThat(res.trilhaAuditoria()).hasSize(8);
        assertThat(res.trilhaAuditoria().get(0)).startsWith("Passo 1:");
        assertThat(res.trilhaAuditoria().get(7)).startsWith("Passo 8:");

        // resumo_investimento (invariantes entre modos)
        assertRs(res.resumoInvestimento().invFixoTotalRs(), "238909.36");
        assertRs(res.resumoInvestimento().financiamentoFomentoRs(), "224900.92");
        assertRs(res.resumoInvestimento().cartaConsultaTotalRs(), "276419.43");

        // ICSD operacional idêntico nos dois modos
        assertSeries("icsd_ano_a_ano", res.solvenciaBancaria().icsdAnoAAno(),
            new double[]{16.04, 3.34, 4.70, 5.84, 7.15, 7.29});
        assertRs(res.solvenciaBancaria().mediaIcsd(), "7.39");
        assertThat(res.solvenciaBancaria().parecerSolvenciaComite())
            .isEqualTo("Alta Solvência (ICSD > 1.30) — sinal positivo para a análise de crédito");
        assertRs(res.solvenciaBancaria().margemEbitdaMediaPct().setScale(1, RoundingMode.HALF_EVEN), "10.9");
        assertRs(res.solvenciaBancaria().margemLiquidaMediaPct().setScale(1, RoundingMode.HALF_EVEN), "6.6");

        // Invariante contábil: usos == fontes, resíduo zero
        assertThat(res.solvenciaBancaria().invarianteUsosFontesResiduoRs())
            .isEqualByComparingTo(BigDecimal.ZERO.setScale(4));
        assertThat(res.usosEFontes().usosTotalRs())
            .isEqualByComparingTo(res.usosEFontes().fontesTotalRs());

        // capital_giro_detalhado — componentes iguais nos dois modos
        assertSeries("caixa_minimo", res.capitalGiroDetalhado().caixaMinimoRs(),
            new double[]{25615.57, 30486.41, 35357.25, 40228.09, 45098.92, 45098.92});
        assertSeries("estoque_materia_prima", res.capitalGiroDetalhado().estoqueMateriaPrimaRs(),
            new double[]{64166.67, 77000.00, 89833.33, 102666.67, 115500.00, 115500.00});
        assertSeries("credito_fornecedores", res.capitalGiroDetalhado().creditoFornecedoresRs(),
            new double[]{42933.18, 51513.18, 60093.18, 68673.18, 77253.18, 77253.18});
        assertSeries("fco_capital_giro_associado", res.capitalGiroDetalhado().fcoCapitalGiroAssociadoRs(),
            new double[]{51082.89, 0.00, 0.00, 0.00, 0.00, 0.00});

        // fluxo_caixa_detalhado — csll_pago_rs zerado (opt-in desligado)
        assertThat(res.fluxoCaixaDetalhado().csllPagoRs())
            .allMatch(v -> v.compareTo(BigDecimal.ZERO) == 0);
        assertThat(res.fluxoCaixaDetalhado().varCapGiroLiberacaoFcRs())
            .allMatch(v -> v.compareTo(BigDecimal.ZERO) == 0);
        assertRs(res.fluxoCaixaDetalhado().financiamentoFixoFcRs().get(0), "173818.03");
        assertRs(res.fluxoCaixaDetalhado().aquisicaoAtivoFixoFcRs().get(0), "243336.54");

        // indicadores_viabilidade — payback e kg/mês
        assertThat(res.indicadoresViabilidade().peoEquivalenteKgMes().get(0)
            .setScale(1, RoundingMode.HALF_EVEN)).isEqualByComparingTo(new BigDecimal(legacy ? "46075.0" : "46075.1"));

        // solvência — política DSCR aprovada nos dois modos
        assertThat(res.solvenciaBancaria().politica().aprovado()).isTrue();
        assertThat(res.solvenciaBancaria().politica().pisoDscr()).isEqualByComparingTo(new BigDecimal("1.30"));
        assertThat(res.solvenciaBancaria().politica().anosAbaixoDoPiso()).isEmpty();
    }

    @Test
    @DisplayName("Modo Legado (corrigir_bugs=false): VPL 457.413,06 + blocos M67")
    void shouldMatchLegacyGoldenMaster_457413_06() {
        FcoProjectInputs inputs = FcoProjectInputs.defaultDutyCharque(true);
        FcoCalculationResult res = engine.calculate(inputs);

        // 1. Totais de Investimento e Carta Consulta
        assertThat(res.legacyExcelMode()).isTrue();
        assertRs(res.totalInvestimentosFixos(), "238909.36");
        assertRs(res.capitalGiroTotalEmpreendimento(), "108375.93");
        assertRs(res.gastoProjetoTotal(), "4427.18");
        assertRs(res.totalInvestimentos(), "351712.47");
        assertRs(res.bensServicosCartaConsulta(), "225336.54");
        assertRs(res.totalCartaConsulta(), "276419.43");
        assertRs(res.financiamentoFcoTotal(), "224900.92");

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

        // 3. Capital de Giro (NCG legado: financiamento de vendas com Bug 2)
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

        // 5. Retorno e VPL (Golden Master legado)
        assertRs(res.vplSomaFluxos1a6(), "809125.53");
        assertRs(res.vplLiquido(), "457413.06");
        assertRs(res.resumoInvestimento().invTotalEmpreendimentoRs(), "351712.47");
        assertRs(res.indicadoresViabilidade().vplLiquido12aaRs(), "457413.06");
        assertRs(res.indicadoresViabilidade().vpFluxosDescontadosRs(), "809125.53");
        assertRs(res.indicadoresViabilidade().paybackDescontadoAnos(), "2.64");
        assertThat(res.indicadoresViabilidade().paybackDescontadoMeses()
            .setScale(1, RoundingMode.HALF_EVEN)).isEqualByComparingTo(new BigDecimal("31.7"));

        // 6. Usos e Fontes + split realizado (legado: NCG ano 1 menor)
        assertRs(res.usosEFontes().usosTotalRs(), "420360.98");
        assertRs(res.usosEFontes().fontesTotalRs(), "420360.98");
        assertRs(res.usosEFontes().recursosPropriosRs(), "126811.55");
        assertRs(res.usosEFontes().recursosTerceirosGiroRs(), "68648.52");
        assertRs(res.usosFontesSplitRealizado().usosRealizadoRs(), "18000.00");
        assertRs(res.usosFontesSplitRealizado().usosARealizarRs(), "402360.98");
        assertRs(res.usosFontesSplitRealizado().fontesRealizadoRs(), "18000.00");
        assertRs(res.usosFontesSplitRealizado().fontesARealizarRs(), "402360.98");

        // 7. Solvência CFADS legado (mínimo 3,04x no Ano 2)
        assertSeries("cfads", res.solvenciaBancaria().cfadsRs(),
            new double[]{154797.97, 210128.77, 248825.94, 293994.98, 339330.46, 342189.03});
        assertSeries("icsd_cfads_ano_a_ano", res.solvenciaBancaria().icsdCfadsAnoAAno(),
            new double[]{11.71, 3.04, 4.34, 5.46, 6.73, 7.29});
        assertRs(res.solvenciaBancaria().mediaIcsdCfads(), "6.43");
        assertRs(res.solvenciaBancaria().politica().dscrMinimoObservado(), "3.04");

        // 8. Blocos M67 invariantes
        assertBlocosInvariantes(res, true);

        // Séries dependentes do modo (NCG com Bug 2)
        assertSeries("financiamento_vendas (Bug 2)", res.capitalGiroDetalhado().financiamentoVendasRs(),
            new double[]{11135.00, 13362.00, 15589.00, 17816.00, 20043.00, 20043.00});
        assertSeries("capital_giro_proprio", res.capitalGiroDetalhado().capitalGiroProprioRs(),
            new double[]{57293.04, 129288.64, 150201.36, 171114.08, 192026.79, 192026.79});

        // Análise vertical legada (Bug 1 desloca a embalagem dos Anos 3 e 4)
        assertSeries("custos_variaveis", res.analiseVertical().custosVariaveisRs(),
            new double[]{1955692.02, 2343142.28, 2743507.45, 3122709.56, 3480138.34, 3476661.98});
        assertSeries("custos_variaveis_pct_rob", res.analiseVertical().custosVariaveisPctRob(),
            new double[]{87.82, 87.68, 87.99, 87.64, 86.82, 86.73});
        assertSeries("margem_contribuicao", res.analiseVertical().margemContribuicaoRs(),
            new double[]{271307.98, 329257.72, 374292.55, 440490.44, 528461.66, 531938.02});
        assertSeries("lucro_operacional_pct_rob", res.analiseVertical().lucroOperacionalPctRob(),
            new double[]{8.78, 9.49, 10.27, 10.85, 11.29, 11.38});

        // Fluxo de caixa legado
        assertRs(res.fluxoCaixaDetalhado().irPagoRs().get(1), "44439.13");
        assertRs(res.fluxoCaixaDetalhado().aporteProprioFcRs().get(0), "126811.55");
        assertRs(res.fluxoCaixaDetalhado().recebimentosTotaisFcRs().get(0), "492423.71");
        assertRs(res.fluxoCaixaDetalhado().pagamentosTotaisFcRs().get(0), "300629.58");
    }

    @Test
    @DisplayName("Modo Corrigido (corrigir_bugs=true): VPL 354.310,08 + ICSD-CFADS mín. 2,97x + blocos M67")
    void shouldMatchCorrectedGoldenMaster_354310_08() {
        FcoProjectInputs inputs = FcoProjectInputs.defaultDutyCharque(false);
        FcoCalculationResult res = engine.calculate(inputs);

        // 1. Golden Master corrigido
        assertThat(res.legacyExcelMode()).isFalse();
        assertThat(inputs.modoCorrigido()).isTrue();
        assertRs(res.totalInvestimentosFixos(), "238909.36");
        assertRs(res.totalInvestimentos(), "377694.14");
        assertRs(res.resumoInvestimento().invTotalEmpreendimentoRs(), "377694.14");
        assertRs(res.financiamentoFcoTotal(), "224900.92");
        assertRs(res.vplLiquido(), "354310.08");
        assertRs(res.vplSomaFluxos1a6(), "732004.22");
        assertRs(res.indicadoresViabilidade().vplLiquido12aaRs(), "354310.08");
        assertRs(res.indicadoresViabilidade().vpFluxosDescontadosRs(), "732004.22");
        assertRs(res.indicadoresViabilidade().paybackDescontadoAnos(), "2.92");
        assertThat(res.indicadoresViabilidade().paybackDescontadoMeses()
            .setScale(1, RoundingMode.HALF_EVEN)).isEqualByComparingTo(new BigDecimal("35.0"));

        // 2. DRE corrigida (energia 57.440 kWh no Ano 1)
        assertSeries("CPV corrigido", res.custoProdutosVendidos(),
            new double[]{1729343.85, 2060001.19, 2390658.53, 2721315.87, 3051973.21, 3051973.21});
        assertSeries("Lucro Líquido corrigido", res.lucroLiquidoFinal(),
            new double[]{133317.36, 161307.03, 203821.74, 245948.09, 288074.44, 290286.69});
        assertSeries("EBITDA", res.dreDetalhada().ebitdaLajidaRs(),
            new double[]{212090.98, 275480.61, 338870.24, 402259.87, 465649.50, 465649.50});
        assertSeries("Juros FNO", res.dreDetalhada().jurosFinanciamentoFnoRs(),
            new double[]{13220.32, 17992.07, 13905.44, 10429.08, 6952.72, 3476.36});

        // 3. NCG corrigida (Bug 2 corrigido: financiamento de vendas = vendas a prazo × 20/360)
        assertSeries("NCG corrigida", res.totalNecessidadesGiro(),
            new double[]{203006.11, 242838.23, 282670.34, 322502.46, 362334.57, 362334.57});
        assertSeries("financiamento_vendas corrigido", res.capitalGiroDetalhado().financiamentoVendasRs(),
            new double[]{37116.67, 44540.00, 51963.33, 59386.67, 66810.00, 66810.00});
        assertSeries("capital_giro_proprio corrigido", res.capitalGiroDetalhado().capitalGiroProprioRs(),
            new double[]{83274.71, 160466.64, 186575.69, 212684.74, 238793.79, 238793.79});
        assertSeries("Variação NCG corrigida", res.variacaoAnualNcg(),
            new double[]{83274.71, 26109.05, 26109.05, 26109.05, 26109.05, 0.00});

        // 4. Fluxo de caixa corrigido
        assertSeries("Saldo Líquido corrigido", res.saldoLiquidoCaixa(),
            new double[]{191794.10, 122845.18, 166516.39, 208476.31, 250602.66, 137409.33});
        assertRs(res.fluxoCaixaDetalhado().irPagoRs().get(1), "44439.12");
        assertRs(res.fluxoCaixaDetalhado().aporteProprioFcRs().get(0), "152793.22");
        assertRs(res.fluxoCaixaDetalhado().recebimentosTotaisFcRs().get(0), "518405.35");
        assertRs(res.fluxoCaixaDetalhado().pagamentosTotaisFcRs().get(0), "326611.25");
        assertSeries("var_cap_giro_aplicacao", res.fluxoCaixaDetalhado().varCapGiroAplicacaoFcRs(),
            new double[]{83274.71, 26109.05, 26109.05, 26109.05, 26109.05, 0.00});

        // 5. Usos e Fontes + split realizado corrigido
        assertRs(res.usosEFontes().usosTotalRs(), "446342.65");
        assertRs(res.usosEFontes().fontesTotalRs(), "446342.65");
        assertRs(res.usosEFontes().recursosPropriosRs(), "152793.22");
        assertRs(res.usosFontesSplitRealizado().usosRealizadoRs(), "18000.00");
        assertRs(res.usosFontesSplitRealizado().usosARealizarRs(), "428342.65");
        assertRs(res.usosFontesSplitRealizado().fontesRealizadoRs(), "18000.00");
        assertRs(res.usosFontesSplitRealizado().fontesARealizarRs(), "428342.65");

        // 6. Solvência CFADS corrigido — mínimo 2,97x no Ano 2
        assertSeries("cfads corrigido", res.solvenciaBancaria().cfadsRs(),
            new double[]{128816.28, 204932.45, 243629.61, 288798.65, 334134.13, 342189.03});
        assertSeries("icsd_cfads corrigido", res.solvenciaBancaria().icsdCfadsAnoAAno(),
            new double[]{9.74, 2.97, 4.25, 5.36, 6.63, 7.29});
        assertRs(res.solvenciaBancaria().icsdCfadsAnoAAno().get(1), "2.97");
        assertRs(res.solvenciaBancaria().mediaIcsdCfads(), "6.04");
        assertRs(res.solvenciaBancaria().politica().dscrMinimoObservado(), "2.97");

        // 7. Análise vertical corrigida (sem o deslocamento de embalagem)
        assertSeries("custos_variaveis corrigidos", res.analiseVertical().custosVariaveisRs(),
            new double[]{1955692.05, 2343142.28, 2721734.12, 3100936.23, 3480138.34, 3476661.98});
        assertSeries("margem_contribuicao corrigida", res.analiseVertical().margemContribuicaoRs(),
            new double[]{271307.95, 329257.72, 396065.88, 462263.77, 528461.66, 531938.02});

        // 8. PEO/PEF corrigidos (sem anomalia HU12 no Ano 2)
        assertSeries("PEO corrigido", res.peoReais(),
            new double[]{622013.19, 615045.70, 596516.85, 584106.76, 574805.78, 571049.27});
        assertSeries("PEF corrigido", res.pefReais(),
            new double[]{622013.19, 1029656.80, 938587.38, 919060.78, 904426.18, 898515.51});

        // 9. Blocos M67 invariantes + Fleuriet
        assertBlocosInvariantes(res, false);
        // Fleuriet: NCG operacional Ano 1 = NCG total − recursos de terceiros (sem FNO giro)
        assertRs(res.capitalGiroDetalhado().ncgRs().get(0), "134357.59");
        // ST (saldo de tesouraria) = caixa acumulado; CDG = NCG + ST
        assertRs(res.capitalGiroDetalhado().saldoTesourariaRs().get(0), "191794.10");
        assertRs(res.capitalGiroDetalhado().cdgRs().get(0), "326151.69");
    }

    @Test
    @DisplayName("TIR delegada ao sidecar Python (mock): legado 47,16% / corrigido 40,25%")
    void tirDelegadaAoSidecarPython() {
        FcoCalculationResult legado = engineComTir("47.16")
            .calculate(FcoProjectInputs.defaultDutyCharque(true));
        assertThat(legado.indicadoresViabilidade().tirInterna6AnosPct())
            .isEqualByComparingTo(new BigDecimal("47.16"));

        FcoCalculationResult corrigido = engineComTir("40.25")
            .calculate(FcoProjectInputs.defaultDutyCharque(false));
        assertThat(corrigido.indicadoresViabilidade().tirInterna6AnosPct())
            .isEqualByComparingTo(new BigDecimal("40.25"));

        // Sem sidecar (M68): fallback interno Newton-Raphson + bisseção calcula
        // a TIR — mesmo algoritmo de engine.py._compute_irr → 40,25% corrigido.
        FcoCalculationResult semTir = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        assertThat(semTir.indicadoresViabilidade().tirInterna6AnosPct())
            .isEqualByComparingTo(new BigDecimal("40.25"));
    }

    @Test
    @DisplayName("Alias Python corrigir_bugs_planilha_legada sobrepõe legacyExcelMode (dual-mode explícito)")
    void flagCorrigirBugsPlanilhaLegadaFunciona() {
        // Simula o payload do BFF (mvps_inputs snake_case): o alias Python
        // corrigir_bugs_planilha_legada=true força o modo corrigido mesmo com
        // legacy_excel_mode=true no mesmo payload.
        com.fasterxml.jackson.databind.ObjectMapper om = new com.fasterxml.jackson.databind.ObjectMapper();
        FcoProjectInputs base = FcoProjectInputs.defaultDutyCharque(true);
        @SuppressWarnings("unchecked")
        Map<String, Object> mvps = om.convertValue(base, Map.class);
        mvps.put("legacy_excel_mode", true);
        mvps.put("corrigir_bugs_planilha_legada", true);

        FcoProjectInputs viaAliasCorrigido = om.convertValue(mvps, FcoProjectInputs.class);
        assertThat(viaAliasCorrigido.legacyExcelMode()).isFalse();
        assertRs(engine.calculate(viaAliasCorrigido).vplLiquido(), "354310.08");
    }

    // =====================================================================
    // M68 — contrato 22/22 e blocos analíticos
    // =====================================================================

    private static final List<String> SHARED_TOP_KEYS = List.of(
        "resumo_investimento", "usos_e_fontes", "usos_fontes_split_realizado",
        "dre_detalhada", "fluxo_caixa_detalhado", "capital_giro_detalhado",
        "projecao_anual", "analise_vertical", "indicadores_viabilidade",
        "solvencia_bancaria", "cronograma_divida", "cronograma_mensal_divida",
        "embalagem_detalhada", "analise_estresse", "analise_regime_tributario",
        "reforma_tributaria_consumo", "enquadramento_e_financiadores",
        "detalhamento_capex", "detalhamento_pessoal", "capa_documento",
        "auditoria_grafo", "trilha_auditoria");

    @SuppressWarnings("unchecked")
    private static FcoProjectInputs withOverrides(Map<String, Object> overrides) {
        com.fasterxml.jackson.databind.ObjectMapper om = new com.fasterxml.jackson.databind.ObjectMapper();
        Map<String, Object> map = om.convertValue(FcoProjectInputs.defaultDutyCharque(false), Map.class);
        map.putAll(overrides);
        return om.convertValue(map, FcoProjectInputs.class);
    }

    @Test
    @DisplayName("M68: contrato serializado expõe as 22/22 SHARED_TOP_KEYS do BFF Python")
    void m68Contrato22Chaves() {
        com.fasterxml.jackson.databind.ObjectMapper om = new com.fasterxml.jackson.databind.ObjectMapper();
        for (boolean legacy : List.of(true, false)) {
            FcoCalculationResult res = engine.calculate(FcoProjectInputs.defaultDutyCharque(legacy));
            @SuppressWarnings("unchecked")
            Map<String, Object> json = om.convertValue(res, Map.class);
            assertThat(json.keySet())
                .as("SHARED_TOP_KEYS (legacy=%s)", legacy)
                .containsAll(SHARED_TOP_KEYS);
        }
    }

    @Test
    @DisplayName("M68: analise_estresse — 4 cenários com valores de paridade Python")
    void m68AnaliseEstresse() {
        FcoCalculationResult res = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        Map<String, Object> stress = res.analiseEstresse();
        assertThat(stress).containsOnlyKeys(
            "receita_-10pct", "capex_+15pct", "mp_+10pct", "rampup_atrasado");

        Object[][] esperado = {
            // nome, vpl_liquido_rs, tir_pct, payback_descontado_anos (null = não recupera, BL-06), viavel
            {"receita_-10pct", "-275136.26", "-16.79", null, false},
            {"capex_+15pct", "295513.19", "34.18", "3.30", true},
            {"mp_+10pct", "-146187.41", "-1.64", null, false},
            {"rampup_atrasado", "10412.68", "12.75", "5.84", true},
        };
        for (Object[] e : esperado) {
            Object cenario = stress.get(e[0]);
            assertThat(cenario).isInstanceOf(FcoKpiDtos.CenarioEstresseDto.class);
            FcoKpiDtos.CenarioEstresseDto c = (FcoKpiDtos.CenarioEstresseDto) cenario;
            assertRs(c.vplLiquidoRs(), (String) e[1]);
            assertRs(c.tirPct(), (String) e[2]);
            if (e[3] == null) {
                assertThat(c.paybackDescontadoAnos()).as("%s payback", e[0]).isNull();
            } else {
                assertRs(c.paybackDescontadoAnos(), (String) e[3]);
            }
            assertThat(c.viavel()).as("%s viavel", e[0]).isEqualTo(e[4]);
        }

        // Coerência: estresse de custo/preço deteriora o VPL vs. baseline
        assertRs(res.vplLiquido(), "354310.08");
        FcoKpiDtos.CenarioEstresseDto mp =
            (FcoKpiDtos.CenarioEstresseDto) stress.get("mp_+10pct");
        assertThat(mp.vplLiquidoRs()).isLessThan(res.vplLiquido());
    }

    @Test
    @DisplayName("M68: enquadramento TO → FNO / Banco da Amazônia (BASA), porte EPP")
    void m68EnquadramentoToFnoBasa() {
        FcoCalculationResult res = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        FcoKpiDtos.EnquadramentoFinanciadoresDto eq = res.enquadramentoEFinanciadores();
        assertThat(eq.ufEmpreendimento()).isEqualTo("TO");
        assertThat(eq.fundoConstitucionalCompetente()).isEqualTo("FNO");
        assertThat(eq.instituicaoGestoraRegional()).isEqualTo("Banco da Amazônia (BASA)");
        assertThat(eq.enquadramentoSocietarioTributario())
            .isEqualTo("Empresa de Pequeno Porte (EPP - LC 123/2006)");
        assertThat(eq.alertaJurisdicaoPlanilha()).contains("FNO");
        assertThat(eq.linhasElegiveis()).hasSizeGreaterThanOrEqualTo(3); // FNO + BNDES + Pronampe
    }

    @Test
    @DisplayName("M68: auditoria_grafo — 106 nós / 256 arestas corrigido, metodo_tma fixo, WACC/CAPM")
    void m68AuditoriaGrafo() {
        FcoCalculationResult res = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        FcoKpiDtos.AuditoriaGrafoDto aud = res.auditoriaGrafo();
        assertThat(aud.modoCorrigido()).isTrue();
        assertThat(aud.nosCalculados()).isEqualTo(106);
        assertThat(aud.arestasAtivas()).isEqualTo(256);
        assertThat(aud.metodoTma()).isEqualTo("fixo");
        assertThat(aud.tmaEfetivaAa()).isEqualByComparingTo(new BigDecimal("0.1200"));
        assertThat(aud.regimeTributarioEfetivo()).isEqualTo("legado");
        assertThat(aud.regimeConsumoEfetivo()).isEqualTo("legado");
        assertThat(aud.icmsCreditoDetalhado()).isFalse();
        assertThat(aud.icmsStConsultivo()).isFalse();
        assertThat(aud.icmsStNota()).isEqualTo("ICMS-ST desativado (opt-in).");
        assertThat(aud.custoCapital().custoEquityAnual()).isEqualByComparingTo(new BigDecimal("0.15"));
        assertThat(aud.custoCapital().custoDividaPosImpostoAa()).isEqualByComparingTo(new BigDecimal("0.0528"));
        assertThat(aud.custoCapital().pesoEquity()).isEqualByComparingTo(new BigDecimal("0.4045"));
        assertThat(aud.custoCapital().pesoDivida()).isEqualByComparingTo(new BigDecimal("0.5955"));

        // metodo_tma="wacc" → TMA efetiva = w_e·ke + w_d·kd(1−IR) = 0,0921
        FcoCalculationResult wacc = engine.calculate(
            withOverrides(Map.of("metodoTma", "wacc")));
        assertThat(wacc.auditoriaGrafo().metodoTma()).isEqualTo("wacc");
        assertThat(wacc.auditoriaGrafo().tmaEfetivaAa())
            .isEqualByComparingTo(new BigDecimal("0.0921"));
    }

    @Test
    @DisplayName("M68: indicadores — TIR por horizonte (4), FCFF 53,98%, FCFE 112,13% (paridade Python)")
    void m68IndicadoresMultiHorizonteFcffFcfe() {
        FcoCalculationResult res = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        FcoKpiDtos.IndicadoresViabilidadeDto ind = res.indicadoresViabilidade();
        assertThat(ind.tirProjetoFcffPct()).isEqualByComparingTo(new BigDecimal("53.98"));
        assertThat(ind.tirAcionistaFcfePct()).isEqualByComparingTo(new BigDecimal("112.13"));
        assertThat(ind.tirPorHorizonte()).hasSize(4);
        Map<String, Object> h3 = ind.tirPorHorizonte().get(0);
        assertThat(h3.get("horizonte_anos")).isEqualTo(3);
        assertThat((BigDecimal) h3.get("tir_periodo_pct")).isEqualByComparingTo(new BigDecimal("13.59"));
        assertThat((BigDecimal) h3.get("tir_mensal_pct")).isEqualByComparingTo(new BigDecimal("1.07"));
        Map<String, Object> h6 = ind.tirPorHorizonte().get(3);
        assertThat((BigDecimal) h6.get("tir_periodo_pct")).isEqualByComparingTo(new BigDecimal("40.25"));
        assertThat((BigDecimal) h6.get("tir_anual_pct")).isEqualByComparingTo(new BigDecimal("40.25"));
    }

    @Test
    @DisplayName("M68: regimes tributários alternativos alteram IRPJ/CSLL e deduções")
    void m68RegimesTributarios() {
        FcoCalculationResult base = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        FcoKpiDtos.AnaliseRegimeTributarioDto regime = base.analiseRegimeTributario();
        assertThat(regime.regimeEfetivoSelecionado()).isEqualTo("legado");
        assertThat(regime.irpjCsllLucroRealRs()).hasSize(6);
        assertThat(regime.irpjCsllLucroPresumidoRs()).hasSize(6);
        assertThat(regime.dasSimplesAnexoIiRs()).hasSize(6);
        assertThat(regime.icmsDetalhado().convencao()).isEqualTo("simplificado_legado");
        assertSeries("icms_debito", regime.icmsDetalhado().debitoVendasRs(),
            new double[]{378590.00, 454308.00, 530026.00, 605744.00, 681462.00, 681462.00});

        // Lucro Presumido: presunção 8%/12% sobre ROB → carga efetiva diferente
        FcoCalculationResult lp = engine.calculate(
            withOverrides(Map.of("regimeTributario", "lucro_presumido")));
        assertSeries("lp irpj_csll_efetivo", lp.analiseRegimeTributario().irpjCsllEfetivoRs(),
            new double[]{50775.60, 60930.72, 72028.24, 85746.56, 99464.88, 99464.88});
        assertThat(lp.analiseRegimeTributario().irpjCsllEfetivoRs())
            .isNotEqualTo(base.analiseRegimeTributario().irpjCsllEfetivoRs());

        // Simples Anexo II: DAS unificado substitui ICMS+PIS/COFINS nas deduções
        FcoCalculationResult simp = engine.calculate(
            withOverrides(Map.of("regimeTributario", "simples_anexo_ii")));
        assertThat(simp.deducoesSobreVendas()).isNotEqualTo(base.deducoesSobreVendas());
        assertSeries("simples aliquota efetiva pct",
            base.analiseRegimeTributario().simplesAnexoIiAliquotaEfetivaPct(),
            new double[]{9.54, 9.82, 10.02, 10.16, 12.57, 12.57});
    }

    @Test
    @DisplayName("M68: ICMS-ST opt-in — bloco consultivo aditivo (111 nós), sem efeito no DRE baseline")
    void m68IcmsStConsultivo() {
        FcoCalculationResult base = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        assertThat(base.icmsSt()).isNull();

        FcoCalculationResult st = engine.calculate(withOverrides(Map.of(
            "aplicarIcmsSt", true,
            "pctVendasInterestaduais", new BigDecimal("0.30"),
            "aliquotaIcmsInternaDestino", new BigDecimal("0.18"))));
        assertThat(st.icmsSt()).isNotNull();
        assertThat(st.icmsSt().get("aplicavel")).isEqualTo(true);
        assertThat((List<?>) st.icmsSt().get("icms_st_a_recolher_rs")).hasSize(6);
        assertThat(st.auditoriaGrafo().icmsStConsultivo()).isTrue();
        assertThat(st.auditoriaGrafo().nosCalculados()).isEqualTo(111);

        // Consultivo: DRE/VPL do baseline não podem mudar
        assertThat(st.vplLiquido()).isEqualByComparingTo(base.vplLiquido());
        assertThat(st.deducoesSobreVendas()).isEqualTo(base.deducoesSobreVendas());
    }

    @Test
    @DisplayName("BL-01: csllEmCaixa=true estorna CSLL na autogeração e difere +1 ano sem dupla contagem")
    void bl01CsllEmCaixaSemDuplaContagem() {
        FcoCalculationResult base = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        FcoCalculationResult opt = engine.calculate(withOverrides(Map.of("csllEmCaixa", true)));

        // DRE e provisão CSLL inalteradas
        assertThat(opt.provisaoCsll()).isEqualTo(base.provisaoCsll());
        assertThat(opt.lucroLiquidoFinal()).isEqualTo(base.lucroLiquidoFinal());

        // Autogeração sobe exatamente pela CSLL do ano t; saldo líquido varia +csll[t] - csll_pago[t]
        for (int i = 0; i < 6; i++) {
            BigDecimal csllT = base.provisaoCsll().get(i);
            BigDecimal csllPagoT = (i == 0) ? BigDecimal.ZERO : base.provisaoCsll().get(i - 1);
            if (i == 5) csllPagoT = csllPagoT.add(csllT); // a do último ano sai no fechamento
            BigDecimal deltaAutog = opt.autogeracaoCaixa().get(i).subtract(base.autogeracaoCaixa().get(i));
            BigDecimal deltaSaldo = opt.saldoLiquidoCaixa().get(i).subtract(base.saldoLiquidoCaixa().get(i));
            assertThat(deltaAutog.subtract(csllT).abs()).isLessThanOrEqualTo(new BigDecimal("0.02"));
            assertThat(deltaSaldo.subtract(csllT.subtract(csllPagoT)).abs()).isLessThanOrEqualTo(new BigDecimal("0.02"));
        }

        // Diferimento de 1 ano melhora VPL frente à convenção de competência no próprio ano
        assertThat(opt.vplLiquido()).isGreaterThan(base.vplLiquido());
    }

    @Test
    @DisplayName("BL-04: dre_detalhada expõe ebit_lajir_rs e ebitda_lajida_real_rs (EBIT + depreciação)")
    void bl04DreExpoeEbitEEbitdaReal() {
        FcoCalculationResult base = engine.calculate(FcoProjectInputs.defaultDutyCharque(false));
        FcoKpiDtos.DreDetalhadaDto dre = base.dreDetalhada();

        // Compatibilidade Golden Master preservada em ebitda_lajida_rs (= EBIT)
        assertRs(dre.ebitdaLajidaRs().get(0), "212090.98");
        assertRs(dre.ebitLajirRs().get(0), "212090.98");
        // Canônico Python: soma sem arredondar (212090.98400… + 14037.6244 = 226128.6084) e só então mq(x, 2)
        assertRs(dre.ebitdaLajidaRealRs().get(0), "226128.61");
        for (int i = 0; i < 6; i++) {
            BigDecimal esperado = dre.ebitLajirRs().get(i).add(dre.depreciacaoFiscalRs().get(i));
            assertThat(dre.ebitdaLajidaRealRs().get(i).subtract(esperado).abs())
                .isLessThanOrEqualTo(new BigDecimal("0.02"));
        }
    }

    @Test
    @DisplayName("BL-06: horizonte > 6 anos (8 anos) não dispara IndexOutOfBounds e zera amortização após quitação")
    void bl06Horizonte8AnosSemCrashEAmortizacaoLimitada() {
        List<BigDecimal> curva8 = List.of(
            new BigDecimal("0.50"), new BigDecimal("0.60"), new BigDecimal("0.70"),
            new BigDecimal("0.80"), new BigDecimal("0.90"), new BigDecimal("0.90"),
            new BigDecimal("0.90"), new BigDecimal("0.90")
        );
        FcoCalculationResult res = engine.calculate(withOverrides(Map.of("curvaOcupacaoCapacidade", curva8)));
        assertThat(res.cronogramaDivida()).hasSize(8);
        assertThat(res.cronogramaDivida().get(6).amortizacaoPrincipalRs()).isEqualByComparingTo("0.00");
        assertThat(res.cronogramaDivida().get(7).amortizacaoPrincipalRs()).isEqualByComparingTo("0.00");
        assertThat(res.cronogramaDivida().get(7).saldoDevedorFinalRs()).isEqualByComparingTo("0.00");
        BigDecimal totalAmort = res.cronogramaDivida().stream()
            .map(FcoKpiDtos.CronogramaDividaAnoDto::amortizacaoPrincipalRs)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        assertThat(totalAmort.subtract(res.financiamentoFcoTotal()).abs())
            .isLessThanOrEqualTo(new BigDecimal("0.05"));
    }

    @Test
    @DisplayName("BL-06: payback descontado retorna null (INDEFINIDO) quando investimento não se recupera")
    void bl06PaybackNullQuandoNaoRecupera() {
        FcoCalculationResult res = engine.calculate(
            withOverrides(Map.of("precoVendaPrincipalKg", new BigDecimal("0.50")))
        );
        assertThat(res.indicadoresViabilidade().paybackDescontadoAnos()).isNull();
        assertThat(res.indicadoresViabilidade().paybackDescontadoMeses()).isNull();
    }
}
