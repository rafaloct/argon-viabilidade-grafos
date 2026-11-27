package br.gov.to.desenvolve.fco;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import br.gov.to.desenvolve.fco.engine.FcoCalculationEngineService;

/**
 * Suporte compartilhado do Corpus Strangler Python×Java (FILA-STRAN-01):
 * localização/carregamento do corpus versionado, extração de métricas do
 * {@link FcoCalculationResult} no formato canônico e o espaço de mutação
 * jqwik determinístico (espelho do lado hypothesis em
 * {@code scripts/generate_strangler_corpus.py}).
 *
 * <p>A mutação é um {@link Arbitrary} de seeds jqwik materializado por
 * {@link #inputsFromSeed(long)} via {@link Random} — determinístico por seed,
 * usado tanto pelo gerador de linhas ({@link StranglerCorpusGeneratorTest})
 * quanto pelas propriedades de invariante ({@link StranglerJqwikMutationTest}).
 */
final class StranglerSupport {

    static final ObjectMapper MAPPER = new ObjectMapper()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS)
            .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

    static final FcoCalculationEngineService ENGINE = new FcoCalculationEngineService();

    private static final Path DEFAULT_CORPUS = Paths.get(
            "tests", "parity", "strangler_corpus.jsonl");
    private static final Path DEFAULT_KNOWN_DIFFS = Paths.get(
            "tests", "parity", "strangler_known_diffs.json");

    private StranglerSupport() {
    }

    /** Localiza o corpus strangler (working dir = repo root ou backend-java/). */
    static Path corpusPath(String override) {
        if (override != null && !override.isBlank()) {
            return Paths.get(override);
        }
        for (Path c : List.of(DEFAULT_CORPUS, Paths.get("..").resolve(DEFAULT_CORPUS))) {
            if (Files.exists(c)) {
                return c;
            }
        }
        throw new IllegalStateException("strangler_corpus.jsonl não encontrado no working dir");
    }

    static Path knownDiffsPath(String override) {
        if (override != null && !override.isBlank()) {
            return Paths.get(override);
        }
        for (Path c : List.of(DEFAULT_KNOWN_DIFFS, Paths.get("..").resolve(DEFAULT_KNOWN_DIFFS))) {
            if (Files.exists(c)) {
                return c;
            }
        }
        return null;
    }

    static List<JsonNode> loadCases(Path corpus) throws IOException {
        List<JsonNode> out = new ArrayList<>();
        for (String line : Files.readAllLines(corpus)) {
            if (!line.isBlank()) {
                out.add(MAPPER.readTree(line));
            }
        }
        return out;
    }

    /**
     * Executa o motor Java e extrai as métricas {@code paths} no formato
     * canônico (2dp HALF_EVEN / sentinela INDEFINIDO / string literal).
     */
    static Map<String, String> metricsOf(FcoProjectInputs inputs, Iterable<String> paths)
            throws Exception {
        FcoCalculationResult res = ENGINE.calculate(inputs);
        Map<String, Object> out = MAPPER.convertValue(res, new TypeReference<>() {});
        Map<String, String> metrics = new LinkedHashMap<>();
        for (String p : paths) {
            Object v;
            try {
                v = ParityPaths.extract(out, p);
            } catch (RuntimeException e) {
                v = null;
            }
            metrics.put(p, ParityPaths.formatMetric(v));
        }
        return metrics;
    }

    /**
     * Espaço de mutação jqwik: seeds materializadas em inputs sobre o caso
     * canônico Duty Charque (defaults idênticos nos dois motores).
     */
    static Arbitrary<Map<String, Object>> mutationArbitrary() {
        return Arbitraries.longs().map(StranglerSupport::inputsFromSeed);
    }

    /** Materializa um cenário mutado deterministicamente a partir de {@code seed}. */
    @SuppressWarnings("unchecked")
    static Map<String, Object> inputsFromSeed(long seed) {
        Random r = new Random(seed);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("corrigir_bugs_planilha_legada", true);

        m.put("preco_venda_principal_kg", range(r, 0.005, 800.0));
        m.put("preco_venda_subproduto_kg", range(r, 0.0, 200.0));
        m.put("coef_materia_prima_por_kg", range(r, 0.0005, 4.0));
        m.put("preco_materia_prima_kg", range(r, 0.001, 300.0));
        m.put("coef_mat_secundario_por_kg", range(r, 0.0, 1.0));
        m.put("preco_mat_secundario_kg", range(r, 0.0, 50.0));
        m.put("capacidade_instalada_anual_kg", range(r, 1.0, 5_000_000.0));
        int anos = 2 + r.nextInt(7); // 2..8 anos na curva de ocupação
        List<Double> curva = new ArrayList<>(anos);
        for (int i = 0; i < anos; i++) {
            curva.add(range(r, 0.0, 1.0));
        }
        m.put("curva_ocupacao_capacidade", curva);
        m.put("tma_desconto_anual", range(r, -0.5, 0.6));
        m.put("encargos_sociais_pct", range(r, 0.0, 1.0));
        m.put("aliquota_icms_vendas", range(r, 0.0, 0.35));
        m.put("aliquota_pis_cofins_vendas", range(r, 0.0, 0.0925));
        m.put("aliquota_icms_energia", range(r, 0.0, 0.35));
        m.put("pct_financiamento_fomento", range(r, 0.0, 1.0));
        m.put("pct_capital_giro_associado", range(r, 0.0, 2.0));
        m.put("pct_vendas_a_prazo", range(r, 0.0, 1.0));
        m.put("pct_rob_desconto_duplicatas", range(r, 0.0, 1.0));
        m.put("taxa_juros_anual_pos_carencia", range(r, 0.0, 0.35));
        m.put("taxa_elaboracao_projeto_pct_fin", range(r, 0.0, 0.05));
        m.put("tarifa_energia_kwh", range(r, 0.005, 8.0));
        m.put("consumo_energia_cap_plena_kwh", range(r, 0.0, 500_000.0));
        m.put("terreno_realizado_rs", range(r, 0.0, 2_000_000.0));
        m.put("obras_civis_total_rs", range(r, 0.0, 3_000_000.0));
        m.put("maquinas_equipamentos_total_rs", range(r, 0.0, 3_000_000.0));
        m.put("moveis_utensilios_total_rs", range(r, 0.0, 300_000.0));
        m.put("veiculo_total_rs", range(r, 0.0, 500_000.0));
        m.put("instalacoes_total_rs", range(r, 0.0, 500_000.0));
        m.put("montagem_engenharia_total_rs", range(r, 0.0, 500_000.0));
        m.put("ensaios_operacionais_total_rs", range(r, 0.0, 200_000.0));
        m.put("treinamento_total_rs", range(r, 0.0, 200_000.0));
        m.put("folha_direta_anual_rs", range(r, 0.0, 10_000_000.0));
        m.put("folha_indireta_anual_rs", range(r, 0.0, 5_000_000.0));
        m.put("pro_labore_mensal_total_rs", range(r, 0.0, 100_000.0));
        m.put("outros_indiretos_adicionais_anual_rs", range(r, 0.0, 500_000.0));
        m.put("prazo_medio_vendas_dias", range(r, 0.0, 3650.0));
        m.put("prazo_estoque_mp_dias", range(r, 0.0, 365.0));
        m.put("prazo_estoque_ms_dias", range(r, 0.0, 365.0));
        m.put("prazo_estoque_pa_dias", range(r, 0.0, 365.0));
        m.put("prazo_caixa_minimo_dias", range(r, 0.0, 90.0));
        m.put("prazo_fornecedores_dias", range(r, 0.0, 365.0));
        m.put("prazo_desconto_duplicatas_dias", range(r, 0.0, 90.0));
        m.put("dscr_minimo_politica", range(r, 1.0, 2.0));

        m.put("regime_tributario", weighted(r, 5,
                "legado", "lucro_real", "lucro_presumido", "simples_anexo_ii"));
        m.put("regime_consumo", weighted(r, 5,
                "legado", "iva_dual", "iva_dual_transicao"));
        m.put("metodo_tma", weighted(r, 3, "fixo", "wacc"));
        m.put("metodo_depreciacao", weighted(r, 3, "agregado_legado", "in1700_item"));
        m.put("convencao_contagem", weighted(r, 3, "30/360", "ACT/365", "BUS/252"));
        m.put("modo_juros_carencia", weighted(r, 2, "PAY_INTEREST", "CAPITALIZE"));
        m.put("csll_em_caixa", r.nextBoolean());
        m.put("icms_credito_detalhado", r.nextInt(4) == 3);
        m.put("aplicar_icms_st", r.nextInt(8) == 7);
        m.put("aplicar_bonus_adimplencia", r.nextBoolean());
        m.put("incluir_tarifas_basa", r.nextBoolean());
        m.put("turnos_trabalho_8h", 1 + r.nextInt(3));
        m.put("mes_inicio_operacao", 1 + r.nextInt(12));
        m.put("industria_quimica", r.nextBoolean());
        m.put("pro_labore_classificacao", r.nextBoolean() ? "variavel" : "fixo");
        m.put("produto_cesta_basica", r.nextBoolean());
        m.put("ano_inicio_operacao", 2024 + r.nextInt(7));
        m.put("deduzir_divida_previa_cfads", r.nextBoolean());

        if (Boolean.TRUE.equals(m.get("icms_credito_detalhado"))) {
            m.put("aliquota_icms_compras", range(r, 0.0, 0.35));
            m.put("capex_gera_credito_icms_pct", range(r, 0.0, 1.0));
        }
        if (Boolean.TRUE.equals(m.get("aplicar_icms_st"))) {
            String[] cnaes = {"1011201", "1041400", "1053800", "2330301", "0169302", "0899201"};
            m.put("cnae_principal", cnaes[r.nextInt(cnaes.length)]);
            m.put("mva_ajustada_pct", range(r, 0.0, 1.5));
            m.put("aliquota_icms_interna_destino", range(r, 0.0, 0.35));
            m.put("pct_vendas_interestaduais", range(r, 0.0, 1.0));
            m.put("aliquota_icms_interestadual",
                    new double[]{0.04, 0.07, 0.12}[r.nextInt(3)]);
        }
        return m;
    }

    private static double range(Random r, double min, double max) {
        return min + (max - min) * r.nextDouble();
    }

    /** Sorteia um valor: {@code weight} primeiras entradas repetem o default. */
    private static String weighted(Random r, int defaultWeight, String first, String... rest) {
        List<String> pool = new ArrayList<>();
        for (int i = 0; i < defaultWeight; i++) {
            pool.add(first);
        }
        pool.addAll(List.of(rest));
        return pool.get(r.nextInt(pool.size()));
    }
}
