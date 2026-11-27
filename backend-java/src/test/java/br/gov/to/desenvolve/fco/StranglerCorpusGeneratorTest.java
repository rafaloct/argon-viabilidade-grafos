package br.gov.to.desenvolve.fco;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Random;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

import net.jqwik.api.RandomGenerator;

/**
 * Gerador de casos {@code jqwik_random} do Corpus Strangler (FILA-STRAN-01):
 * amostra o espaço de mutação jqwik de forma determinística (seed por caso)
 * e emite um JSONL de inputs para o gerador Python mesclar no corpus
 * versionado (o motor Python computa o {@code expected} golden de todos).
 *
 * <p>Desligado por padrão; ativação:
 * {@code ./mvnw -q test -Dtest=StranglerCorpusGeneratorTest
 *      -Dstrangler.generate=500 -Dstrangler.out=target/strangler_jqwik_cases.jsonl}
 */
class StranglerCorpusGeneratorTest {

    /** Semente-base da série de casos (regerar o corpus é reproduzível). */
    private static final long SEED_BASE = 42_111L;

    @Test
    void gerarCasosJqwik() throws IOException {
        int n = Integer.getInteger("strangler.generate", -1);
        Assumptions.assumeTrue(n > 0,
                "geração desligada (defina -Dstrangler.generate=N)");
        Path out = Paths.get(System.getProperty("strangler.out",
                "target/strangler_jqwik_cases.jsonl"));
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        RandomGenerator<Map<String, Object>> gen =
                StranglerSupport.mutationArbitrary().generator(100);
        try (BufferedWriter w = Files.newBufferedWriter(out)) {
            for (int i = 0; i < n; i++) {
                Map<String, Object> inputs = gen.next(new Random(SEED_BASE + i)).value();
                Map<String, Object> line = new LinkedHashMap<>();
                line.put("id", "jqwik_%04d".formatted(i));
                line.put("kind", "jqwik_random");
                line.put("preset_id", "charque_bovino");
                line.put("inputs", inputs);
                w.write(StranglerSupport.MAPPER.writeValueAsString(line));
                w.newLine();
            }
        }
        System.out.printf("strangler jqwik corpus: %d casos -> %s%n", n, out);
    }
}
