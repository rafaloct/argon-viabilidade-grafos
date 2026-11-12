package br.gov.to.desenvolve.fco.engine;

import br.gov.to.desenvolve.fco.dto.FcoKpiDtos;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Grafo de Conhecimento Regulatório e Matriz de Financiadores (Brasil) —
 * porte 1:1 de {@code src/legal.py} ({@code match_financing_lines}) para o
 * Java Core. Enquadramento por porte e jurisdição: Lei nº 7.827/1989
 * (FNO/FCO/FNE), Programação Financeira FNO 2026, Porte BNDES,
 * Lei nº 13.999/2020 (Pronampe), FINEP Inovacred, Resolução CMN nº 4.889/2021.
 *
 * <p>Classifica automaticamente o porte da empresa segundo LC 123/2006,
 * FNO/FCO/FNE e BNDES, e retorna os financiadores elegíveis com amparo legal
 * verificável — bloco {@code enquadramento_e_financiadores} do contrato de
 * saída ({@code calculated_kpis}).</p>
 */
@Service
public class LegalFramingService {

    public static final Map<String, String> NORMATIVE_SOURCES = Map.ofEntries(
        Map.entry("LEI_7827_1989", "https://www.planalto.gov.br/ccivil_03/leis/l7827.htm"),
        Map.entry("MIDR_FUNDOS", "https://www.gov.br/mdr/pt-br/assuntos/fundos-regionais-e-incentivos-fiscais/fundos-constitucionais-de-financiamento-fno-fne-e-fco"),
        Map.entry("FNO_2026_BASA", "https://cdn.bancoamazonia.com.br/bancoamazonia/Programacao_Financeira_FNO_2026_2_4c915e06ff.pdf"),
        Map.entry("IPEA_PNDR_FNO", "https://repositorio.ipea.gov.br/bitstreams/73fcbc67-0593-4d58-9b1c-544b1067fab1/download"),
        Map.entry("BNDES_PORTE", "https://www.bndes.gov.br/wps/portal/site/home/financiamento/guia/porte-de-empresa"),
        Map.entry("BNDES_2026", "https://web.bndes.gov.br/bib/jspui/bitstream/1408/30488/1/FCArt_%20217368_O%20novo%20BNDES_2026.pdf"),
        Map.entry("PRONAMPE_LEI_13999", "https://normas.leg.br/?urn=urn:lex:br:federal:lei:2020-05-18;13999"),
        Map.entry("FINEP_CONDICOES_2026", "https://www.finep.gov.br/documents/d/guest/condicoesoperacionais"),
        Map.entry("FINEP_INOVACRED", "https://www.finep.gov.br/credito-operado-por-agentes"),
        Map.entry("CMN_4889_2021", "https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?tipo=Resolu%C3%A7%C3%A3o%20CMN&numero=4889"),
        Map.entry("GUIA_CREDITO_RURAL_CNA", "https://www.cnabrasil.org.br/assets/arquivos/bibliotecas/guia_do_credito_rural_versaoonline.pdf"),
        Map.entry("SEBRAE_GARANTIAS", "https://sebrae.com.br/subsites/bndes")
    );

    /** UF → (fundo constitucional, instituição gestora) — Lei 7.827/1989. */
    private static final Map<String, String[]> UF_TO_CONSTITUTIONAL_FUND = Map.ofEntries(
        // Região Norte -> FNO (Banco da Amazônia)
        Map.entry("AC", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("AM", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("AP", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("PA", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("RO", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("RR", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("TO", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        // Região Centro-Oeste -> FCO (Banco do Brasil)
        Map.entry("DF", new String[]{"FCO", "Banco do Brasil"}),
        Map.entry("GO", new String[]{"FCO", "Banco do Brasil"}),
        Map.entry("MT", new String[]{"FCO", "Banco do Brasil"}),
        Map.entry("MS", new String[]{"FCO", "Banco do Brasil"}),
        // Região Nordeste -> FNE (Banco do Nordeste - BNB)
        Map.entry("AL", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("BA", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("CE", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("MA", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("PB", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("PE", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("PI", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("RN", new String[]{"FNE", "Banco do Nordeste (BNB)"}),
        Map.entry("SE", new String[]{"FNE", "Banco do Nordeste (BNB)"})
    );

    private static final BigDecimal LIMITE_MEI = new BigDecimal("81000");
    private static final BigDecimal LIMITE_ME = new BigDecimal("360000");
    private static final BigDecimal LIMITE_EPP = new BigDecimal("4800000");
    private static final BigDecimal LIMITE_MEDIO = new BigDecimal("90000000");

    /**
     * Classifica o porte (LC 123/2006 + BNDES), mapeia o fundo constitucional
     * pela UF e monta as linhas elegíveis. Paridade campo a campo com
     * {@code legal.match_financing_lines(uf, setor, possui_inovacao_pdi, rob_ano1)}.
     */
    public FcoKpiDtos.EnquadramentoFinanciadoresDto matchFinancingLines(
            String uf, String setor, boolean possuiInovacaoPdi, BigDecimal robAno1) {
        String ufNorm = uf == null ? "" : uf.toUpperCase().trim();
        String[] fundo = UF_TO_CONSTITUTIONAL_FUND.getOrDefault(
            ufNorm, new String[]{"BNDES / Agência Estadual", "Agentes Financeiros Credenciados"});
        String fundoRegional = fundo[0];
        String bancoGestor = fundo[1];

        BigDecimal rob = robAno1 == null ? BigDecimal.ZERO : robAno1;

        String porteLegal;
        String porteBndes;
        BigDecimal limiteFomentoPct;
        if (rob.compareTo(LIMITE_MEI) <= 0) {
            porteLegal = "MEI (Microempreendedor Individual - LC 123/2006)";
            porteBndes = "Microempresa";
            limiteFomentoPct = new BigDecimal("100.0");
        } else if (rob.compareTo(LIMITE_ME) <= 0) {
            porteLegal = "Microempresa (ME - LC 123/2006)";
            porteBndes = "Microempresa (ROB <= R$ 360 mil)";
            limiteFomentoPct = new BigDecimal("100.0");
        } else if (rob.compareTo(LIMITE_EPP) <= 0) {
            porteLegal = "Empresa de Pequeno Porte (EPP - LC 123/2006)";
            porteBndes = "Pequena Empresa (ROB entre R$ 360 mil e R$ 4,8 milhões)";
            limiteFomentoPct = new BigDecimal("100.0");
        } else if (rob.compareTo(LIMITE_MEDIO) <= 0) {
            porteLegal = "Médio Porte (Regime Geral - Lucro Presumido / Real)";
            porteBndes = "Média Empresa (ROB entre R$ 4,8 milhões e R$ 300 milhões)";
            limiteFomentoPct = new BigDecimal("85.0");
        } else {
            porteLegal = "Grande Empresa (Regime Geral - Lucro Real)";
            porteBndes = "Grande Empresa (ROB > R$ 300 milhões)";
            limiteFomentoPct = new BigDecimal("70.0");
        }

        List<FcoKpiDtos.LinhaElegivelDto> linhas = new ArrayList<>();
        linhas.add(new FcoKpiDtos.LinhaElegivelDto(
            fundoRegional + " Empresarial / Industrial (" + bancoGestor + ")",
            "Art. 159, I, 'c' CF/88 e Lei nº 7.827/1989",
            "FNO".equals(fundoRegional) ? NORMATIVE_SOURCES.get("FNO_2026_BASA") : NORMATIVE_SOURCES.get("LEI_7827_1989"),
            limiteFomentoPct,
            List.of("Alienação Fiduciária de Máquinas", "Hipoteca / Alienação de Imóvel",
                    "Aval dos Sócios", "FGI / FAMPE (para MPE)")
        ));
        linhas.add(new FcoKpiDtos.LinhaElegivelDto(
            "BNDES Automático / BNDES Finame",
            "Normas Operacionais BNDES / TLP (Lei nº 13.483/2017)",
            NORMATIVE_SOURCES.get("BNDES_PORTE"),
            new BigDecimal("80.0"),
            List.of("FGI BNDES (Fundo Garantidor para Investimentos)", "Alienação do Bem Financiado")
        ));
        if (rob.compareTo(LIMITE_EPP) <= 0) {
            linhas.add(new FcoKpiDtos.LinhaElegivelDto(
                "Pronampe (Programa Nacional de Apoio às Microempresas e EPPs)",
                "Lei nº 13.999/2020 e LC nº 123/2006",
                NORMATIVE_SOURCES.get("PRONAMPE_LEI_13999"),
                new BigDecimal("100.0"),
                List.of("FGO (Fundo Garantidor de Operações) até 100% + Aval Societário")
            ));
        }
        if (possuiInovacaoPdi || "INOVACAO_CTI".equals(setor)) {
            linhas.add(new FcoKpiDtos.LinhaElegivelDto(
                "FINEP Inovacred / Inovacred Expresso / Subvenção Econômica",
                "Marco Legal de CT&I (Lei nº 10.973/2004 e Lei nº 13.243/2016)",
                NORMATIVE_SOURCES.get("FINEP_INOVACRED"),
                new BigDecimal("90.0"),
                List.of("FGI / Aval / Fiança / Recebíveis")
            ));
        }

        String alerta = "TO".equals(ufNorm)
            ? "A planilha original citava FCO e compras em Goiás para Palmas/TO; "
              + "o motor redirecionou automaticamente para o FNO (Banco da Amazônia) conforme Lei nº 7.827/1989."
            : "Jurisdição validada.";

        return new FcoKpiDtos.EnquadramentoFinanciadoresDto(
            ufNorm, fundoRegional, bancoGestor, porteLegal, porteBndes, alerta, linhas);
    }
}
