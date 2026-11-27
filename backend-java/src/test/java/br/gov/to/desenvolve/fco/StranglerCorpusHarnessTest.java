package br.gov.to.desenvolve.fco;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Stream;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;

/**
 * Harness do Corpus Strangler Python×Java (FILA-STRAN-01) — padrão GitHub
 * Scientist: o motor Java é executado em paralelo contra a referência Python
 * sobre o mesmo corpus versionado e toda divergência é registrada.
 *
 * <p><b>Modo amostra (default, gate de PR):</b> replay de ~120 casos por
 * stride determinístico sobre {@code strangler_corpus.jsonl}, exigindo
 * diferença zero em todos os paths esperados — exceto as tolerâncias de
 * {@code strangler_known_diffs.json} (manifesto emitido pelo harness
 * completo): {@code pairs.<caso>.<path>} tolera um par específico,
 * {@code pairs.<caso>."*"} tolera o caso inteiro (crash/coverage gap Java) e
 * {@code paths.<path>} tolera um path divergente em 100% dos casos avaliados.
 *
 * <p><b>Modo harness completo</b> ({@code -Dstrangler.harness=full
 * -Dstrangler.out=<path>}): avalia TODOS os casos e emite
 * {@code {"id","metrics":{path:"v"}} | {"id","error":"…"}} por linha para o
 * orquestrador Python ({@code scripts/run_strangler_harness.py}), que produz o
 * relatório de paridade e alimenta o ledger de evidência 7–14d.
 */
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class StranglerCorpusHarnessTest {

    private static final int SAMPLE_TARGET = 120;

    private Map<String, JsonNode> casesById = new LinkedHashMap<>();
    private Map<String, Set<String>> knownDiffs = new LinkedHashMap<>();
    private Set<String> globalDiffPaths = new LinkedHashSet<>();

    @BeforeAll
    void loadCorpus() throws IOException {
        for (JsonNode caso : StranglerSupport.loadCases(
                StranglerSupport.corpusPath(System.getProperty("strangler.corpus")))) {
            casesById.put(caso.get("id").asText(), caso);
        }
        Path knownPath = StranglerSupport.knownDiffsPath(System.getProperty("strangler.known.diffs"));
        if (knownPath != null && Files.exists(knownPath)) {
            JsonNode manifest = StranglerSupport.MAPPER.readTree(Files.readAllBytes(knownPath));
            manifest.path("pairs").fields().forEachRemaining(e -> {
                Set<String> paths = new LinkedHashSet<>();
                e.getValue().fieldNames().forEachRemaining(paths::add);
                knownDiffs.put(e.getKey(), paths);
            });
            manifest.path("paths").fieldNames().forEachRemaining(globalDiffPaths::add);
        }
    }

    // ---------------------------------------------------------------------
    // Gate de PR — amostra determinística com diferença zero
    // ---------------------------------------------------------------------

    Stream<String> sampledIds() {
        List<String> ids = new ArrayList<>(casesById.keySet());
        int stride = Math.max(1, ids.size() / SAMPLE_TARGET);
        List<String> out = new ArrayList<>();
        for (int i = 0; i < ids.size(); i += stride) {
            out.add(ids.get(i));
        }
        return out.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("sampledIds")
    void replayAmostraComDiferencaZero(String id) throws Exception {
        Assumptions.assumeTrue(System.getProperty("strangler.harness") == null,
                "modo harness completo: replay de amostra desligado");
        JsonNode caso = casesById.get(id);
        if (knownDiffs.getOrDefault(id, Set.of()).contains("*")) {
            return; // caso com divergência de caso inteiro (crash/coverage gap)
        }
        FcoProjectInputs inputs = StranglerSupport.MAPPER.treeToValue(
                caso.get("inputs"), FcoProjectInputs.class);
        List<String> paths = new ArrayList<>();
        caso.get("expected").fieldNames().forEachRemaining(paths::add);
        Map<String, String> metrics = StranglerSupport.metricsOf(inputs, paths);
        Set<String> skip = knownDiffs.getOrDefault(id, Set.of());

        List<String> diffs = new ArrayList<>();
        caso.get("expected").fields().forEachRemaining(f -> {
            String path = f.getKey();
            String esperado = f.getValue().asText();
            if (skip.contains(path) || globalDiffPaths.contains(path)) {
                return; // diff conhecido e registrado no manifesto
            }
            String atual = metrics.get(path);
            if (esperado.equals(ParityPaths.BEYOND_F64)) {
                if (atual == null || atual.equals(ParityPaths.INDEFINIDO)) {
                    diffs.add(path + " esperado=BEYOND_F64 atual=" + atual);
                }
                return;
            }
            if (!esperado.equals(atual)) {
                diffs.add(path + " esperado=" + esperado + " atual=" + atual);
            }
        });
        assertThat(diffs).as("divergências no caso %s", id).isEmpty();
    }

    // ---------------------------------------------------------------------
    // Harness completo — emite métricas JSONL para o orquestrador Python
    // ---------------------------------------------------------------------

    @Test
    void harnessCompleto() throws IOException {
        Assumptions.assumeTrue(System.getProperty("strangler.harness") != null,
                "modo harness completo desligado (defina -Dstrangler.harness=full)");
        Path out = Paths.get(System.getProperty("strangler.out",
                "target/strangler_java_metrics.jsonl"));
        if (out.getParent() != null) {
            Files.createDirectories(out.getParent());
        }
        int ok = 0;
        int erros = 0;
        try (BufferedWriter w = Files.newBufferedWriter(out)) {
            for (JsonNode caso : casesById.values()) {
                ObjectNode line = StranglerSupport.MAPPER.createObjectNode();
                String id = caso.get("id").asText();
                line.put("id", id);
                try {
                    FcoProjectInputs inputs = StranglerSupport.MAPPER.treeToValue(
                            caso.get("inputs"), FcoProjectInputs.class);
                    List<String> paths = new ArrayList<>();
                    caso.get("expected").fieldNames().forEachRemaining(paths::add);
                    line.set("metrics", StranglerSupport.MAPPER.valueToTree(
                            StranglerSupport.metricsOf(inputs, paths)));
                    ok++;
                } catch (Exception e) {
                    line.put("error", e.getClass().getSimpleName()
                            + (e.getMessage() == null ? "" : ": " + e.getMessage()));
                    erros++;
                }
                w.write(StranglerSupport.MAPPER.writeValueAsString(line));
                w.newLine();
            }
        }
        System.out.printf("strangler harness: %d casos ok, %d erros -> %s%n", ok, erros, out);
    }
}
