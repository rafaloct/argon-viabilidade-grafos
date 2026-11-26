package br.gov.to.desenvolve.fco.engine;

import br.gov.to.desenvolve.fco.dto.FcoKpiDtos;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * Grafo de Conhecimento Regulatório e Matriz de Financiadores (Brasil) —
 * porte 1:1 de {@code src/legal.py} ({@code match_financing_lines}) para o
 * Java Core (M68 + GAP-04 / DIV-04).
 *
 * <p>Implementa as 6 faixas oficiais FNO / BNDES (Mini/Micro, Pequeno,
 * Pequeno-Médio R$ 4,8M–16M, Médio I R$ 16M–90M, Médio II R$ 90M–300M,
 * Grande &gt; R$ 300M), Grupo Econômico ({@code >= 10%} do capital ou função de
 * ingerência), regras rurais RABAP (redutor 50% para as 6 atividades oficiais,
 * regra de condomínio/parceria pela maior RBA e regra dos 70% para cooperativas
 * com contaminação absoluta por 1 associado Grande) e a trava de nacionalização
 * (&gt; R$ 16M).</p>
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

    private static final Map<String, String[]> UF_TO_CONSTITUTIONAL_FUND = Map.ofEntries(
        Map.entry("AC", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("AM", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("AP", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("PA", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("RO", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("RR", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("TO", new String[]{"FNO", "Banco da Amazônia (BASA)"}),
        Map.entry("DF", new String[]{"FCO", "Banco do Brasil"}),
        Map.entry("GO", new String[]{"FCO", "Banco do Brasil"}),
        Map.entry("MT", new String[]{"FCO", "Banco do Brasil"}),
        Map.entry("MS", new String[]{"FCO", "Banco do Brasil"}),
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

    public static final BigDecimal LIMITE_MEI = new BigDecimal("81000");
    public static final BigDecimal LIMITE_MINI_MICRO = new BigDecimal("360000");
    public static final BigDecimal LIMITE_PEQUENO = new BigDecimal("4800000");
    public static final BigDecimal LIMITE_PEQUENO_MEDIO = new BigDecimal("16000000");
    public static final BigDecimal LIMITE_MEDIO_I = new BigDecimal("90000000");
    public static final BigDecimal LIMITE_MEDIO_II = new BigDecimal("300000000");

    private static final BigDecimal LIMITE_NP411_PEQUENO = new BigDecimal("500000");
    private static final BigDecimal LIMITE_NP411_MEDIO = new BigDecimal("3000000");
    private static final BigDecimal PERCENTUAL_MINIMO_COLIGADA = new BigDecimal("10.0");
    private static final BigDecimal FATOR_REDUTOR_RABAP_50 = new BigDecimal("0.50");
    private static final BigDecimal LIMIAR_COOPERATIVA_PCT = new BigDecimal("70.00");

    private static final String FONTE_NORMATIVA =
        "conhecimento/01-linhas-fomento-basa-elegibilidade.md §2.1–2.2 e §3; "
        + "MOTOR-OFICIAL-BASA.md §6.3 (1-AmazoniaRural.xlsm::PRINCIP!B528:I560, C194); "
        + "Roteiro de Projeto Rural BASA (17/11/2017); Roteiro Carta Consulta BASA (2021); "
        + "LC nº 123/2006 e Lei nº 7.827/1989.";

    private record FaixaPorte(
        int ordem,
        String codigo,
        String nomeFno,
        String enquadramentoPadrao,
        String classificacaoBndes,
        BigDecimal limiteFomentoPct,
        BigDecimal limiteGiroBaixaRenda,
        BigDecimal limiteGiroOutrasLoc
    ) {}

    private static final Map<String, FaixaPorte> FAIXAS = Map.of(
        "MINI_MICRO", new FaixaPorte(
            1, "MINI_MICRO", "Mini / Microempresa",
            "Microempresa (ME - LC 123/2006)",
            "Microempresa (ROB <= R$ 360 mil)",
            new BigDecimal("100.0"), new BigDecimal("235000.00"), new BigDecimal("175000.00")),
        "PEQUENO", new FaixaPorte(
            2, "PEQUENO", "Pequena Empresa",
            "Empresa de Pequeno Porte (EPP - LC 123/2006)",
            "Pequena Empresa (ROB entre R$ 360 mil e R$ 4,8 milhões)",
            new BigDecimal("100.0"), new BigDecimal("2000000.00"), new BigDecimal("1500000.00")),
        "PEQUENO_MEDIO", new FaixaPorte(
            3, "PEQUENO_MEDIO", "Pequena-Média Empresa",
            "Pequena-Média Empresa (FNO — ROB entre R$ 4,8 milhões e R$ 16 milhões)",
            "Média Empresa — Faixa I (BNDES — ROB entre R$ 4,8 milhões e R$ 90 milhões)",
            new BigDecimal("95.0"), new BigDecimal("9000000.00"), new BigDecimal("7000000.00")),
        "MEDIO_I", new FaixaPorte(
            4, "MEDIO_I", "Média Empresa I",
            "Médio Porte I (FNO/BNDES — ROB entre R$ 16 milhões e R$ 90 milhões)",
            "Média Empresa — Faixa I (BNDES — ROB entre R$ 4,8 milhões e R$ 90 milhões)",
            new BigDecimal("85.0"), new BigDecimal("13500000.00"), new BigDecimal("10500000.00")),
        "MEDIO_II", new FaixaPorte(
            5, "MEDIO_II", "Média Empresa II",
            "Médio Porte II (FNO/BNDES — ROB entre R$ 90 milhões e R$ 300 milhões)",
            "Média Empresa — Faixa II (BNDES — ROB entre R$ 90 milhões e R$ 300 milhões)",
            new BigDecimal("80.0"), new BigDecimal("13500000.00"), new BigDecimal("10500000.00")),
        "GRANDE", new FaixaPorte(
            6, "GRANDE", "Grande Empresa",
            "Grande Empresa (Regime Geral - Lucro Real)",
            "Grande Empresa (ROB > R$ 300 milhões)",
            new BigDecimal("70.0"), new BigDecimal("13500000.00"), new BigDecimal("10500000.00"))
    );

    public static final Map<String, String> ATIVIDADES_RABAP_REDUTOR_50 = Map.of(
        "AVICULTURA_NAO_INTEGRADA", "Avicultura não integrada",
        "PECUARIA_LEITEIRA", "Pecuária leiteira",
        "OLERICULTURA", "Olericultura",
        "SERICICULTURA", "Sericicultura",
        "SUINOCULTURA", "Suinocultura",
        "PISCICULTURA_AQUICULTURA", "Piscicultura e aquicultura"
    );

    private static final Map<String, String> ATIVIDADE_RABAP_ALIASES = Map.ofEntries(
        Map.entry("avicultura_nao_integrada", "AVICULTURA_NAO_INTEGRADA"),
        Map.entry("avicultura nao integrada", "AVICULTURA_NAO_INTEGRADA"),
        Map.entry("avicultura independente", "AVICULTURA_NAO_INTEGRADA"),
        Map.entry("pecuaria_leiteira", "PECUARIA_LEITEIRA"),
        Map.entry("pecuaria leiteira", "PECUARIA_LEITEIRA"),
        Map.entry("leite", "PECUARIA_LEITEIRA"),
        Map.entry("bovinocultura_leiteira", "PECUARIA_LEITEIRA"),
        Map.entry("bovinocultura leiteira", "PECUARIA_LEITEIRA"),
        Map.entry("bovinocultura de leite", "PECUARIA_LEITEIRA"),
        Map.entry("gado_leiteiro", "PECUARIA_LEITEIRA"),
        Map.entry("gado leiteiro", "PECUARIA_LEITEIRA"),
        Map.entry("gado de leite", "PECUARIA_LEITEIRA"),
        Map.entry("producao de leite", "PECUARIA_LEITEIRA"),
        Map.entry("olericultura", "OLERICULTURA"),
        Map.entry("horticultura", "OLERICULTURA"),
        Map.entry("hortalicas", "OLERICULTURA"),
        Map.entry("sericicultura", "SERICICULTURA"),
        Map.entry("bicho_da_seda", "SERICICULTURA"),
        Map.entry("bicho da seda", "SERICICULTURA"),
        Map.entry("seda", "SERICICULTURA"),
        Map.entry("suinocultura", "SUINOCULTURA"),
        Map.entry("suinos", "SUINOCULTURA"),
        Map.entry("suinocultura_independente", "SUINOCULTURA"),
        Map.entry("suinocultura independente", "SUINOCULTURA"),
        Map.entry("piscicultura", "PISCICULTURA_AQUICULTURA"),
        Map.entry("aquicultura", "PISCICULTURA_AQUICULTURA"),
        Map.entry("piscicultura_aquicultura", "PISCICULTURA_AQUICULTURA"),
        Map.entry("piscicultura aquicultura", "PISCICULTURA_AQUICULTURA"),
        Map.entry("piscicultura e aquicultura", "PISCICULTURA_AQUICULTURA"),
        Map.entry("piscicultura/aquicultura", "PISCICULTURA_AQUICULTURA"),
        Map.entry("criacao de peixes", "PISCICULTURA_AQUICULTURA"),
        Map.entry("peixes", "PISCICULTURA_AQUICULTURA")
    );

    private static final Map<String, String> COOP_PORTE_ALIASES = Map.ofEntries(
        Map.entry("mini", "MINI_MICRO"),
        Map.entry("micro", "MINI_MICRO"),
        Map.entry("mini_micro", "MINI_MICRO"),
        Map.entry("mini/micro", "MINI_MICRO"),
        Map.entry("mei", "MINI_MICRO"),
        Map.entry("me", "MINI_MICRO"),
        Map.entry("pequeno", "PEQUENO"),
        Map.entry("pequena", "PEQUENO"),
        Map.entry("epp", "PEQUENO"),
        Map.entry("pequeno_medio", "PEQUENO_MEDIO"),
        Map.entry("pequena_media", "PEQUENO_MEDIO"),
        Map.entry("pequeno medio", "PEQUENO_MEDIO"),
        Map.entry("pequena media", "PEQUENO_MEDIO"),
        Map.entry("medio", "MEDIO_I"),
        Map.entry("media", "MEDIO_I"),
        Map.entry("medio_i", "MEDIO_I"),
        Map.entry("medio_1", "MEDIO_I"),
        Map.entry("medio i", "MEDIO_I"),
        Map.entry("medio_ii", "MEDIO_II"),
        Map.entry("medio_2", "MEDIO_II"),
        Map.entry("medio ii", "MEDIO_II"),
        Map.entry("grande", "GRANDE")
    );

    private static final Set<String> SETORES_RURAIS = Set.of(
        "AGROPECUARIA", "RURAL", "AGRICULTURA", "PECUARIA", "AQUICULTURA", "PISCICULTURA"
    );

    private static final Set<String> FINALIDADES_HISTORICO = Set.of(
        "AMPLIACAO", "DIVERSIFICACAO", "MODERNIZACAO", "REFORMA", "REALOCACAO"
    );

    /** Overload retrocompatível de 4 argumentos. */
    public FcoKpiDtos.EnquadramentoFinanciadoresDto matchFinancingLines(
            String uf, String setor, boolean possuiInovacaoPdi, BigDecimal robAno1) {
        return matchFinancingLines(
            uf, setor, possuiInovacaoPdi, robAno1,
            null, List.of(), null, false, BigDecimal.ZERO,
            "IMPLANTACAO", null, "INDIVIDUAL", List.of(), Map.of()
        );
    }

    /** Overload completo consumido por {@link FcoCalculationEngineService}. */
    public FcoKpiDtos.EnquadramentoFinanciadoresDto matchFinancingLines(
            FcoProjectInputs in, BigDecimal robAno1) {
        return matchFinancingLines(
            in.uf(),
            in.setor(),
            in.possuiInovacaoPdi(),
            robAno1,
            in.robGrupoEconomicoRs(),
            in.empresasGrupoEconomico(),
            in.atividadeRuralRabap(),
            in.atividadeRuralRedutor50(),
            in.outrasReceitasRuraisRs(),
            in.finalidadeProjetoRural(),
            in.rbaUltimoExercicioRs(),
            in.tipoEntidadeRural(),
            in.condominosRbaRs(),
            in.quadroAssociadosPortes()
        );
    }

    /**
     * Classificação oficial GAP-04 / DIV-04 com paridade 1:1 com
     * {@code src/legal.py::match_financing_lines}.
     */
    public FcoKpiDtos.EnquadramentoFinanciadoresDto matchFinancingLines(
            String uf,
            String setor,
            boolean possuiInovacaoPdi,
            BigDecimal robAno1,
            BigDecimal robGrupoEconomicoRs,
            List<Map<String, Object>> empresasGrupoEconomico,
            String atividadeRuralRabap,
            boolean atividadeRuralRedutor50,
            BigDecimal outrasReceitasRuraisRs,
            String finalidadeProjetoRural,
            BigDecimal rbaUltimoExercicioRs,
            String tipoEntidadeRural,
            List<Object> condominosRbaRs,
            Map<String, Integer> quadroAssociadosPortes) {

        String ufNorm = uf == null ? "" : uf.toUpperCase(Locale.ROOT).trim();
        String setorNorm = setor == null ? "" : setor.toUpperCase(Locale.ROOT).trim();
        String[] fundo = UF_TO_CONSTITUTIONAL_FUND.getOrDefault(
            ufNorm, new String[]{"BNDES / Agência Estadual", "Agentes Financeiros Credenciados"});
        String fundoRegional = fundo[0];
        String bancoGestor = fundo[1];

        BigDecimal robProj = nonNeg(robAno1);
        BigDecimal outrasRurais = nonNeg(outrasReceitasRuraisRs);

        String tipoEntidade = tipoEntidadeRural == null ? "INDIVIDUAL" : tipoEntidadeRural.trim().toUpperCase(Locale.ROOT);
        if (!Set.of("INDIVIDUAL", "CONDOMINIO", "PARCERIA", "COOPERATIVA", "ASSOCIACAO").contains(tipoEntidade)) {
            tipoEntidade = "INDIVIDUAL";
        }
        String finalidade = finalidadeProjetoRural == null ? "IMPLANTACAO" : finalidadeProjetoRural.trim().toUpperCase(Locale.ROOT);

        String atividadeCanonica = resolverAtividadeRabapRedutor50(atividadeRuralRabap);
        boolean redutor50Aplicado = atividadeRuralRedutor50 || atividadeCanonica != null;
        BigDecimal fatorRedutor = redutor50Aplicado ? FATOR_REDUTOR_RABAP_50 : BigDecimal.ONE;

        List<BigDecimal> rbasCondominos = extrairRbasCondominos(condominosRbaRs);
        Map<String, Object> coopRes = ("COOPERATIVA".equals(tipoEntidade) || "ASSOCIACAO".equals(tipoEntidade))
            ? classificarCooperativaRural(quadroAssociadosPortes)
            : null;

        boolean modoRural = SETORES_RURAIS.contains(setorNorm)
            || (atividadeRuralRabap != null && !atividadeRuralRabap.isBlank())
            || atividadeRuralRedutor50
            || outrasRurais.compareTo(BigDecimal.ZERO) > 0
            || rbaUltimoExercicioRs != null
            || !"INDIVIDUAL".equals(tipoEntidade)
            || !rbasCondominos.isEmpty()
            || coopRes != null;

        // 1. Base bruta individual (Implantação = 1º ano efetivo; Ampliação/etc. = último exercício)
        boolean usouRbaHistorico = false;
        BigDecimal basePrincipal;
        if (modoRural && FINALIDADES_HISTORICO.contains(finalidade) && rbaUltimoExercicioRs != null) {
            basePrincipal = nonNeg(rbaUltimoExercicioRs);
            usouRbaHistorico = true;
        } else {
            basePrincipal = robProj;
        }
        BigDecimal rabapBruta = r2(basePrincipal.add(modoRural ? outrasRurais : BigDecimal.ZERO));
        BigDecimal rabapAjustada = r2(rabapBruta.multiply(fatorRedutor));

        // 2. Condomínio / parceria rural: porte do condômino de maior RBA
        BigDecimal baseAposRural = rabapAjustada;
        boolean aplicouCondominio = false;
        Map<String, Object> condominioInfo = null;
        if ("CONDOMINIO".equals(tipoEntidade) || "PARCERIA".equals(tipoEntidade)) {
            condominioInfo = new LinkedHashMap<>();
            if (!rbasCondominos.isEmpty()) {
                BigDecimal maiorBruta = r2(rbasCondominos.stream().max(BigDecimal::compareTo).orElse(BigDecimal.ZERO));
                BigDecimal maiorAjustada = r2(maiorBruta.multiply(fatorRedutor));
                baseAposRural = maiorAjustada;
                aplicouCondominio = true;
                condominioInfo.put("aplicado", true);
                condominioInfo.put("qtd_condominos", rbasCondominos.size());
                condominioInfo.put("maior_rba_bruta_rs", maiorBruta);
                condominioInfo.put("maior_rba_ajustada_rs", maiorAjustada);
                condominioInfo.put("regra", "Condomínio/parceria rural assume o porte do integrante detentor da maior RBA.");
            } else {
                condominioInfo.put("aplicado", false);
                condominioInfo.put("qtd_condominos", 0);
                condominioInfo.put("maior_rba_bruta_rs", null);
                condominioInfo.put("maior_rba_ajustada_rs", null);
                condominioInfo.put("regra", "Lista condominos_rba_rs não informada — aplicada RABAP do projeto como fallback.");
            }
        }

        // 3. Grupo Econômico: MAX(base, rob_grupo_economico_rs, base + coligadas >= 10% ou ingerência)
        Map<String, Object> grupoInfo = calcularGrupoEconomico(baseAposRural, robGrupoEconomicoRs, empresasGrupoEconomico);
        BigDecimal robEnquadramento = (BigDecimal) grupoInfo.get("rob_grupo_efetivo_rs");
        boolean grupoAplicado = Boolean.TRUE.equals(grupoInfo.get("aplicado"));

        FaixaPorte faixaIsolada = classificarFaixaPorRob(robProj);
        FaixaPorte faixaBaseRural = classificarFaixaPorRob(baseAposRural);
        FaixaPorte faixaPorValor = classificarFaixaPorRob(robEnquadramento);

        // 4. Regra dos 70% para Cooperativas / Associações rurais (1 Grande contamina)
        FaixaPorte faixaFinal = faixaPorValor;
        String criterioDeterminante = "ROB_PROPONENTE";
        if (coopRes != null) {
            String codCoop = (String) coopRes.get("porte_codigo");
            FaixaPorte faixaCoop = FAIXAS.get(codCoop);
            if (grupoAplicado && faixaPorValor.ordem() > faixaCoop.ordem()) {
                faixaFinal = faixaPorValor;
                criterioDeterminante = "GRUPO_ECONOMICO";
            } else {
                faixaFinal = faixaCoop;
                criterioDeterminante = Boolean.TRUE.equals(coopRes.get("contaminado_por_associado_grande"))
                    ? "COOPERATIVA_CONTAMINACAO_GRANDE"
                    : "COOPERATIVA_REGRA_70";
            }
        } else if (grupoAplicado) {
            criterioDeterminante = "GRUPO_ECONOMICO";
        } else if (aplicouCondominio) {
            criterioDeterminante = "CONDOMINIO_MAIOR_RBA";
        } else if (redutor50Aplicado) {
            criterioDeterminante = "RABAP_REDUTOR_50";
        }

        boolean usarMei = !modoRural && coopRes == null;
        String porteLegal = faixaFinal.enquadramentoPadrao();
        String porteBndes = faixaFinal.classificacaoBndes();
        if ("MINI_MICRO".equals(faixaFinal.codigo()) && usarMei && robEnquadramento.compareTo(LIMITE_MEI) <= 0) {
            porteLegal = "MEI (Microempreendedor Individual - LC 123/2006)";
            porteBndes = "Microempresa";
        }

        boolean vedacaoImportados = faixaFinal.ordem() >= 4
            || robEnquadramento.compareTo(LIMITE_PEQUENO_MEDIO) > 0;
        String regraNac = vedacaoImportados
            ? "ROB de enquadramento > R$ 16 milhões: VEDADO financiar máquinas/equipamentos "
              + "importados ou com nacionalização < 60%, salvo Ex-tarifário CAMEX, PPB, II 0% ou FUNGETUR "
              + "(conhecimento/01 §3)."
            : "ROB de enquadramento <= R$ 16 milhões: exige nacionalização >= 60% / CFI BNDES como "
              + "regra geral, sem a vedação absoluta de importados aplicável acima de R$ 16 milhões "
              + "(conhecimento/01 §3).";

        boolean reenquadrado = !faixaFinal.codigo().equals(faixaIsolada.codigo());
        boolean reenquadradoPorGrupo = grupoAplicado && faixaPorValor.ordem() > faixaBaseRural.ordem();

        List<String> alertas = new ArrayList<>();
        if (grupoAplicado) {
            alertas.add("Grupo Econômico aplicado (>= 10% do capital ou ingerência): ROB elevada de R$ "
                + baseAposRural + " para R$ " + robEnquadramento
                + (reenquadradoPorGrupo ? " — porte reenquadrado para cima." : "."));
        }
        if (redutor50Aplicado) {
            String ativDesc = atividadeCanonica != null
                ? ATIVIDADES_RABAP_REDUTOR_50.get(atividadeCanonica)
                : (atividadeRuralRabap != null ? atividadeRuralRabap : "atividade rural elegível");
            alertas.add("Redutor regulamentar de 50% no RABAP aplicado (" + ativDesc + "): R$ "
                + rabapBruta + " -> R$ " + rabapAjustada + ".");
        }
        if (aplicouCondominio && condominioInfo != null) {
            alertas.add("Regra de condomínio/parceria rural: enquadrado pela maior RBA entre os "
                + condominioInfo.get("qtd_condominos") + " integrantes (R$ "
                + condominioInfo.get("maior_rba_ajustada_rs") + ").");
        }
        if (coopRes != null) {
            alertas.add((String) coopRes.get("regra_aplicada"));
        }
        if (vedacaoImportados) {
            alertas.add(regraNac);
        }

        Map<String, Object> rabapRural = new LinkedHashMap<>();
        rabapRural.put("modo_rural", modoRural);
        rabapRural.put("tipo_entidade_rural", tipoEntidade);
        rabapRural.put("finalidade_projeto_rural", finalidade);
        rabapRural.put("usou_rba_ultimo_exercicio", usouRbaHistorico);
        rabapRural.put("rba_ultimo_exercicio_rs", rbaUltimoExercicioRs == null ? null : r2(nonNeg(rbaUltimoExercicioRs)));
        rabapRural.put("outras_receitas_rurais_rs", r2(outrasRurais));
        rabapRural.put("rendas_trabalho_assalariado_excluidas", true);
        rabapRural.put("atividade_informada", atividadeRuralRabap);
        rabapRural.put("atividade_redutor_50_canonica", atividadeCanonica);
        rabapRural.put("redutor_50_aplicado", redutor50Aplicado);
        rabapRural.put("fator_redutor", fatorRedutor);
        rabapRural.put("rabap_bruta_rs", rabapBruta);
        rabapRural.put("rabap_ajustada_rs", rabapAjustada);
        rabapRural.put("condominio", condominioInfo);
        rabapRural.put("cooperativa", coopRes);

        Map<String, Object> detalhado = new LinkedHashMap<>();
        detalhado.put("rob_proponente_rs", r2(robProj));
        detalhado.put("rob_enquadramento_rs", r2(robEnquadramento));
        detalhado.put("criterio_determinante", criterioDeterminante);
        detalhado.put("porte_isolado_codigo", faixaIsolada.codigo());
        detalhado.put("porte_final_codigo", faixaFinal.codigo());
        detalhado.put("reenquadrado", reenquadrado);
        detalhado.put("reenquadrado_por_grupo_economico", reenquadradoPorGrupo);
        detalhado.put("limite_giro_fno_baixa_renda_rs", faixaFinal.limiteGiroBaixaRenda());
        detalhado.put("limite_giro_fno_outras_loc_rs", faixaFinal.limiteGiroOutrasLoc());
        detalhado.put("faixa_outras_fontes_np411", classificarNp411(robEnquadramento));
        detalhado.put("vedacao_maquinas_importadas_ativa", vedacaoImportados);
        detalhado.put("regra_nacionalizacao_resumo", regraNac);
        detalhado.put("grupo_economico", grupoInfo);
        detalhado.put("rabap_rural", rabapRural);
        detalhado.put("alertas_enquadramento", alertas);
        detalhado.put("fonte_normativa", FONTE_NORMATIVA);

        List<FcoKpiDtos.LinhaElegivelDto> linhas = new ArrayList<>();
        linhas.add(new FcoKpiDtos.LinhaElegivelDto(
            fundoRegional + " Empresarial / Industrial (" + bancoGestor + ")",
            "Art. 159, I, 'c' CF/88 e Lei nº 7.827/1989",
            "FNO".equals(fundoRegional) ? NORMATIVE_SOURCES.get("FNO_2026_BASA") : NORMATIVE_SOURCES.get("LEI_7827_1989"),
            faixaFinal.limiteFomentoPct(),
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
        if (("MINI_MICRO".equals(faixaFinal.codigo()) || "PEQUENO".equals(faixaFinal.codigo()))
                && robEnquadramento.compareTo(LIMITE_PEQUENO) <= 0) {
            linhas.add(new FcoKpiDtos.LinhaElegivelDto(
                "Pronampe (Programa Nacional de Apoio às Microempresas e EPPs)",
                "Lei nº 13.999/2020 e LC nº 123/2006",
                NORMATIVE_SOURCES.get("PRONAMPE_LEI_13999"),
                new BigDecimal("100.0"),
                List.of("FGO (Fundo Garantidor de Operações) até 100% + Aval Societário")
            ));
        }
        if (possuiInovacaoPdi || "INOVACAO_CTI".equals(setorNorm)) {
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
            ufNorm, fundoRegional, bancoGestor, porteLegal, porteBndes,
            faixaFinal.codigo(), faixaFinal.nomeFno(), detalhado, alerta, linhas);
    }

    public static String resolverAtividadeRabapRedutor50(String atividade) {
        String tok = normToken(atividade);
        if (tok.isEmpty()) {
            return null;
        }
        if (tok.contains("avicultura") && tok.contains("integrada") && !tok.contains("nao")) {
            return null;
        }
        if (ATIVIDADE_RABAP_ALIASES.containsKey(tok)) {
            return ATIVIDADE_RABAP_ALIASES.get(tok);
        }
        String undersc = tok.replace(" ", "_");
        return ATIVIDADE_RABAP_ALIASES.get(undersc);
    }

    private static FaixaPorte classificarFaixaPorRob(BigDecimal rob) {
        BigDecimal v = nonNeg(rob);
        if (v.compareTo(LIMITE_MINI_MICRO) <= 0) return FAIXAS.get("MINI_MICRO");
        if (v.compareTo(LIMITE_PEQUENO) <= 0) return FAIXAS.get("PEQUENO");
        if (v.compareTo(LIMITE_PEQUENO_MEDIO) <= 0) return FAIXAS.get("PEQUENO_MEDIO");
        if (v.compareTo(LIMITE_MEDIO_I) <= 0) return FAIXAS.get("MEDIO_I");
        if (v.compareTo(LIMITE_MEDIO_II) <= 0) return FAIXAS.get("MEDIO_II");
        return FAIXAS.get("GRANDE");
    }

    private static String classificarNp411(BigDecimal rob) {
        if (rob.compareTo(LIMITE_NP411_PEQUENO) <= 0) return "Pequeno (NP-411 <= R$ 500 mil)";
        if (rob.compareTo(LIMITE_NP411_MEDIO) <= 0) return "Médio (NP-411 entre R$ 500 mil e R$ 3 milhões)";
        return "Grande (NP-411 > R$ 3 milhões)";
    }

    private static Map<String, Object> calcularGrupoEconomico(
            BigDecimal robProponente,
            BigDecimal robGrupoInformado,
            List<Map<String, Object>> empresas) {

        BigDecimal robProp = r2(nonNeg(robProponente));
        BigDecimal robGrupoInf = robGrupoInformado == null ? null : r2(nonNeg(robGrupoInformado));

        List<Map<String, Object>> consideradas = new ArrayList<>();
        List<Map<String, Object>> desconsideradas = new ArrayList<>();
        BigDecimal robColigadas = BigDecimal.ZERO;

        int idx = 0;
        if (empresas != null) {
            for (Map<String, Object> emp : empresas) {
                idx++;
                if (emp == null) continue;
                String nome = strOr(emp.get("razao_social"), strOr(emp.get("nome"), "Coligada #" + idx));
                String cnpj = strOr(emp.get("cnpj"), strOr(emp.get("cnpj_ou_cpf"), ""));
                BigDecimal pctPart = toBigDecimal(emp.get("pct_participacao"));
                boolean ingerencia = toBool(emp.get("ingerencia")) || toBool(emp.get("ingerencia_bool"));
                BigDecimal robEmp = nonNeg(toBigDecimal(
                    emp.containsKey("rob_anual_rs") ? emp.get("rob_anual_rs") : emp.get("rob_rs")));

                boolean qualificada = pctPart.compareTo(PERCENTUAL_MINIMO_COLIGADA) >= 0 || ingerencia;
                String criterio;
                if (pctPart.compareTo(PERCENTUAL_MINIMO_COLIGADA) >= 0 && ingerencia) {
                    criterio = "participacao_>=_10pct_e_ingerencia";
                } else if (pctPart.compareTo(PERCENTUAL_MINIMO_COLIGADA) >= 0) {
                    criterio = "participacao_>=_10pct";
                } else if (ingerencia) {
                    criterio = "funcao_de_ingerencia";
                } else {
                    criterio = "abaixo_10pct_sem_ingerencia";
                }

                Map<String, Object> item = new LinkedHashMap<>();
                item.put("razao_social", nome);
                item.put("cnpj", cnpj);
                item.put("pct_participacao", r2(pctPart));
                item.put("ingerencia", ingerencia);
                item.put("rob_anual_rs", r2(robEmp));
                item.put("criterio", criterio);

                if (qualificada) {
                    consideradas.add(item);
                    robColigadas = robColigadas.add(robEmp);
                } else {
                    desconsideradas.add(item);
                }
            }
        }

        BigDecimal robSomadoColigadas = r2(robProp.add(robColigadas));
        BigDecimal robEfetivo = robProp.max(robSomadoColigadas);
        if (robGrupoInf != null) {
            robEfetivo = robEfetivo.max(robGrupoInf);
        }
        robEfetivo = r2(robEfetivo);
        boolean aplicado = robEfetivo.compareTo(robProp) > 0;

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("aplicado", aplicado);
        res.put("rob_proponente_rs", robProp);
        res.put("rob_grupo_informado_rs", robGrupoInf);
        res.put("rob_coligadas_qualificadas_rs", r2(robColigadas));
        res.put("rob_somado_coligadas_rs", robSomadoColigadas);
        res.put("rob_grupo_efetivo_rs", robEfetivo);
        res.put("criterio_coligada", "participação >= 10% do capital social ou função de ingerência");
        res.put("empresas_consideradas_qtd", consideradas.size());
        res.put("empresas_desconsideradas_qtd", desconsideradas.size());
        res.put("empresas_consideradas", consideradas);
        res.put("empresas_desconsideradas", desconsideradas);
        return res;
    }

    private static Map<String, Object> classificarCooperativaRural(Map<String, Integer> quadro) {
        if (quadro == null || quadro.isEmpty()) {
            return null;
        }
        Map<String, Integer> contagem = new LinkedHashMap<>();
        contagem.put("MINI_MICRO", 0);
        contagem.put("PEQUENO", 0);
        contagem.put("PEQUENO_MEDIO", 0);
        contagem.put("MEDIO_I", 0);
        contagem.put("MEDIO_II", 0);
        contagem.put("GRANDE", 0);

        for (Map.Entry<String, Integer> e : quadro.entrySet()) {
            String tok = normToken(e.getKey());
            String cod = COOP_PORTE_ALIASES.getOrDefault(tok, COOP_PORTE_ALIASES.get(tok.replace(" ", "_")));
            if (cod == null || e.getValue() == null) continue;
            int qtd = Math.max(0, e.getValue());
            contagem.put(cod, contagem.get(cod) + qtd);
        }

        int total = contagem.values().stream().mapToInt(Integer::intValue).sum();
        if (total <= 0) {
            return null;
        }

        int mini = contagem.get("MINI_MICRO");
        int peq = contagem.get("PEQUENO");
        int pm = contagem.get("PEQUENO_MEDIO");
        int m1 = contagem.get("MEDIO_I");
        int grande = contagem.get("GRANDE");

        BigDecimal pctMini = pct(mini, total);
        BigDecimal pctAtePeq = pct(mini + peq, total);
        BigDecimal pctAtePm = pct(mini + peq + pm, total);
        BigDecimal pctAteM1 = pct(mini + peq + pm + m1, total);
        BigDecimal pctAteM2 = pct(total - grande, total);
        BigDecimal pctGrande = pct(grande, total);

        boolean contaminado = grande > 0;
        String porteCodigo;
        String regra;
        if (contaminado) {
            porteCodigo = "GRANDE";
            regra = "Contaminação absoluta: presença de " + grande
                + " associado(s) de Grande porte no quadro social ativo (" + total
                + " associados) reenquadra toda a cooperativa/associação como Grande.";
        } else if (pctMini.compareTo(LIMIAR_COOPERATIVA_PCT) >= 0) {
            porteCodigo = "MINI_MICRO";
            regra = "Regra dos 70%: " + pctMini + "% dos associados ativos são Mini/Micro (>= 70%).";
        } else if (pctAtePeq.compareTo(LIMIAR_COOPERATIVA_PCT) >= 0) {
            porteCodigo = "PEQUENO";
            regra = "Regra dos 70%: " + pctAtePeq + "% dos associados ativos são Mini + Pequeno (>= 70%).";
        } else if (pctAtePm.compareTo(LIMIAR_COOPERATIVA_PCT) >= 0) {
            porteCodigo = "PEQUENO_MEDIO";
            regra = "Regra dos 70%: " + pctAtePm + "% dos associados ativos são Pequeno-Médio ou inferiores (>= 70%).";
        } else if (pctAteM1.compareTo(LIMIAR_COOPERATIVA_PCT) >= 0) {
            porteCodigo = "MEDIO_I";
            regra = "Regra dos 70%: " + pctAteM1 + "% dos associados ativos são Médio I ou inferiores (>= 70%).";
        } else {
            porteCodigo = "MEDIO_II";
            regra = "Regra dos 70%: " + pctAteM2 + "% dos associados ativos são Médio II ou inferiores (>= 70%).";
        }

        Map<String, Object> pcts = new LinkedHashMap<>();
        pcts.put("mini_micro_pct", pctMini);
        pcts.put("ate_pequeno_pct", pctAtePeq);
        pcts.put("ate_pequeno_medio_pct", pctAtePm);
        pcts.put("ate_medio_i_pct", pctAteM1);
        pcts.put("ate_medio_ii_pct", pctAteM2);
        pcts.put("grande_pct", pctGrande);

        Map<String, Object> out = new LinkedHashMap<>();
        out.put("porte_codigo", porteCodigo);
        out.put("total_associados_ativos", total);
        out.put("contagem_por_porte", contagem);
        out.put("percentuais_acumulados", pcts);
        out.put("contaminado_por_associado_grande", contaminado);
        out.put("regra_aplicada", regra);
        return out;
    }

    private static List<BigDecimal> extrairRbasCondominos(List<Object> condominos) {
        List<BigDecimal> out = new ArrayList<>();
        if (condominos == null) return out;
        for (Object item : condominos) {
            Object raw = item;
            if (item instanceof Map<?, ?> m) {
                raw = m.containsKey("rba_rs") ? m.get("rba_rs")
                    : (m.containsKey("rob_anual_rs") ? m.get("rob_anual_rs") : m.get("rob_rs"));
            }
            if (raw == null) continue;
            try {
                BigDecimal v = new BigDecimal(raw.toString().trim());
                if (v.compareTo(BigDecimal.ZERO) >= 0) {
                    out.add(v);
                }
            } catch (NumberFormatException ignored) {
                // ignora entradas inválidas defensivamente
            }
        }
        return out;
    }

    private static BigDecimal pct(int num, int den) {
        return BigDecimal.valueOf(num)
            .multiply(new BigDecimal("100"))
            .divide(BigDecimal.valueOf(den), 2, RoundingMode.HALF_EVEN);
    }

    private static BigDecimal nonNeg(BigDecimal v) {
        return (v == null || v.compareTo(BigDecimal.ZERO) < 0) ? BigDecimal.ZERO : v;
    }

    private static BigDecimal r2(BigDecimal v) {
        return v.setScale(2, RoundingMode.HALF_EVEN);
    }

    private static BigDecimal toBigDecimal(Object o) {
        if (o == null) return BigDecimal.ZERO;
        if (o instanceof BigDecimal bd) return bd;
        if (o instanceof Number n) return BigDecimal.valueOf(n.doubleValue());
        try {
            return new BigDecimal(o.toString().trim());
        } catch (NumberFormatException e) {
            return BigDecimal.ZERO;
        }
    }

    private static boolean toBool(Object o) {
        if (o instanceof Boolean b) return b;
        if (o == null) return false;
        return "true".equalsIgnoreCase(o.toString().trim());
    }

    private static String strOr(Object o, String fallback) {
        if (o == null) return fallback;
        String s = o.toString().trim();
        return s.isEmpty() ? fallback : s;
    }

    private static String normToken(String s) {
        if (s == null || s.isBlank()) return "";
        String norm = Normalizer.normalize(s, Normalizer.Form.NFKD)
            .replaceAll("\\p{M}+", "")
            .toLowerCase(Locale.ROOT)
            .replace("-", " ")
            .trim()
            .replaceAll("\\s+", " ");
        return norm;
    }
}
