package br.gov.to.desenvolve.fco;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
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

    private static final Pattern SEG = Pattern.compile("([^.\\[\\]]+)|\\[(-?\\d+)\\]");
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
            Object atual = extract(out, path);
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
            String atual2dp = atual == null ? "<ausente>" : format2(atual);
            if (!esperado.equals(atual2dp)) {
                diffs.add(path + " esperado=" + esperado + " atual=" + atual2dp);
            }
        });
        assertThat(diffs).as("divergências monetárias no caso %s", id).isEmpty();
    }

    /** {@code a.b}, {@code a.b[i]}, {@code a[i].b} — índice negativo conta do fim. */
    private static Object extract(Map<String, Object> payload, String path) {
        Object cur = payload;
        for (String seg : path.split("\\.")) {
            Matcher m = SEG.matcher(seg);
            int pos = 0;
            while (m.find()) {
                pos = m.end();
                if (m.group(1) != null) {
                    cur = ((Map<?, ?>) cur).get(m.group(1));
                } else {
                    List<?> l = (List<?>) cur;
                    int i = Integer.parseInt(m.group(2));
                    cur = l.get(i < 0 ? l.size() + i : i);
                }
                if (cur == null) {
                    return null;
                }
            }
            if (pos != seg.length()) {
                throw new IllegalArgumentException("segmento inválido: " + seg);
            }
        }
        return cur;
    }

    /** setScale(2, HALF_EVEN) + toPlainString; "-0.00" normaliza para "0.00". */
    private static String format2(Object v) {
        BigDecimal bd = v instanceof BigDecimal b ? b : new BigDecimal(v.toString());
        BigDecimal r = bd.setScale(2, RoundingMode.HALF_EVEN);
        return r.compareTo(BigDecimal.ZERO) == 0 ? "0.00" : r.toPlainString();
    }
}
