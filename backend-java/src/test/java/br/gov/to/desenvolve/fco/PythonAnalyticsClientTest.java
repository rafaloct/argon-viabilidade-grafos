package br.gov.to.desenvolve.fco;

import br.gov.to.desenvolve.fco.client.PythonAnalyticsClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withResourceNotFound;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

@DisplayName("PythonAnalyticsClient - GETs de dados de referência (/presets/to, /precos/to)")
class PythonAnalyticsClientTest {

    private static final String BASE_URL = "http://python-analytics.test";

    private MockRestServiceServer server;
    private PythonAnalyticsClient client;

    @BeforeEach
    void setUp() {
        RestClient.Builder builder = RestClient.builder();
        this.server = MockRestServiceServer.bindTo(builder).build();
        this.client = new PythonAnalyticsClient(builder, BASE_URL);
    }

    @Test
    @DisplayName("getPresetsTo() faz GET em /presets/to e retorna o corpo JSON")
    void getPresetsToHitsUpstreamGet() {
        String json = "{\"presets\":[{\"id\":\"charque_palmas\"}],\"fonte\":\"BIBLIOTECA_V1\"}";
        server.expect(requestTo(BASE_URL + "/presets/to"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(json, MediaType.APPLICATION_JSON));

        Map<String, Object> body = client.getPresetsTo();

        assertThat(body).containsKey("presets").containsEntry("fonte", "BIBLIOTECA_V1");
        server.verify();
    }

    @Test
    @DisplayName("getPrecosTo() faz GET em /precos/to e retorna o corpo JSON")
    void getPrecosToHitsUpstreamGet() {
        String json = "{\"precos\":[{\"item\":\"carne_bovina_kg\",\"rs\":10.5}]}";
        server.expect(requestTo(BASE_URL + "/precos/to"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(json, MediaType.APPLICATION_JSON));

        Map<String, Object> body = client.getPrecosTo();

        assertThat(body).containsKey("precos");
        server.verify();
    }

    @Test
    @DisplayName("Rota ainda não publicada no upstream propaga RestClientResponseException (mapeada para 502 no controller)")
    void getPrecosToPropagatesUpstream404() {
        server.expect(requestTo(BASE_URL + "/precos/to"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withResourceNotFound());

        assertThatThrownBy(client::getPrecosTo)
                .isInstanceOf(RestClientResponseException.class);
        server.verify();
    }
}
