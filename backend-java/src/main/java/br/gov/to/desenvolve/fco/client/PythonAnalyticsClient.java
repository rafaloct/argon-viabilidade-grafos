package br.gov.to.desenvolve.fco.client;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

/**
 * Cliente HTTP para o sidecar analítico em Python ({@code services.python-analytics.url}).
 *
 * <p>Rotas POST internas ({@code /internal/v1/*}) já são servidas pelo
 * {@code python-analytics-worker}. As rotas GET de dados de referência
 * ({@code /presets/to}, {@code /precos/to}) seguem o contrato da API Python
 * principal ({@code src/api.py}): {@code /presets/to} já existe lá; caso a URL
 * configurada aponte para um serviço que ainda não exponha a rota (p.ex. o
 * worker :8001 ou {@code /precos/to} pendente de deploy), a chamada falha com
 * {@link org.springframework.web.client.RestClientException} e o controller
 * responde 502 Bad Gateway até que o Python publique o endpoint.</p>
 */
@Component
public class PythonAnalyticsClient {

    private final RestClient restClient;
    private final RestClient referenceClient;

    @Autowired
    public PythonAnalyticsClient(
            RestClient.Builder restClientBuilder,
            @Value("${services.python-analytics.url:http://localhost:8001}") String baseUrl,
            @Value("${services.python-api.url:${services.python-analytics.url:http://localhost:8001}}") String referenceBaseUrl) {
        this.restClient = restClientBuilder
                .baseUrl(baseUrl)
                .build();
        this.referenceClient = restClientBuilder
                .baseUrl(referenceBaseUrl)
                .build();
    }

    /** Compat: dados de referência na mesma base do sidecar analítico. */
    public PythonAnalyticsClient(RestClient.Builder restClientBuilder, String baseUrl) {
        this(restClientBuilder, baseUrl, baseUrl);
    }

    public Map<String, Object> calculateIrrMetrics(List<BigDecimal> cashflows) {
        return restClient.post()
                .uri("/internal/v1/irr-metrics")
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of("cashflows", cashflows))
                .retrieve()
                .body(Map.class);
    }

    /**
     * Batch IRR (M68): resolve N séries de fluxos em UMA chamada HTTP (<15ms).
     *
     * <p>Contrato do sidecar {@code POST /api/v1/analytics/irr-batch}:
     * {@code {"requests": [{"id", "cashflows", "horizons?"}]}} →
     * {@code {"results": {"<id>": {"irr_period_pct", "metrics"}}}}. O motor envia
     * a série principal (horizontes 3..6), as séries descontadas, FCFF/FCFE e os
     * 4 cenários de estresse em um único round-trip.</p>
     *
     * @param seriesById mapa ordenado id → série de fluxos (ano 0 negativo)
     * @param horizons   horizontes a detalhar em {@code metrics} (ex.: 3..6); null → período cheio
     */
    public Map<String, Object> calculateIrrBatch(
            Map<String, List<BigDecimal>> seriesById, List<Integer> horizons) {
        return calculateIrrBatch(seriesById, horizons, null, null);
    }

    /**
     * Variante FILA-TIR-01: envia também as taxas da TIRM (MIRR) top-level
     * ({@code finance_rate}/{@code reinvest_rate} — convenção do motor =
     * TMA efetiva resolvida) para que o sidecar retorne
     * {@code tir_modificada_pct} por item.
     *
     * @param financeRate  taxa de financiamento da TIRM (fração, ex.: 0,12); null → não envia
     * @param reinvestRate taxa de reinvestimento da TIRM (fração); null → não envia
     */
    public Map<String, Object> calculateIrrBatch(
            Map<String, List<BigDecimal>> seriesById, List<Integer> horizons,
            Double financeRate, Double reinvestRate) {
        List<Map<String, Object>> requests = new java.util.ArrayList<>(seriesById.size());
        seriesById.forEach((id, cashflows) -> {
            Map<String, Object> item = new java.util.LinkedHashMap<>(3);
            item.put("id", id);
            item.put("cashflows", cashflows);
            if (horizons != null) {
                item.put("horizons", horizons);
            }
            requests.add(item);
        });
        Map<String, Object> payload = new java.util.LinkedHashMap<>(3);
        payload.put("requests", requests);
        if (financeRate != null) {
            payload.put("finance_rate", financeRate);
        }
        if (reinvestRate != null) {
            payload.put("reinvest_rate", reinvestRate);
        }
        return restClient.post()
                .uri("/api/v1/analytics/irr-batch")
                .contentType(MediaType.APPLICATION_JSON)
                .body(payload)
                .retrieve()
                .body(Map.class);
    }

    public byte[] exportDossier(Map<String, Object> snapshot, String format) {
        return restClient.post()
                .uri("/internal/v1/export-dossier?format=" + format)
                .contentType(MediaType.APPLICATION_JSON)
                .body(snapshot)
                .retrieve()
                .body(byte[].class);
    }

    /**
     * GET genérico que retorna o corpo JSON como {@code Map<String, Object>}.
     * Usado pelos proxies de dados de referência (presets, preços) — chama a
     * API Python principal ({@code services.python-api.url}, default = analytics).
     */
    public Map<String, Object> getJson(String path) {
        return referenceClient.get()
                .uri(path)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(Map.class);
    }

    /** Presets territoriais do Tocantins — contrato {@code GET /presets/to} da API Python. */
    public Map<String, Object> getPresetsTo() {
        return getJson("/presets/to");
    }

    /**
     * Tabela de preços de referência do Tocantins — contrato {@code GET /precos/to}.
     * Se o endpoint ainda não estiver publicado no Python, propaga
     * {@link org.springframework.web.client.RestClientException} (o controller mapeia para 502).
     */
    public Map<String, Object> getPrecosTo() {
        return getJson("/precos/to");
    }
}
