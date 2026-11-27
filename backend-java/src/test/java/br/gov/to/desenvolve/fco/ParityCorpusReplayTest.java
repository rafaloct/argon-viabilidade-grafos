package br.gov.to.desenvolve.fco;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;

/**
 * Replay exaustivo do corpus diferencial de paridade Python x Java
 * (FILA-PARITY-01 — spec em {@code docs/AGENDA-PESQUISA-2026-11-26.md}).
 *
 * <p>{@code tests/parity/parity_corpus.jsonl} é gerado por
 * {@code scripts/generate_parity_corpus.py} com os presets TO, bordas de
 * arredondamento (0.005/0.015/dízimas) e inversões de sinal. Cada linha traz os
 * valores monetários de referência (2dp, HALF_EVEN) do motor Python; este teste
 * recalcula cada caso no core Java e exige diferença 0.00 em todos os
 * {@code PARITY_MONETARY_PATHS} — o aceite de paridade centavo a centavo.
 */
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ParityCorpusReplayTest {

    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    /** Parser idêntico ao INPUT_CLONER do motor: float -> BigDecimal.valueOf. */
    private static final ObjectMapper MAPPER = new ObjectMapper()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    private final FcoCalculationEngineService engine = new FcoCalculationEngineService();
    private Map<String, JsonNode> casesById;

    private static Path corpusPath() {
        for (Path c : List.of(
                Paths.get("tests", "parity", "parity_corpus.jsonl"),
                Paths.get("..", "tests", "parity", "parity_corpus.jsonl"))) {
            if (Files.exists(c)) {
                return c;
            }
        }
        throw new IllegalStateException("parity_corpus.jsonl não encontrado no working dir");
    }

    @BeforeAll
    void loadCorpus() throws IOException {
        casesById = new LinkedHashMap<>();
        for (String line : Files.readAllLines(corpusPath())) {
            if (line.isBlank()) {
                continue;
            }
            JsonNode caso = MAPPER.readTree(line);
            casesById.put(caso.get("id").asText(), caso);
        }
    }

    Stream<String> caseIds() {
        return casesById.keySet().stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("caseIds")
    void replayCasoComDiferencaZero(String id) throws Exception {
        JsonNode caso = casesById.get(id);
        FcoProjectInputs inputs = MAPPER.treeToValue(caso.get("inputs"), FcoProjectInputs.class);
        FcoCalculationResult res = engine.calculate(inputs);
        Map<String, Object> out = MAPPER.convertValue(res, MAP);

        List<String> diffs = new ArrayList<>();
        caso.get("expected").fields().forEachRemaining(f -> {
            String path = f.getKey();
            String esperado = f.getValue().asText();
            Object atual = ParityPaths.extract(out, path);
            if (esperado.equals("BEYOND_F64")) {
                // Magnitude fora da faixa de centavos exatos em double (~9e12):
                // o gate 0.00 não se aplica; o path deve existir e ser numérico.
                if (atual == null) {
                    diffs.add(path + " esperado=BEYOND_F64 atual=<ausente>");
                } else {
                    new BigDecimal(atual.toString());
                }
                return;
            }
            String atual2dp = atual == null ? "<ausente>" : ParityPaths.format2(atual);
            if (!esperado.equals(atual2dp)) {
                diffs.add(path + " esperado=" + esperado + " atual=" + atual2dp);
            }
        });
        assertThat(diffs).as("divergências monetárias no caso %s", id).isEmpty();
    }
}
