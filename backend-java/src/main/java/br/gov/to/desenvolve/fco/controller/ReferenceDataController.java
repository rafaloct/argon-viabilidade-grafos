package br.gov.to.desenvolve.fco.controller;

import br.gov.to.desenvolve.fco.client.PythonAnalyticsClient;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.Supplier;

/**
 * Endpoints de dados de referência (passthrough) para o sidecar/API Python.
 *
 * <p>O Java permanece como gateway público {@code /api/v1/**}; estes GETs apenas
 * repassam a resposta JSON do Python sem transformação, pois a fonte analítica
 * de verdade (presets territoriais, tabelas de preços) vive no lado Python.</p>
 *
 * <p><b>Nota de disponibilidade:</b> {@code GET /presets/to} já é servido pela API
 * Python principal ({@code src/api.py}). {@code GET /precos/to} pode ainda não
 * existir no deploy atual — nesse caso, ou quando o upstream estiver fora do ar,
 * este gateway responde <b>502 Bad Gateway</b> com detalhe do erro até que o
 * Python publique a rota.</p>
 */
@RestController
@RequestMapping("/api/v1")
public class ReferenceDataController {

    private final PythonAnalyticsClient pythonClient;

    public ReferenceDataController(PythonAnalyticsClient pythonClient) {
        this.pythonClient = pythonClient;
    }

    /**
     * Proxy de {@code GET /presets/to} da API Python — presets/modelos de
     * referência territoriais do Tocantins usados no preenchimento assistido.
     */
    @GetMapping("/presets/to")
    public ResponseEntity<Map<String, Object>> presetsTo() {
        return proxyGet("/presets/to", pythonClient::getPresetsTo);
    }

    /**
     * Proxy de {@code GET /precos/to} da API Python — tabela de preços de
     * referência (insumos/produtos) do Tocantins. Retorna 502 até que a rota
     * exista no upstream.
     */
    @GetMapping("/precos/to")
    public ResponseEntity<Map<String, Object>> precosTo() {
        return proxyGet("/precos/to", pythonClient::getPrecosTo);
    }

    private ResponseEntity<Map<String, Object>> proxyGet(String upstreamPath, Supplier<Map<String, Object>> call) {
        try {
            Map<String, Object> body = call.get();
            return ResponseEntity.ok(body);
        } catch (RestClientResponseException upstream) {
            // Upstream respondeu com erro (404 rota inexistente, 5xx etc.) → 502 Bad Gateway.
            Map<String, Object> err = new LinkedHashMap<>();
            err.put("error", "bad_gateway");
            err.put("upstream_path", upstreamPath);
            err.put("upstream_status", upstream.getStatusCode().value());
            err.put("detail", "API Python indisponivel ou rota ainda nao publicada. "
                    + "O endpoint passa a responder 200 assim que o upstream expor " + upstreamPath + ".");
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY).body(err);
        } catch (RestClientException conn) {
            // Falha de conexão/timeout com o upstream → 502 Bad Gateway.
            Map<String, Object> err = new LinkedHashMap<>();
            err.put("error", "bad_gateway");
            err.put("upstream_path", upstreamPath);
            err.put("detail", "Nao foi possivel contatar a API Python: " + conn.getMessage());
            return ResponseEntity.status(HttpStatus.BAD_GATEWAY).body(err);
        }
    }
}
