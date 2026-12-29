package br.gov.to.desenvolve.fco;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoKpiDtos;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;
import br.gov.to.desenvolve.fco.engine.LegalFramingService;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Testes unitários e de integração do enquadramento oficial de porte (GAP-04 / DIV-04)
 * no Java Core — paridade 1:1 com {@code src/legal.py} e {@code tests/test_legal.py}.
 */
class LegalFramingServiceTest {

    private final LegalFramingService service = new LegalFramingService();
    private final FcoCalculationEngineService engine = new FcoCalculationEngineService();
    private final ObjectMapper om = new ObjectMapper();

    @Test
    @DisplayName("GAP-04: 6 faixas oficiais FNO / BNDES (incl. Pequena-Média R$ 4,8M–16M, Médio I/II e Grande > 300M)")
    void seisFaixasOficiaisFnoBndes() {
        Object[][] casos = {
            {"81000",     "MINI_MICRO",    "MEI",                     false},
            {"360000",    "MINI_MICRO",    "Microempresa",            false},
            {"4800000",   "PEQUENO",       "Empresa de Pequeno Porte",false},
            {"4800001",   "PEQUENO_MEDIO", "Pequena-Média Empresa",   false},
            {"16000000",  "PEQUENO_MEDIO", "Pequena-Média Empresa",   false},
            {"16000001",  "MEDIO_I",       "Médio Porte I",           true},
            {"90000000",  "MEDIO_I",       "Médio Porte I",           true},
            {"90000001",  "MEDIO_II",      "Médio Porte II",          true},
            {"300000000", "MEDIO_II",      "Médio Porte II",          true},
            {"300000001", "GRANDE",        "Grande Empresa",          true},
        };
        for (Object[] c : casos) {
            FcoKpiDtos.EnquadramentoFinanciadoresDto dto = service.matchFinancingLines(
                "TO", "INDUSTRIA", false, new BigDecimal((String) c[0]));
            assertThat(dto.porteFnoCodigo()).as("ROB=%s", c[0]).isEqualTo(c[1]);
            assertThat(dto.enquadramentoSocietarioTributario()).as("ROB=%s", c[0]).contains((String) c[2]);
            assertThat(dto.enquadramentoDetalhado().get("vedacao_maquinas_importadas_ativa"))
                .as("vedacao importados ROB=%s", c[0])
                .isEqualTo(c[3]);
        }
    }

    @Test
    @DisplayName("GAP-04: Grupo Econômico — coligada >= 10% ou ingerência entra; < 10% sem ingerência fica fora")
    void grupoEconomicoColigadas10PctEIngerencia() {
        List<Map<String, Object>> coligadas = List.of(
            Map.of("razao_social", "Coligada 10%", "pct_participacao", 10.0, "ingerencia", false, "rob_anual_rs", 4_000_000.0),
            Map.of("razao_social", "Investida 9.9%", "pct_participacao", 9.9, "ingerencia", false, "rob_anual_rs", 50_000_000.0),
            Map.of("razao_social", "Gerida 5%", "pct_participacao", 5.0, "ingerencia", true, "rob_anual_rs", 12_000_000.0)
        );

        FcoKpiDtos.EnquadramentoFinanciadoresDto dto = service.matchFinancingLines(
            "TO", "INDUSTRIA", false, new BigDecimal("2000000"),
            null, coligadas, null, false, BigDecimal.ZERO,
            "IMPLANTACAO", null, "INDIVIDUAL", List.of(), Map.of()
        );

        assertThat(dto.porteFnoCodigo()).isEqualTo("MEDIO_I");
        assertThat((BigDecimal) dto.enquadramentoDetalhado().get("rob_enquadramento_rs"))
            .isEqualByComparingTo(new BigDecimal("18000000.00"));
        assertThat(dto.enquadramentoDetalhado().get("criterio_determinante")).isEqualTo("GRUPO_ECONOMICO");
        assertThat(dto.enquadramentoDetalhado().get("vedacao_maquinas_importadas_ativa")).isEqualTo(true);
        assertThat(dto.linhasElegiveis()).noneMatch(l -> l.linha().contains("Pronampe"));
    }

    @Test
    @DisplayName("GAP-04: RABAP rural redutor 50% — pecuária leiteira e piscicultura (vs avicultura integrada sem redutor)")
    void rabapRedutor50LeiteEPiscicultura() {
        // Leite R$ 8M -> 50% = R$ 4M -> PEQUENO
        FcoKpiDtos.EnquadramentoFinanciadoresDto leite = service.matchFinancingLines(
            "TO", "AGROPECUARIA", false, new BigDecimal("8000000"),
            null, List.of(), "pecuaria_leiteira", false, BigDecimal.ZERO,
            "IMPLANTACAO", null, "INDIVIDUAL", List.of(), Map.of()
        );
        assertThat(leite.porteFnoCodigo()).isEqualTo("PEQUENO");
        assertThat((BigDecimal) leite.enquadramentoDetalhado().get("rob_enquadramento_rs"))
            .isEqualByComparingTo(new BigDecimal("4000000.00"));

        // Piscicultura R$ 18M + R$ 2M outras receitas = R$ 20M -> 50% = R$ 10M -> PEQUENO_MEDIO
        FcoKpiDtos.EnquadramentoFinanciadoresDto peixe = service.matchFinancingLines(
            "TO", "AGROPECUARIA", false, new BigDecimal("18000000"),
            null, List.of(), "piscicultura", false, new BigDecimal("2000000"),
            "IMPLANTACAO", null, "INDIVIDUAL", List.of(), Map.of()
        );
        assertThat(peixe.porteFnoCodigo()).isEqualTo("PEQUENO_MEDIO");
        assertThat(peixe.enquadramentoDetalhado().get("vedacao_maquinas_importadas_ativa")).isEqualTo(false);

        // Avicultura INTEGRADA não recebe redutor
        assertThat(LegalFramingService.resolverAtividadeRabapRedutor50("avicultura integrada")).isNull();
        assertThat(LegalFramingService.resolverAtividadeRabapRedutor50("avicultura nao integrada"))
            .isEqualTo("AVICULTURA_NAO_INTEGRADA");
    }

    @Test
    @DisplayName("GAP-04: Condomínio rural assume maior RBA e Cooperativa aplica regra 70% + 1 Grande contamina")
    void condominioECooperativaRural() {
        FcoKpiDtos.EnquadramentoFinanciadoresDto cond = service.matchFinancingLines(
            "TO", "AGROPECUARIA", false, new BigDecimal("1000000"),
            null, List.of(), null, false, BigDecimal.ZERO,
            "IMPLANTACAO", null, "CONDOMINIO",
            List.of(300_000.0, 12_000_000.0), Map.of()
        );
        assertThat(cond.porteFnoCodigo()).isEqualTo("PEQUENO_MEDIO");
        assertThat(cond.enquadramentoDetalhado().get("criterio_determinante")).isEqualTo("CONDOMINIO_MAIOR_RBA");

        // Cooperativa 70% Mini+Pequeno -> PEQUENO
        FcoKpiDtos.EnquadramentoFinanciadoresDto coopPeq = service.matchFinancingLines(
            "TO", "AGROPECUARIA", false, new BigDecimal("10000000"),
            null, List.of(), null, false, BigDecimal.ZERO,
            "IMPLANTACAO", null, "COOPERATIVA",
            List.of(), Map.of("MINI", 50, "PEQUENO", 25, "PEQUENO_MEDIO", 25)
        );
        assertThat(coopPeq.porteFnoCodigo()).isEqualTo("PEQUENO");

        // 1 único associado Grande contamina 99 Mini -> GRANDE
        FcoKpiDtos.EnquadramentoFinanciadoresDto coopContam = service.matchFinancingLines(
            "TO", "AGROPECUARIA", false, new BigDecimal("500000"),
            null, List.of(), null, false, BigDecimal.ZERO,
            "IMPLANTACAO", null, "COOPERATIVA",
            List.of(), Map.of("MINI", 99, "GRANDE", 1)
        );
        assertThat(coopContam.porteFnoCodigo()).isEqualTo("GRANDE");
        assertThat(coopContam.enquadramentoDetalhado().get("criterio_determinante"))
            .isEqualTo("COOPERATIVA_CONTAMINACAO_GRANDE");
        assertThat(coopContam.linhasElegiveis()).noneMatch(l -> l.linha().contains("Pronampe"));
    }

    @Test
    @DisplayName("GAP-04: FcoCalculationEngineService integra rob_grupo_economico_rs via alias snake_case sem alterar VPL Golden Master")
    @SuppressWarnings("unchecked")
    void engineIntegraGrupoEconomicoViaJsonAlias() {
        Map<String, Object> map = om.convertValue(FcoProjectInputs.defaultDutyCharque(false), Map.class);
        map.put("rob_grupo_economico_rs", new BigDecimal("12000000.00"));
        FcoProjectInputs inputs = om.convertValue(map, FcoProjectInputs.class);

        FcoCalculationResult res = engine.calculate(inputs);
        assertThat(res.indicadoresViabilidade().vplLiquido12aaRs())
            .isEqualByComparingTo(new BigDecimal("354310.08"));
        assertThat(res.enquadramentoEFinanciadores().porteFnoCodigo()).isEqualTo("PEQUENO_MEDIO");
        assertThat(res.enquadramentoEFinanciadores().enquadramentoSocietarioTributario())
            .contains("Pequena-Média");
    }
}
