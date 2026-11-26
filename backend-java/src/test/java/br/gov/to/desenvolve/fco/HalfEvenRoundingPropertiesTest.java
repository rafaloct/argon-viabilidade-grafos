package br.gov.to.desenvolve.fco;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;
import java.util.Map;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;
import net.jqwik.api.constraints.BigRange;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;

/**
 * Propriedades jqwik do contrato HALF_EVEN (FILA-PARITY-01): idempotência,
 * simetria de sinal, distância ≤ meio-centavo, empate sempre para o dígito par
 * e amostragem aleatória do corpus diferencial (complemento ao replay exaustivo
 * de {@link ParityCorpusReplayTest}).
 */
class HalfEvenRoundingPropertiesTest {

    private static final RoundingMode HE = RoundingMode.HALF_EVEN;
    private static final BigDecimal HALF_CENT = new BigDecimal("0.005");
    private static final BigDecimal CEM = new BigDecimal("100");
    private static final BigInteger DOIS = BigInteger.valueOf(2);

    private static final ObjectMapper MAPPER = new ObjectMapper()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
    private final FcoCalculationEngineService engine = new FcoCalculationEngineService();

    /** Lei fundamental: empate na 3ª casa (…x.x5 exata) vai para o centavo par. */
    @ParameterizedTest(name = "setScale(2, HE) de {0} = {1}")
    @CsvSource({
        "0.005,  0.00",
        "0.015,  0.02",
        "0.025,  0.02",
        "0.045,  0.04",
        "1.005,  1.00",
        "2.675,  2.68",
        "2.685,  2.68",
        "10.005, 10.00",
        "99.995, 100.00",
        "-0.005, 0.00",
        "-0.015, -0.02",
        "-2.675, -2.68"
    })
    void bordasMeioCentavoVaoAoPar(String entrada, String esperado) {
        assertThat(new BigDecimal(entrada).setScale(2, HE))
            .isEqualByComparingTo(new BigDecimal(esperado));
    }

    @Property(tries = 500)
    void halfEvenIdempotenteSimetricoEDistanciaLimitada(
            @ForAll @BigRange(min = "-1000000000", max = "1000000000") BigDecimal v) {
        BigDecimal q = v.setScale(2, HE);
        assertThat(q.setScale(2, HE)).isEqualByComparingTo(q);          // idempotência
        assertThat(v.negate().setScale(2, HE)).isEqualByComparingTo(q.negate()); // simetria
        assertThat(q.subtract(v).abs()).isLessThanOrEqualTo(HALF_CENT);  // distância
    }

    /** Empates construídos aleatoriamente (centavos + 0.005) caem sempre no par. */
    @Property(tries = 500)
    void empateSempreCaiNoCentavoPar(@ForAll("empatesMeioCentavo") BigDecimal empate) {
        BigDecimal q = empate.setScale(2, HE);
        assertThat(q.subtract(empate).abs()).isEqualByComparingTo(HALF_CENT);
        assertThat(q.multiply(CEM).toBigIntegerExact().mod(DOIS)).isEqualTo(BigInteger.ZERO);
    }

    @Provide
    Arbitrary<BigDecimal> empatesMeioCentavo() {
        return Arbitraries.longs().between(-100_000_000L, 100_000_000L)
            .map(cents -> BigDecimal.valueOf(cents).movePointLeft(2).add(HALF_CENT));
    }

    /** O motor inteiro herda a lei: VPL(-x de entradas espelhadas) é consistente. */
    @Property(tries = 20)
    void motorReproduzInvarianteUsosFontes(
            @ForAll("presetsDoCorpus") Map<String, Object> inputs) throws Exception {
        FcoProjectInputs in = MAPPER.convertValue(inputs, FcoProjectInputs.class);
        FcoCalculationResult res = engine.calculate(in);
        BigDecimal residuo = res.solvenciaBancaria().invarianteUsosFontesResiduoRs();
        assertThat(residuo.abs()).isLessThanOrEqualTo(HALF_CENT);
    }

    @Provide
    Arbitrary<Map<String, Object>> presetsDoCorpus() throws Exception {
        java.nio.file.Path corpus = java.nio.file.Paths.get("tests", "parity", "parity_corpus.jsonl");
        if (!java.nio.file.Files.exists(corpus)) {
            corpus = java.nio.file.Paths.get("..", "tests", "parity", "parity_corpus.jsonl");
        }
        java.util.List<Map<String, Object>> linhas = new java.util.ArrayList<>();
        for (String line : java.nio.file.Files.readAllLines(corpus)) {
            if (line.isBlank()) {
                continue;
            }
            Map<String, Object> caso = MAPPER.readValue(line, new com.fasterxml.jackson.core.type.TypeReference<>() {});
            linhas.add((Map<String, Object>) caso.get("inputs"));
        }
        return Arbitraries.of(linhas);
    }
}
