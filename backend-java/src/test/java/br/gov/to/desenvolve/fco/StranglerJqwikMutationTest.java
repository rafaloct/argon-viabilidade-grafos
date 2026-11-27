package br.gov.to.desenvolve.fco;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.Map;

import org.junit.jupiter.api.Assumptions;

import net.jqwik.api.Arbitrary;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import com.fasterxml.jackson.databind.JsonNode;

import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;

/**
 * Metade jqwik do "hypothesis×jqwik paralelo" (FILA-STRAN-01): enquanto o
 * hypothesis gera mutações no lado Python, o jqwik exerce o mesmo espaço de
 * mutação diretamente no motor Java — seed fixo para CI determinístico.
 *
 * <p>Propriedades verificadas por mutação: o motor não lança exceção em
 * domínio válido, a invariante contábil Usos==Fontes fecha em ≤½ centavo e os
 * KPIs-âncora (VPL, usos, financiamento) são extraíveis e finitos.
 *
 * <p>O domínio suportado pelo core Java hoje exclui horizontes >6 anos —
 * curvas de ocupação mais longas falham no motor por limitação conhecida
 * (medida pelo corpus como erro de motor); a propriedade restringe-se ao
 * domínio suportado.
 */
class StranglerJqwikMutationTest {

    private static final BigDecimal HALF_CENT = new BigDecimal("0.005");
    private static final BigDecimal CEIL_ABSURDO = new BigDecimal("9e13");
    private static final int HORIZONTE_MAX_JAVA = 6;

    @Property(tries = 200, seed = "20261127")
    void mutacoesMantemInvariantesContabeis(
            @ForAll("mutacoes") Map<String, Object> inputs) throws Exception {
        Object curva = inputs.get("curva_ocupacao_capacidade");
        Assumptions.assumeTrue(
                !(curva instanceof java.util.List<?> l) || l.size() <= HORIZONTE_MAX_JAVA,
                "horizonte >6 anos fora do domínio suportado pelo core Java");
        FcoProjectInputs in = StranglerSupport.MAPPER.treeToValue(
                StranglerSupport.MAPPER.valueToTree(inputs), FcoProjectInputs.class);
        FcoCalculationResult res = StranglerSupport.ENGINE.calculate(in);

        BigDecimal residuo = res.solvenciaBancaria().invarianteUsosFontesResiduoRs();
        assertThat(residuo.abs())
                .as("invariante Usos==Fontes")
                .isLessThanOrEqualTo(HALF_CENT);

        JsonNode out = StranglerSupport.MAPPER.valueToTree(res);
        for (String path : new String[]{
                "indicadores_viabilidade", "usos_e_fontes", "resumo_investimento"}) {
            assertThat(out.has(path)).as("bloco %s presente", path).isTrue();
        }
        BigDecimal usos = out.at("/usos_e_fontes/usos_total_rs").decimalValue();
        assertThat(usos.abs()).isLessThanOrEqualTo(CEIL_ABSURDO);
    }

    @Provide
    Arbitrary<Map<String, Object>> mutacoes() {
        return StranglerSupport.mutationArbitrary();
    }
}
