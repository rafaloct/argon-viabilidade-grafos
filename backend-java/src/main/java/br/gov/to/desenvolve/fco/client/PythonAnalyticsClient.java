package br.gov.to.desenvolve.fco.client;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

@Component
public class PythonAnalyticsClient {

    private final RestClient restClient;

    public PythonAnalyticsClient(@Value("${services.python-analytics.url:http://localhost:8001}") String baseUrl) {
        this.restClient = RestClient.builder()
                .baseUrl(baseUrl)
                .build();
    }

    public Map<String, Object> calculateIrrMetrics(List<BigDecimal> cashflows) {
        return restClient.post()
                .uri("/internal/v1/irr-metrics")
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of("cashflows", cashflows))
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
}
