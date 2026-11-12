package br.gov.to.desenvolve.fco;

import br.gov.to.desenvolve.fco.client.PythonAnalyticsClient;
import br.gov.to.desenvolve.fco.controller.ReferenceDataController;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;

import java.util.List;
import java.util.Map;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(ReferenceDataController.class)
@DisplayName("ReferenceDataController - passthrough /api/v1/presets/to e /api/v1/precos/to")
class ReferenceDataControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private PythonAnalyticsClient pythonClient;

    @Test
    @DisplayName("GET /api/v1/presets/to repassa 200 com o JSON do Python")
    void presetsToReturnsUpstreamPayload() throws Exception {
        when(pythonClient.getPresetsTo()).thenReturn(Map.of(
                "presets", List.of(Map.of("id", "charque_palmas", "nome", "Indústria de Charque")),
                "fonte", "BIBLIOTECA_V1"));

        mockMvc.perform(get("/api/v1/presets/to"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.fonte").value("BIBLIOTECA_V1"))
                .andExpect(jsonPath("$.presets[0].id").value("charque_palmas"));
    }

    @Test
    @DisplayName("GET /api/v1/precos/to repassa 200 com o JSON do Python")
    void precosToReturnsUpstreamPayload() throws Exception {
        when(pythonClient.getPrecosTo()).thenReturn(Map.of(
                "precos", List.of(Map.of("item", "carne_bovina_kg", "rs", 10.5))));

        mockMvc.perform(get("/api/v1/precos/to"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.precos[0].item").value("carne_bovina_kg"));
    }

    @Test
    @DisplayName("Upstream 404 (rota ainda não publicada) vira 502 Bad Gateway com detalhe")
    void precosToMapsUpstream404ToBadGateway() throws Exception {
        when(pythonClient.getPrecosTo()).thenThrow(
                HttpClientErrorException.create(HttpStatus.NOT_FOUND, "Not Found",
                        org.springframework.http.HttpHeaders.EMPTY, new byte[0], null));

        mockMvc.perform(get("/api/v1/precos/to"))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.error").value("bad_gateway"))
                .andExpect(jsonPath("$.upstream_path").value("/precos/to"))
                .andExpect(jsonPath("$.upstream_status").value(404));
    }

    @Test
    @DisplayName("Upstream inalcançável (conexão recusada/timeout) vira 502 Bad Gateway")
    void presetsToMapsConnectionFailureToBadGateway() throws Exception {
        when(pythonClient.getPresetsTo()).thenThrow(
                new ResourceAccessException("Connection refused"));

        mockMvc.perform(get("/api/v1/presets/to"))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.error").value("bad_gateway"))
                .andExpect(jsonPath("$.upstream_path").value("/presets/to"));
    }
}
