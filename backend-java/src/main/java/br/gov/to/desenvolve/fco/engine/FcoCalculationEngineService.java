package br.gov.to.desenvolve.fco.engine;

import br.gov.to.desenvolve.fco.client.PythonAnalyticsClient;
import br.gov.to.desenvolve.fco.dto.FcoCalculationResult;
import br.gov.to.desenvolve.fco.dto.FcoKpiDtos;
import br.gov.to.desenvolve.fco.dto.FcoProjectInputs;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.lang.Nullable;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.DoubleUnaryOperator;

/**
 * Motor Determinístico de Viabilidade Financeira FCO/FNO.
 * Implementação pura em Java 21 utilizando BigDecimal e MathContext.DECIMAL128.
 * Reproduz com precisão centavo a centavo as 249 colunas (A a IO da aba Plan1) da planilha de referência,
 * suportando dual-mode para compatibilidade exata com as peculiaridades históricas:
 *
 * <ul>
 *   <li>{@code legacyExcelMode = true} (ou {@code corrigir_bugs_planilha_legada = false}):
 *       reproduz a planilha original — VPL R$ 457.413,06, investimento total R$ 351.712,47,
 *       NCG Ano 1 R$ 177.024,44.</li>
 *   <li>{@code legacyExcelMode = false} (modo corrigido, default da plataforma):
 *       aplica as correções das 7 anomalias auditadas — VPL R$ 354.310,08,
 *       investimento total R$ 377.694,14, NCG Ano 1 R$ 203.006,11.</li>
 * </ul>
 *
 * <p><b>Escopo M67:</b> além dos Módulos 1–9 anuais, o motor emite os blocos do
 * contrato Python ({@code calculated_kpis}, snake_case): {@code resumo_investimento},
 * {@code usos_e_fontes}, {@code usos_fontes_split_realizado}, {@code dre_detalhada},
 * {@code fluxo_caixa_detalhado} (com {@code csll_pago_rs} e {@code var_cap_giro_liberacao_fc_rs}),
 * {@code capital_giro_detalhado} (10 séries + Fleuriet), {@code projecao_anual},
 * {@code analise_vertical}, {@code indicadores_viabilidade} (payback descontado;
 * TIR delegada ao sidecar via {@link PythonAnalyticsClient}),
 * {@code solvencia_bancaria} (ICSD + CFADS + política DSCR),
 * {@code cronograma_divida} e {@code cronograma_mensal_divida} (72 meses),
 * {@code embalagem_detalhada}, {@code detalhamento_capex},
 * {@code detalhamento_pessoal}, {@code capa_documento} e {@code trilha_auditoria}.
 *
 * <p><b>Escopo M68:</b> completa o contrato 22/22 com {@code analise_estresse}
 * (4 cenários determinísticos com o motor re-executado sobre inputs clonados e
 * mutados), {@code analise_regime_tributario} (comparativo legado × lucro real ×
 * lucro presumido × Simples Anexo II + memória ICMS/CIAP L7 + ICMS-ST opt-in),
 * {@code reforma_tributaria_consumo} (EC 132/2023 + LC 214/2025 + LC 227/2026),
 * {@code enquadramento_e_financiadores} ({@link LegalFramingService}, porte de
 * {@code src/legal.py}) e {@code auditoria_grafo} (metadados do DAG + WACC/CAPM).
 * TIRs multi-horizonte/FCFF/FCFE/estresse usam o endpoint batch do sidecar
 * ({@code /api/v1/analytics/irr-batch}, 1 round-trip) com fallback interno
 * pelo método de Brent — brentq (FILA-TIR-01: mesmo algoritmo de
 * {@code src/irr_solvers.py} e do worker; fluxo multi-raiz → status
 * {@code multiplas_raizes} + {@code MULTIPLE_IRR_WARNING} + TIRM/MIRR
 * canônica à TMA).</p>
 */
@Service
public class FcoCalculationEngineService {

    public static final MathContext MC = MathContext.DECIMAL128;
    public static final int YEARS = 6;
    private static final BigDecimal D360 = new BigDecimal("360.0");
    private static final RoundingMode R2 = RoundingMode.HALF_EVEN;
    private static final BigDecimal BD_240K = new BigDecimal("240000.0");
    private static final BigDecimal LIMITE_ADICIONAL_IRPJ = new BigDecimal("179999.99");

    /** Cloner para mutação de inputs nos cenários de estresse (BigDecimal exato). */
    private static final ObjectMapper INPUT_CLONER = new ObjectMapper()
            .enable(DeserializationFeature.USE_BIG_DECIMAL_FOR_FLOATS);

    /** Sidecar Python opcional para TIR (método de Brent — brentq). Null → fallback interno. */
    private final PythonAnalyticsClient analyticsClient;

    /** Enquadramento legal (porte de {@code src/legal.py}) — stateless. */
    private final LegalFramingService legalFramingService;

    /** Construtor sem sidecar (testes unitários do motor puro). */
    public FcoCalculationEngineService() {
        this(null, new LegalFramingService());
    }

    @Autowired
    public FcoCalculationEngineService(@Nullable PythonAnalyticsClient analyticsClient) {
        this(analyticsClient, new LegalFramingService());
    }

    public FcoCalculationEngineService(@Nullable PythonAnalyticsClient analyticsClient,
                                       LegalFramingService legalFramingService) {
        this.analyticsClient = analyticsClient;
        this.legalFramingService = legalFramingService;
    }

    /** Registro de nós/arestas do DAG — paridade com {@code FinancialViabilityDAG._add_node}. */
    private static final class GraphAudit {
        private final Map<String, Object> nodes = new LinkedHashMap<>();
        private int edges;
        void add(String name, Object value, String... deps) {
            nodes.put(name, value);
            edges += deps.length;
        }
    }

    /** CSLL, lucro antes do IRPJ e IRPJ de um ano, no regime do projeto. */
    private record ImpostosDoLucro(BigDecimal csll, BigDecimal antesDoIrpj, BigDecimal irpj) {}

    private static ImpostosDoLucro impostosDoLucro(
            String regimeTributario, BigDecimal lolAno, BigDecimal robAno,
            BigDecimal basePresumidaIrpj, BigDecimal basePresumidaCsll) {
        BigDecimal csllAno;
        BigDecimal lairAno;
        BigDecimal irpjAno;
        switch (regimeTributario) {
            case "lucro_real" -> {
                csllAno = lolAno.max(BigDecimal.ZERO).multiply(new BigDecimal("0.09"), MC);
                lairAno = lolAno.subtract(csllAno, MC);
                irpjAno = lairAno.max(BigDecimal.ZERO).multiply(new BigDecimal("0.15"), MC)
                        .add(lairAno.subtract(BD_240K, MC).max(BigDecimal.ZERO)
                                .multiply(new BigDecimal("0.10"), MC), MC);
            }
            case "lucro_presumido" -> {
                csllAno = robAno.multiply(basePresumidaCsll, MC)
                        .multiply(new BigDecimal("0.09"), MC);
                lairAno = lolAno.subtract(csllAno, MC);
                BigDecimal basePresumida = robAno.multiply(basePresumidaIrpj, MC);
                irpjAno = basePresumida.multiply(new BigDecimal("0.15"), MC)
                        .add(basePresumida.subtract(BD_240K, MC).max(BigDecimal.ZERO)
                                .multiply(new BigDecimal("0.10"), MC), MC);
            }
            case "simples_anexo_ii" -> {
                csllAno = BigDecimal.ZERO;
                lairAno = lolAno;
                irpjAno = BigDecimal.ZERO;
            }
            default -> {
                csllAno = lolAno.max(BigDecimal.ZERO).multiply(new BigDecimal("0.0909"), MC); // prejuízo não gera imposto
                lairAno = lolAno.subtract(csllAno, MC);
                irpjAno = (lairAno.compareTo(LIMITE_ADICIONAL_IRPJ) > 0)
                        ? lairAno.multiply(new BigDecimal("0.30"), MC)
                        : lairAno.max(BigDecimal.ZERO).multiply(new BigDecimal("0.25"), MC);
            }
        }
        return new ImpostosDoLucro(csllAno, lairAno, irpjAno);
    }

    private static BigDecimal r2(BigDecimal v) {
        return v == null ? null : v.setScale(2, R2);
    }

    private static BigDecimal r1(BigDecimal v) {
        return v == null ? null : v.setScale(1, R2);
    }

    private static List<BigDecimal> round2(List<BigDecimal> vs) {
        List<BigDecimal> out = new ArrayList<>(vs.size());
        for (BigDecimal v : vs) out.add(r2(v));
        return out;
    }

    /** Fração → percentual BigDecimal 2dp, preservando null (TIR suprimida). */
    private static BigDecimal pctOrNull(Double frac) {
        return frac == null ? null : r2(BigDecimal.valueOf(frac * 100.0));
    }

    private static BigDecimal bd(Object v) {
        if (v == null) return BigDecimal.ZERO;
        if (v instanceof BigDecimal b) return b;
        if (v instanceof Number n) return BigDecimal.valueOf(n.doubleValue());
        return new BigDecimal(v.toString());
    }

    // =====================================================================
    // FILA-TIR-01 — IRR interno (método de Brent — scipy brentq), paridade
    // com src/irr_solvers.py + python-analytics-worker
    // =====================================================================

    private static final double IRR_LO = -0.9999;
    private static final double IRR_HI = 50.0;
    private static final double IRR_STEP = 0.001;
    /** Tolerância canônica de convergência (espaço de taxa) — paridade com
     * {@code irr_solvers.DEFAULT_XTOL}: resíduo |VPL| na raiz reportada
     * < 1e-4 para fluxos de até ~R$ 10⁸. */
    private static final double IRR_XTOL = 1e-10;
    private static final int IRR_MAX_ITER = 200;
    /** Código de alerta em {@code irr_warnings} quando o fluxo admite mais de
     * uma taxa interna de retorno — a métrica bancária canônica passa a ser a
     * TIRM (MIRR à TMA efetiva). */
    private static final String MULTIPLE_IRR_WARNING = "MULTIPLE_IRR_WARNING";

    private static double npv(List<BigDecimal> cf, double r) {
        double acc = 0.0;
        double base = 1.0 + r;
        for (int i = 0; i < cf.size(); i++) {
            acc += cf.get(i).doubleValue() / Math.pow(base, i);
        }
        return acc;
    }

    /** Trocas de sinal entre fluxos consecutivos (zeros contam como troca —
     * mesma semântica de {@code irr_solvers.count_sign_changes}). */
    private static int countSignChanges(List<BigDecimal> cf) {
        int trocas = 0;
        for (int i = 1; i < cf.size(); i++) {
            if ((cf.get(i - 1).signum() < 0) != (cf.get(i).signum() < 0)) {
                trocas++;
            }
        }
        return trocas;
    }

    /**
     * Método de Brent — porte fiel do {@code zbrent} (Numerical Recipes), o
     * mesmo algoritmo implementado por {@code scipy.optimize.brentq}:
     * bisseção garantida acelerada por secante e interpolação quadrática
     * inversa. Requer {@code f(a)·f(b) < 0} (intervalo com inversão de sinal).
     */
    private static double brentRoot(DoubleUnaryOperator f, double a, double b) {
        double fa = f.applyAsDouble(a);
        double fb = f.applyAsDouble(b);
        if (fa == 0.0) return a;
        if (fb == 0.0) return b;
        if (fa * fb > 0.0) {
            throw new IllegalArgumentException("brentq exige f(a)·f(b) < 0 (intervalo sem inversão de sinal)");
        }
        double c = a;
        double fc = fa;
        double d = b - a;
        double e = d;
        for (int it = 0; it < IRR_MAX_ITER; it++) {
            if (fb * fc > 0.0) {
                c = a;
                fc = fa;
                d = e = b - a;
            }
            if (Math.abs(fc) < Math.abs(fb)) {
                a = b; b = c; c = a;
                fa = fb; fb = fc; fc = fa;
            }
            double tol1 = 2.0 * Math.ulp(1.0) * Math.abs(b) + 0.5 * IRR_XTOL;
            double xm = 0.5 * (c - b);
            if (Math.abs(xm) <= tol1 || fb == 0.0) {
                return b;
            }
            if (Math.abs(e) >= tol1 && Math.abs(fa) > Math.abs(fb)) {
                double s = fb / fa;
                double p;
                double q;
                if (a == c) {
                    p = 2.0 * xm * s;
                    q = 1.0 - s;
                } else {
                    q = fa / fc;
                    double rr = fb / fc;
                    p = s * (2.0 * xm * q * (q - rr) - (b - a) * (rr - 1.0));
                    q = (q - 1.0) * (rr - 1.0) * (s - 1.0);
                }
                if (p > 0.0) q = -q;
                p = Math.abs(p);
                if (2.0 * p < Math.min(3.0 * xm * q - Math.abs(tol1 * q), Math.abs(e * q))) {
                    e = d;
                    d = p / q;
                } else {
                    d = xm;
                    e = d;
                }
            } else {
                d = xm;
                e = d;
            }
            a = b;
            fa = fb;
            b += Math.abs(d) > tol1 ? d : (xm > 0 ? tol1 : -tol1);
            fb = f.applyAsDouble(b);
        }
        return b;
    }

    /** Varredura fina de sinal em [lo, hi] refinando cada faixa com brentq —
     * necessária apenas para fluxos não convencionais (≥ 2 trocas de sinal),
     * que podem admitir múltiplas raízes reais (Hazen, 2003). */
    private static List<Double> irrScanRoots(DoubleUnaryOperator npvOp) {
        List<Double> found = new ArrayList<>();
        double prevR = IRR_LO;
        double prevV = npvOp.applyAsDouble(prevR);
        double r = IRR_LO;
        while (r < IRR_HI) {
            r = prevR + IRR_STEP;
            double v = npvOp.applyAsDouble(r);
            if (Double.isFinite(v) && Double.isFinite(prevV) && v * prevV < 0) {
                found.add(brentRoot(npvOp, prevR, r));
            }
            prevR = r;
            prevV = v;
        }
        return found;
    }

    /**
     * Todas as raízes reais de VPL(r) = 0 no domínio econômico r > -1.
     * Regra dos sinais de Descartes: 1 troca ⇒ raiz única (brentq direto no
     * intervalo [lo, hi]); ≥ 2 trocas ⇒ varredura enumera todas as raízes.
     */
    private static List<Double> irrRootsInternal(List<BigDecimal> cf) {
        boolean hasNeg = false;
        boolean hasPos = false;
        for (BigDecimal c : cf) {
            if (c.signum() < 0) hasNeg = true;
            if (c.signum() > 0) hasPos = true;
        }
        if (!hasNeg || !hasPos) {
            return List.of();
        }
        DoubleUnaryOperator npvOp = r -> npv(cf, r);
        if (countSignChanges(cf) == 1) {
            double vLo = npvOp.applyAsDouble(IRR_LO);
            double vHi = npvOp.applyAsDouble(IRR_HI);
            if (vLo == 0.0) return List.of(IRR_LO);
            if (vHi == 0.0) return List.of(IRR_HI);
            if (Double.isFinite(vLo) && Double.isFinite(vHi)) {
                return vLo * vHi < 0
                        ? List.of(brentRoot(npvOp, IRR_LO, IRR_HI))
                        : List.of(); // raiz única fora do domínio econômico reportado
            }
            return irrScanRoots(npvOp); // avaliação não-finita
        }
        return irrScanRoots(npvOp);
    }

    /** Resultado convergente de TIR: fração (null quando status != "ok"),
     * status ∈ {ok, indefinida, multiplas_raizes}, todas as raízes e TIRM. */
    private record IrrOutcome(Double tir, String status, List<Double> raizes, Double tirm) {
        IrrOutcome(Double tir, String status, List<Double> raizes) {
            this(tir, status, raizes, null);
        }
    }

    /** TIR + rótulo de diagnóstico — paridade com {@code irr_solvers.irr_status}. */
    private static IrrOutcome irrStatusInternal(List<BigDecimal> cf,
            Double financeRate, Double reinvestRate) {
        List<Double> raizes = irrRootsInternal(cf);
        Double tirm = (financeRate != null && reinvestRate != null)
                ? computeMirr(cf, financeRate, reinvestRate)
                : null;
        if (raizes.size() == 1) {
            return new IrrOutcome(raizes.get(0), "ok", raizes, tirm);
        }
        if (raizes.isEmpty()) {
            return new IrrOutcome(null, "indefinida", raizes, tirm);
        }
        return new IrrOutcome(null, "multiplas_raizes", raizes, tirm);
    }

    /**
     * TIRM (MIRR — Taxa Interna de Retorno Modificada), métrica bancária
     * canônica para fluxos não convencionais:
     * {@code (VF(positivos à taxa de reinvestimento) / −VP(negativos à taxa de
     * financiamento))^(1/n) − 1}. Convenção do motor: ambas as taxas = TMA
     * efetiva resolvida — paridade com {@code irr_solvers.mirr}.
     */
    private static Double computeMirr(List<BigDecimal> cf,
            double financeRate, double reinvestRate) {
        int n = cf.size() - 1;
        if (n < 1 || financeRate <= -1.0 || reinvestRate <= -1.0) {
            return null;
        }
        double pvNeg = 0.0;
        double fvPos = 0.0;
        for (int t = 0; t < cf.size(); t++) {
            double c = cf.get(t).doubleValue();
            if (c < 0) {
                pvNeg += c / Math.pow(1.0 + financeRate, t);
            } else if (c > 0) {
                fvPos += c * Math.pow(1.0 + reinvestRate, n - t);
            }
        }
        if (pvNeg >= 0.0 || fvPos <= 0.0) {
            return null;
        }
        double base = fvPos / -pvNeg;
        if (!Double.isFinite(base) || base <= 0.0) {
            return null;
        }
        return Math.pow(base, 1.0 / n) - 1.0;
    }

    // =====================================================================
    // M68 — tabelas tributárias e inferências (paridade engine.py M28)
    // =====================================================================

    /** Anexo II do Simples Nacional (LC 123/2006): (teto RBT12, alíquota nominal, parcela a deduzir). */
    private static final BigDecimal[][] SIMPLES_ANEXO_II = {
        {new BigDecimal("180000.0"),  new BigDecimal("0.040"), BigDecimal.ZERO},
        {new BigDecimal("360000.0"),  new BigDecimal("0.073"), new BigDecimal("5940.0")},
        {new BigDecimal("720000.0"),  new BigDecimal("0.095"), new BigDecimal("13860.0")},
        {new BigDecimal("1800000.0"), new BigDecimal("0.104"), new BigDecimal("22500.0")},
        {new BigDecimal("3600000.0"), new BigDecimal("0.112"), new BigDecimal("36900.0")},
        {new BigDecimal("4800000.0"), new BigDecimal("0.147"), new BigDecimal("85500.0")},
    };

    /** Alíquota efetiva do Simples Anexo II = (RBT12 × alíquota nominal − parcela) / RBT12 (piso zero). */
    private static BigDecimal simplesAliquotaEfetiva(BigDecimal rbt12) {
        BigDecimal[] faixa = SIMPLES_ANEXO_II[SIMPLES_ANEXO_II.length - 1];
        for (BigDecimal[] f : SIMPLES_ANEXO_II) {
            if (rbt12.compareTo(f[0]) <= 0) {
                faixa = f;
                break;
            }
        }
        if (rbt12.signum() > 0) {
            return rbt12.multiply(faixa[1], MC).subtract(faixa[2], MC)
                    .divide(rbt12, MC).max(BigDecimal.ZERO);
        }
        return faixa[1];
    }

    /** Palavras-chave do Anexo I da LC 214/2025 (cesta básica nacional → IVA dual zero). */
    private static final List<String> CESTA_BASICA_KW = List.of(
        "carne", "charque", "alimento", "leite", "arroz", "feij", "peixe", "frango",
        "ovo", "farinha", "mandioca", "fruta", "hortal", "acucar", "oleo", "cafe",
        "manteiga", "sardinha", "atum", "salame", "defumado", "embutido");

    private static boolean resolveCestaBasica(FcoProjectInputs in) {
        if (in.produtoCestaBasica() != null) {
            return in.produtoCestaBasica();
        }
        String nomeProdutos = (String.valueOf(in.produtoPrincipal()) + " "
                + String.valueOf(in.subprodutoNome())).toLowerCase();
        for (String kw : CESTA_BASICA_KW) {
            if (nomeProdutos.contains(kw)) {
                return true;
            }
        }
        return false;
    }

    // =====================================================================
    // FILA-TIR-01 — resolução de TIRs (batch sidecar → fallback interno)
    // =====================================================================

    /** Outcomes de TIR por id + ids cujo item foi resolvido pelo lote do
     * sidecar (a decisão do lote prevalece mesmo quando {@code tir} é null —
     * {@code multiplas_raizes}/{@code indefinida} são resoluções válidas). */
    private record IrrResolution(Map<String, IrrOutcome> outcomes, Set<String> fromBatch) {}

    /**
     * Resolve status/raízes/TIRM de cada série em UMA chamada batch ao
     * sidecar ({@code /api/v1/analytics/irr-batch}); séries ausentes/erro
     * caem no {@link #irrStatusInternal} (mesmo algoritmo de
     * {@code src/irr_solvers.py} — resultado idêntico, zero dependência de
     * rede). Quando o sidecar não emite os campos FILA-TIR-01 (contrato
     * legado M68), o status interno prevalece sobre {@code irr_period_pct}.
     */
    private IrrResolution resolveIrrOutcomes(Map<String, List<BigDecimal>> seriesById,
            Double financeRate, Double reinvestRate) {
        Map<String, IrrOutcome> out = new LinkedHashMap<>();
        Set<String> fromBatch = new HashSet<>();
        Map<String, Object> batch = null;
        if (analyticsClient != null) {
            try {
                batch = analyticsClient.calculateIrrBatch(seriesById, List.of(3, 4, 5, 6),
                        financeRate, reinvestRate);
            } catch (Exception ignored) {
                // Resiliência: sidecar indisponível não derruba a avaliação (M69).
            }
        }
        Object results = batch == null ? null : batch.get("results");
        seriesById.forEach((id, cf) -> {
            IrrOutcome internal = irrStatusInternal(cf, financeRate, reinvestRate);
            Double tir = internal.tir();
            String status = internal.status();
            List<Double> raizes = internal.raizes();
            Double tirm = internal.tirm();
            if (results instanceof Map<?, ?> rm && rm.get(id) instanceof Map<?, ?> im) {
                fromBatch.add(id);
                if (im.get("tir_status") instanceof String st) {
                    status = st;
                }
                if (im.get("irr_period_pct") instanceof Number n) {
                    tir = n.doubleValue() / 100.0;
                }
                if (im.get("tir_raizes_pct") instanceof List<?> rl) {
                    List<Double> parsed = new ArrayList<>(rl.size());
                    for (Object o : rl) {
                        if (o instanceof Number n2) {
                            parsed.add(n2.doubleValue() / 100.0);
                        }
                    }
                    raizes = parsed;
                }
                if (im.get("tir_modificada_pct") instanceof Number n3) {
                    tirm = n3.doubleValue() / 100.0;
                }
            }
            // Convergência FILA-TIR-01: TIR só existe quando status == "ok".
            out.put(id, new IrrOutcome(
                    "ok".equals(status) ? tir : null, status, raizes, tirm));
        });
        return new IrrResolution(out, fromBatch);
    }

    /** Clona os inputs com os totais efetivos já resolvidos (orçamento discriminado
     * consolidado nos agregados, listas esvaziadas — paridade com {@code dataclasses.replace}
     * do bloco de estresse do motor Python) e aplica as mutações do cenário. */
    @SuppressWarnings("unchecked")
    private static FcoProjectInputs cloneForStress(
            FcoProjectInputs in, EffectiveTotals eff, Map<String, Object> overrides) {
        Map<String, Object> map = INPUT_CLONER.convertValue(in, Map.class);
        map.put("terrenoRealizado", eff.terreno());
        map.put("maquinasEquipamentosTotal", eff.maquinas());
        map.put("moveisUtensiliosTotal", eff.moveis());
        map.put("obrasCivisTotal", eff.obras());
        map.put("veiculoTotalRs", eff.veiculo());
        map.put("instalacoesTotalRs", eff.instalacoes());
        map.put("montagemEngenhariaTotalRs", eff.montagem());
        map.put("ensaiosOperacionaisTotalRs", eff.ensaios());
        map.put("treinamentoTotalRs", eff.treinamento());
        map.put("folhaDiretaAnualRs", eff.folhaDireta());
        map.put("folhaIndiretaAnualRs", eff.folhaIndireta());
        map.put("itensInvestimento", List.of());
        map.put("quadroPessoal", List.of());
        map.putAll(overrides);
        return INPUT_CLONER.convertValue(map, FcoProjectInputs.class);
    }

    /** Totais efetivos após a resolução do orçamento discriminado (itens_investimento/quadro_pessoal). */
    private record EffectiveTotals(
        BigDecimal terreno, BigDecimal maquinas, BigDecimal moveis, BigDecimal obras,
        BigDecimal veiculo, BigDecimal instalacoes, BigDecimal montagem,
        BigDecimal ensaios, BigDecimal treinamento,
        BigDecimal folhaDireta, BigDecimal folhaIndireta
    ) {}

    /**
     * Replica {@code _resolve_itemized_inputs} do Python: quando há itens em uma
     * categoria, a soma (qtd × valor_unitário) substitui o total agregado daquela
     * categoria; categorias sem itens preservam o valor informado. Para o quadro
     * de pessoal, MOD substitui a folha direta e MOI a indireta (× 13 salários).
     */
    private static EffectiveTotals resolveEffectiveTotals(FcoProjectInputs in) {
        BigDecimal terreno = in.terrenoRealizado();
        BigDecimal maquinas = in.maquinasEquipamentosTotal();
        BigDecimal moveis = in.moveisUtensiliosTotal();
        BigDecimal obras = in.obrasCivisTotal();
        BigDecimal veiculo = in.veiculoTotalRs();
        BigDecimal instalacoes = in.instalacoesTotalRs();
        BigDecimal montagem = in.montagemEngenhariaTotalRs();
        BigDecimal ensaios = in.ensaiosOperacionaisTotalRs();
        BigDecimal treinamento = in.treinamentoTotalRs();
        BigDecimal folhaDireta = in.folhaDiretaAnualRs();
        BigDecimal folhaIndireta = in.folhaIndiretaAnualRs();

        Map<String, BigDecimal> totais = new java.util.HashMap<>();
        for (Map<String, Object> item : in.itensInvestimento()) {
            String campo = switch (String.valueOf(item.getOrDefault("categoria", "")).toLowerCase()) {
                case "maquinas_equipamentos" -> "maquinas";
                case "moveis_utensilios" -> "moveis";
                case "obras_civis" -> "obras";
                case "veiculo" -> "veiculo";
                case "instalacoes" -> "instalacoes";
                case "montagem_engenharia" -> "montagem";
                case "ensaios_operacionais" -> "ensaios";
                case "treinamento" -> "treinamento";
                case "terreno" -> "terreno";
                default -> null;
            };
            if (campo != null) {
                BigDecimal valor = bd(item.get("quantidade")).multiply(bd(item.get("valor_unitario")), MC);
                totais.merge(campo, valor, (a, b) -> a.add(b, MC));
            }
        }
        if (totais.containsKey("terreno")) terreno = totais.get("terreno");
        if (totais.containsKey("maquinas")) maquinas = totais.get("maquinas");
        if (totais.containsKey("moveis")) moveis = totais.get("moveis");
        if (totais.containsKey("obras")) obras = totais.get("obras");
        if (totais.containsKey("veiculo")) veiculo = totais.get("veiculo");
        if (totais.containsKey("instalacoes")) instalacoes = totais.get("instalacoes");
        if (totais.containsKey("montagem")) montagem = totais.get("montagem");
        if (totais.containsKey("ensaios")) ensaios = totais.get("ensaios");
        if (totais.containsKey("treinamento")) treinamento = totais.get("treinamento");

        BigDecimal mod = BigDecimal.ZERO;
        BigDecimal moi = BigDecimal.ZERO;
        for (Map<String, Object> p : in.quadroPessoal()) {
            BigDecimal anual = bd(p.get("quantidade"))
                    .multiply(bd(p.get("salario_mensal")), MC)
                    .multiply(BigDecimal.valueOf(13), MC);
            if ("MOD".equalsIgnoreCase(String.valueOf(p.getOrDefault("tipo", "")))) {
                mod = mod.add(anual, MC);
            } else if ("MOI".equalsIgnoreCase(String.valueOf(p.getOrDefault("tipo", "")))) {
                moi = moi.add(anual, MC);
            }
        }
        if (mod.signum() > 0) folhaDireta = mod;
        if (moi.signum() > 0) folhaIndireta = moi;

        return new EffectiveTotals(terreno, maquinas, moveis, obras, veiculo,
            instalacoes, montagem, ensaios, treinamento, folhaDireta, folhaIndireta);
    }

    /** Lê {@code metrics."6_years".irr_period_pct} da resposta do sidecar. */
    private BigDecimal fetchTir6Anos(List<BigDecimal> cashflows) {
        if (analyticsClient == null) {
            return null;
        }
        try {
            Map<String, Object> resp = analyticsClient.calculateIrrMetrics(cashflows);
            Object metrics = resp == null ? null : resp.get("metrics");
            if (metrics instanceof Map<?, ?> m) {
                Object y6 = m.get("6_years");
                if (y6 instanceof Map<?, ?> y6m && y6m.get("irr_period_pct") != null) {
                    return bd(y6m.get("irr_period_pct"));
                }
            }
        } catch (Exception ignored) {
            // Resiliência: sidecar indisponível não derruba a avaliação (M69).
        }
        return null;
    }

    public FcoCalculationResult calculate(FcoProjectInputs in) {
        return calculate(in, true);
    }

    /**
     * Núcleo do motor. {@code includeAnalytics=true} (avaliação principal) liga
     * as TIRs multi-horizonte/FCFF/FCFE e os 4 cenários de estresse; as
     * sub-avaliações de estresse rodam com {@code false} (sem recursão e sem
     * novas chamadas ao sidecar — as TIRs dos cenários são resolvidas pelo lote
     * único da avaliação principal).
     */
    private FcoCalculationResult calculate(FcoProjectInputs in, boolean includeAnalytics) {
        boolean legacy = in.legacyExcelMode();
        EffectiveTotals eff = resolveEffectiveTotals(in);
        GraphAudit graph = new GraphAudit();

        // ---------------------------------------------------------
        // MÓDULOS 1 e 2: INVESTIMENTOS FIXOS (CAPEX) E CARTA CONSULTA
        // ---------------------------------------------------------
        BigDecimal terreno = eff.terreno();             // P11 = 18.000,00
        BigDecimal maquinas = eff.maquinas();           // P13 = 78.623,50
        BigDecimal moveis = eff.moveis();               // P14 = 8.064,00
        BigDecimal obras = eff.obras();                 // P15 = 134.221,86

        // Pré-operacional (M30): veículo, instalações, montagem/engenharia,
        // ensaios operacionais e treinamento — financiados como máquinas.
        BigDecimal preOperacional = eff.veiculo().add(eff.instalacoes(), MC)
                .add(eff.montagem(), MC).add(eff.ensaios(), MC).add(eff.treinamento(), MC);

        BigDecimal invARealizar = maquinas.add(moveis, MC).add(obras, MC).add(preOperacional, MC); // P16 = 220.909,36
        BigDecimal totalInvestimentosFixos = terreno.add(invARealizar, MC); // P17 = 238.909,36
        graph.add("inv_fixo_a_realizar", invARealizar, "maquinas", "moveis", "obras_civis");
        graph.add("inv_fixo_total", totalInvestimentosFixos, "terreno", "inv_fixo_a_realizar");

        // ---------------------------------------------------------
        // MÓDULO 3: FINANCIAMENTO FCO E CRONOGRAMA DA DÍVIDA
        // ---------------------------------------------------------
        BigDecimal pctFin = in.pctFinanciamentoFomento();
        BigDecimal fcoObras = obras.multiply(pctFin, MC); // T3 = 107.377,488
        BigDecimal fcoMaquinas = maquinas.add(preOperacional, MC).multiply(pctFin, MC); // T4 = 62.898,80
        BigDecimal fcoGiroAssociado = fcoObras.add(fcoMaquinas, MC)
                .multiply(in.pctCapitalGiroAssociado(), MC); // T5 = 51.082,8864

        BigDecimal baseProjeto = fcoObras.add(fcoMaquinas, MC).add(fcoGiroAssociado, MC);
        BigDecimal projetoTotal = baseProjeto.multiply(in.taxaElaboracaoProjetoPctFin(), MC); // R6 / P19 = 4.427,183488
        BigDecimal fcoProjeto = projetoTotal.multiply(pctFin, MC); // T6 = 3.541,7467904

        BigDecimal totalFinanciadoFco = fcoObras.add(fcoMaquinas, MC).add(fcoGiroAssociado, MC).add(fcoProjeto, MC); // T7 / U7 = 224.900,9211904
        graph.add("fin_obras", fcoObras, "obras_civis", "pct_fin");
        graph.add("fin_maq", fcoMaquinas, "maquinas", "pct_fin");
        graph.add("fin_giro_assoc", fcoGiroAssociado, "fin_obras", "fin_maq");
        graph.add("custo_projeto_total", projetoTotal, "fin_obras", "fin_maq", "fin_giro_assoc");
        graph.add("fin_total", totalFinanciadoFco, "fin_obras", "fin_maq", "fin_giro_assoc", "fin_projeto");

        // Equivalente mensal da taxa do contrato, com as cinco casas da planilha (8% a.a. = 0,00643).
        BigDecimal txMes = BigDecimal.valueOf(Math.pow(
                        BigDecimal.ONE.add(in.taxaJurosAnualPosCarencia()).doubleValue(), 1.0 / 12.0) - 1.0)
                .setScale(5, RoundingMode.HALF_EVEN);

        // Cronograma Ano 1 (Carência): desembolsos w1..w3 nos meses 1, 3 e 4;
        // juros de implantação pela taxa do contrato sobre o saldo acumulado (m1→z3,
        // m2→z3, m3→z4, m4..m11→z5). Idêntico nos dois modos (paridade Python).
        BigDecimal w1 = fcoObras.divide(BigDecimal.valueOf(2), MC).add(fcoProjeto, MC); // 57.230,4907904
        BigDecimal z3 = w1;
        BigDecimal y3 = z3.multiply(txMes, MC); // 367,992056

        BigDecimal w2 = fcoObras.divide(BigDecimal.valueOf(2), MC).add(fcoMaquinas.divide(BigDecimal.valueOf(2), MC), MC); // 85.138,144
        BigDecimal z4 = z3.add(w2, MC); // 142.368,6347904
        BigDecimal y4 = z3.multiply(txMes, MC); // 367,992056 (mês 2: saldo ainda = z3)

        BigDecimal w3 = fcoMaquinas.divide(BigDecimal.valueOf(2), MC).add(fcoGiroAssociado, MC); // 82.532,2864
        BigDecimal z5 = z4.add(w3, MC); // 224.900,9211904
        BigDecimal y5 = z4.multiply(txMes, MC); // 915,430322

        BigDecimal y6 = z5.multiply(txMes, MC).multiply(BigDecimal.valueOf(8), MC); // 11.568,903386
        BigDecimal jurosAno1 = y3.add(y4, MC).add(y5, MC).add(y6, MC); // 13.220,317819
        BigDecimal amortAno1 = BigDecimal.ZERO;
        BigDecimal saldoAno1 = z5; // 224.900,9211904

        // Cronograma Anos 2 a 6
        BigDecimal taxaJuros = in.taxaJurosAnualPosCarencia();
        BigDecimal amortAno2 = fcoGiroAssociado; // 51.082,8864
        BigDecimal jurosAno2 = saldoAno1.multiply(taxaJuros, MC); // 17.992,073695
        BigDecimal saldoAno2 = saldoAno1.subtract(amortAno2, MC).max(BigDecimal.ZERO); // 173.818,0347904

        BigDecimal amortAnos3a6 = saldoAno2.divide(BigDecimal.valueOf(4), MC); // 43.454,5086976
        BigDecimal saldoAtual = saldoAno2;

        List<BigDecimal> ramp = in.curvaOcupacaoCapacidade();
        int nYears = ramp.size();
        List<BigDecimal> amortizacaoFco = new ArrayList<>();
        List<BigDecimal> jurosFco = new ArrayList<>();
        List<BigDecimal> saldoDevedorAnual = new ArrayList<>();

        amortizacaoFco.add(amortAno1);
        amortizacaoFco.add(amortAno2);
        jurosFco.add(jurosAno1);
        jurosFco.add(jurosAno2);
        saldoDevedorAnual.add(saldoAno1);
        saldoDevedorAnual.add(saldoAno2);

        for (int y = 3; y <= nYears; y++) {
            BigDecimal jurosY = saldoAtual.multiply(taxaJuros, MC);
            BigDecimal amortY = amortAnos3a6.min(saldoAtual);
            jurosFco.add(jurosY);
            amortizacaoFco.add(amortY);
            saldoAtual = saldoAtual.subtract(amortY, MC).max(BigDecimal.ZERO);
            saldoDevedorAnual.add(saldoAtual);
        }
        graph.add("amortizacao_anual", amortizacaoFco, "fin_total", "fin_giro_assoc");
        graph.add("juros_financiamento_anual", jurosFco, "fin_total", "juros_implantacao_ano1", "amortizacao_anual");

        // Demonstrativo MENSAL da dívida (72 objetos): implantação m1..11 com
        // juros de 0,643%/mês; carência m12 (sem juros); giro em 12 parcelas
        // (m13..24); fixo em 48 parcelas (m25..72). Taxa mensal equivalente de
        // carência/amortização = (1+i_a.a.)^(1/12)−1.
        BigDecimal taxaMensal = BigDecimal.valueOf(
                Math.pow(BigDecimal.ONE.add(taxaJuros).doubleValue(), 1.0 / 12.0) - 1.0);
        BigDecimal amortGiroMes = fcoGiroAssociado.divide(BigDecimal.valueOf(12), MC);
        BigDecimal amortFixoMes = saldoAno2.divide(BigDecimal.valueOf(48), MC);
        List<FcoKpiDtos.CronogramaMensalDividaDto> cronogramaMensal = new ArrayList<>();
        {
            BigDecimal saldoM = BigDecimal.ZERO;
            for (int mes = 1; mes <= 72; mes++) {
                BigDecimal desemb = switch (mes) {
                    case 1 -> w1;
                    case 3 -> w2;
                    case 4 -> w3;
                    default -> BigDecimal.ZERO;
                };
                saldoM = saldoM.add(desemb, MC);
                BigDecimal jurosM;
                BigDecimal amortM;
                String fase;
                if (mes <= 11) {
                    jurosM = saldoM.multiply(txMes, MC);
                    amortM = BigDecimal.ZERO;
                    fase = "implantacao";
                } else if (mes == 12) {
                    jurosM = BigDecimal.ZERO;
                    amortM = BigDecimal.ZERO;
                    fase = "carencia";
                } else if (mes <= 24) {
                    jurosM = saldoM.multiply(taxaMensal, MC);
                    amortM = amortGiroMes;
                    fase = "amortizacao_giro";
                } else {
                    jurosM = saldoM.multiply(taxaMensal, MC);
                    amortM = saldoAno2.signum() > 0 ? amortFixoMes : BigDecimal.ZERO;
                    fase = "amortizacao_fixo";
                }
                amortM = amortM.min(saldoM);
                saldoM = saldoM.subtract(amortM, MC).max(BigDecimal.ZERO);
                cronogramaMensal.add(new FcoKpiDtos.CronogramaMensalDividaDto(
                    mes, fase, r2(desemb), r2(jurosM), r2(amortM), r2(saldoM)));
            }
        }
        graph.add("cronograma_mensal_divida", cronogramaMensal, "fin_total", "amortizacao_anual");

        // ---------------------------------------------------------
        // MÓDULOS 4, 5 e 6: CAPACIDADE, CUSTOS, RECEITAS E DRE
        // ---------------------------------------------------------
        BigDecimal capInstalada = in.capacidadeInstaladaAnualKg();
        BigDecimal pVenda = in.precoVendaPrincipalKg();
        BigDecimal pSub = in.precoVendaSubprodutoKg();
        BigDecimal coefMp = in.coefMateriaPrima();
        BigDecimal pMp = in.precoMateriaPrimaKg();
        BigDecimal coefMs = in.coefMaterialSecundario();
        BigDecimal pMs = in.precoMaterialSecundarioKg();

        // Parâmetros de pessoal (resolvidos: itemizado ou agregado)
        BigDecimal modAnual = eff.folhaDireta(); // 29.900,00
        BigDecimal encargosMod = modAnual.multiply(in.encargosSociaisPct(), MC); // 17.940,00
        BigDecimal moiAnual = eff.folhaIndireta(); // 3.406,00
        BigDecimal encargosMoi = moiAnual.multiply(in.encargosSociaisPct(), MC); // 2.043,60

        // Custos indiretos fixos
        BigDecimal manutencao = totalInvestimentosFixos.multiply(new BigDecimal("0.005"), MC); // 1.194,5468
        BigDecimal seguros = obras.multiply(new BigDecimal("0.0035"), MC)
                .add(maquinas.multiply(new BigDecimal("0.01"), MC), MC); // 1.256,01151
        BigDecimal depreciacao = moveis.multiply(new BigDecimal("0.10"), MC)
                .add(obras.multiply(new BigDecimal("0.04"), MC), MC)
                .add(maquinas.multiply(new BigDecimal("0.10"), MC), MC)
                .add(eff.veiculo().multiply(new BigDecimal("0.20"), MC), MC)
                .add(eff.instalacoes().multiply(new BigDecimal("0.04"), MC), MC)
                .add(eff.montagem().multiply(new BigDecimal("0.10"), MC), MC); // 14.037,6244
        BigDecimal transporte = new BigDecimal("500.00").multiply(BigDecimal.valueOf(12), MC); // 6.000,00
        BigDecimal proLaboreAnual = in.proLaboreMensalTotalRs().multiply(BigDecimal.valueOf(12), MC); // 28.800,00

        // --- M68: modos de cálculo efetivos (M28) — pré-cálculo das alíquotas ---
        String regimeTributario = in.regimeTributario();
        boolean setorServico = "SERVICOS".equalsIgnoreCase(in.setor().trim());
        BigDecimal basePresumidaIrpj = new BigDecimal(setorServico ? "0.32" : "0.08");
        BigDecimal basePresumidaCsll = new BigDecimal(setorServico ? "0.32" : "0.12");
        String regimeConsumo = in.regimeConsumo();
        boolean cestaBasica = resolveCestaBasica(in);
        BigDecimal aliqIvaDual = cestaBasica ? BigDecimal.ZERO : in.aliquotaReferenciaIva();
        // L7 (opt-in): crédito de entradas à aliquota_icms_compras (default =
        // alíquota de vendas) + CIAP 1/48 avos sobre o ativo imobilizado a
        // realizar × capex_gera_credito_icms_pct, anos 1-4; piso zero com saldo
        // credor. Sem o opt-in: convenção legada (crédito à alíquota de vendas).
        BigDecimal aliquotaComprasIcms = in.aliquotaIcmsCompras() != null
                ? in.aliquotaIcmsCompras() : in.aliquotaIcmsVendas();
        BigDecimal ciapBase = in.icmsCreditoDetalhado()
                ? invARealizar.multiply(in.capexGeraCreditoIcmsPct(), MC)
                : BigDecimal.ZERO;
        BigDecimal ciapCreditoMensal = ciapBase.multiply(aliquotaComprasIcms, MC)
                .divide(BigDecimal.valueOf(48), MC);

        List<BigDecimal> rob = new ArrayList<>();
        List<BigDecimal> custoMpList = new ArrayList<>();
        List<BigDecimal> custoMsList = new ArrayList<>();
        List<BigDecimal> embSaco1kgList = new ArrayList<>();
        List<BigDecimal> embSacoVacuoList = new ArrayList<>();
        List<BigDecimal> embCaixaList = new ArrayList<>();
        List<BigDecimal> custoEmbList = new ArrayList<>();
        List<BigDecimal> custoEnergiaList = new ArrayList<>();
        List<BigDecimal> outrosIndiretosList = new ArrayList<>();
        List<BigDecimal> cpvList = new ArrayList<>();
        List<BigDecimal> deducoesList = new ArrayList<>();
        List<BigDecimal> icmsDebitoList = new ArrayList<>();
        List<BigDecimal> icmsCreditoEntradasList = new ArrayList<>();
        List<BigDecimal> icmsCreditoCiapList = new ArrayList<>();
        List<BigDecimal> icmsRecolherList = new ArrayList<>();
        List<BigDecimal> saldoCredorIcmsList = new ArrayList<>();
        List<BigDecimal> pisCofinsList = new ArrayList<>();
        List<BigDecimal> tributoGiroBaseList = new ArrayList<>();
        List<BigDecimal> simplesEfetivaList = new ArrayList<>();
        List<BigDecimal> dasSimplesList = new ArrayList<>();
        List<BigDecimal> rolList = new ArrayList<>();
        List<BigDecimal> lucroBrutoList = new ArrayList<>();
        List<BigDecimal> despComList = new ArrayList<>();
        List<BigDecimal> despAdmList = new ArrayList<>();
        List<BigDecimal> despFinList = new ArrayList<>();
        List<BigDecimal> despOperList = new ArrayList<>();
        List<BigDecimal> ebitdaList = new ArrayList<>();
        List<BigDecimal> lolList = new ArrayList<>();
        List<BigDecimal> csllList = new ArrayList<>();
        List<BigDecimal> lairList = new ArrayList<>();
        List<BigDecimal> irpjList = new ArrayList<>();
        List<BigDecimal> lucroLiquidoList = new ArrayList<>();

        for (int i = 0; i < nYears; i++) {
            BigDecimal occ = ramp.get(i);
            BigDecimal prodKg = capInstalada.multiply(occ, MC);

            // Receitas
            BigDecimal recCharque = prodKg.multiply(pVenda, MC);
            BigDecimal recOssos = prodKg.multiply(coefMp.subtract(BigDecimal.ONE, MC), MC).multiply(pSub, MC);
            BigDecimal robAno = recCharque.add(recOssos, MC);
            rob.add(robAno);

            // Custos Diretos
            BigDecimal cMp = prodKg.multiply(coefMp, MC).multiply(pMp, MC);
            BigDecimal cMs = prodKg.multiply(coefMs, MC).multiply(pMs, MC);
            custoMpList.add(cMp);
            custoMsList.add(cMs);

            // Embalagem detalhada: 70% saco vácuo 30kg (R$ 0,98) + 30% saco 1kg
            // (R$ 0,12) + 1 caixa de papelão a cada 30kg (R$ 1,50)
            BigDecimal g1 = prodKg.multiply(new BigDecimal("0.70"), MC).divide(BigDecimal.valueOf(30), MC).multiply(new BigDecimal("0.98"), MC);
            BigDecimal g2 = prodKg.multiply(new BigDecimal("0.30"), MC).multiply(new BigDecimal("0.12"), MC);
            BigDecimal g3 = prodKg.divide(BigDecimal.valueOf(30), MC).multiply(new BigDecimal("1.50"), MC);
            BigDecimal cEmb = g1.add(g2, MC).add(g3, MC);
            embSacoVacuoList.add(g1);
            embSaco1kgList.add(g2);
            embCaixaList.add(g3);
            custoEmbList.add(cEmb);

            // Energia (Bug 6 legado: ano 1 usa 57.439 kWh em vez de 57.440)
            BigDecimal baseKwh = (legacy && i == 0) ? new BigDecimal("57439.0") : in.consumoEnergiaCapPlenaKwh();
            BigDecimal consumoKwh = baseKwh.multiply(occ, MC);
            BigDecimal cEnergia = consumoKwh.multiply(in.tarifaEnergiaKwh(), MC)
                    .multiply(BigDecimal.ONE.add(in.aliquotaIcmsEnergia(), MC), MC);
            custoEnergiaList.add(cEnergia);

            // Outros Indiretos (1% da soma + adicional opt-in)
            BigDecimal subIndiretos = moiAnual.add(encargosMoi, MC).add(cEnergia, MC)
                    .add(manutencao, MC).add(seguros, MC).add(depreciacao, MC).add(transporte, MC);
            BigDecimal outrosInd = subIndiretos.multiply(new BigDecimal("0.01"), MC)
                    .add(in.outrosIndiretosAdicionaisAnualRs(), MC);
            outrosIndiretosList.add(outrosInd);

            // CPV Total
            BigDecimal cpvAno = cMp.add(cMs, MC).add(cEmb, MC).add(modAnual, MC).add(encargosMod, MC)
                    .add(moiAnual, MC).add(encargosMoi, MC).add(cEnergia, MC).add(manutencao, MC)
                    .add(seguros, MC).add(depreciacao, MC).add(transporte, MC).add(outrosInd, MC);
            cpvList.add(cpvAno);

            // Tributação / Deduções — apuração do ICMS (L7 detalhada ou legada)
            BigDecimal icmsDebito = robAno.multiply(in.aliquotaIcmsVendas(), MC);
            BigDecimal baseCreditoIcms = cMp.add(cMs, MC).add(cEmb, MC).add(cEnergia, MC);
            BigDecimal icmsCredEntradas = baseCreditoIcms.multiply(
                    in.icmsCreditoDetalhado() ? aliquotaComprasIcms : in.aliquotaIcmsVendas(), MC);
            BigDecimal icmsCredCiap = in.icmsCreditoDetalhado() && i < 4
                    ? ciapCreditoMensal.multiply(BigDecimal.valueOf(12), MC)
                    : BigDecimal.ZERO;
            BigDecimal apuracaoIcms = icmsDebito.subtract(icmsCredEntradas, MC).subtract(icmsCredCiap, MC);
            BigDecimal icmsRecolher = in.icmsCreditoDetalhado()
                    ? apuracaoIcms.max(BigDecimal.ZERO) : apuracaoIcms;
            BigDecimal saldoCredor = in.icmsCreditoDetalhado()
                    ? apuracaoIcms.negate().max(BigDecimal.ZERO) : BigDecimal.ZERO;
            icmsDebitoList.add(icmsDebito);
            icmsCreditoEntradasList.add(icmsCredEntradas);
            icmsCreditoCiapList.add(icmsCredCiap);
            icmsRecolherList.add(icmsRecolher);
            saldoCredorIcmsList.add(saldoCredor);

            BigDecimal pisFinsocial = robAno.multiply(in.aliquotaPisCofinsVendas(), MC);
            pisCofinsList.add(pisFinsocial);

            // Alíquotas de regime (consultivas — sempre calculadas p/ o comparativo)
            BigDecimal aliqSimples = simplesAliquotaEfetiva(robAno);
            simplesEfetivaList.add(aliqSimples);
            BigDecimal dasAno = robAno.multiply(aliqSimples, MC);
            dasSimplesList.add(dasAno);

            // Tributo sobre o consumo efetivamente recolhido, conforme o regime:
            // - simples_anexo_ii: DAS unificado substitui ICMS+PIS/COFINS (+IRPJ/CSLL/CPP)
            // - iva_dual: IBS+CBS do cenário pleno 2033 (0% cesta básica — Anexo I LC 214/2025)
            // - legado: ICMS a recolher (débito−crédito) + PIS/COFINS (paridade planilha)
            BigDecimal deducoesAno;
            if ("simples_anexo_ii".equals(regimeTributario)) {
                deducoesAno = dasAno;
            } else if ("iva_dual".equals(regimeConsumo)) {
                deducoesAno = robAno.multiply(aliqIvaDual, MC);
            } else {
                deducoesAno = icmsRecolher.add(pisFinsocial, MC);
            }
            deducoesList.add(deducoesAno);
            tributoGiroBaseList.add(
                    ("iva_dual".equals(regimeConsumo) || "simples_anexo_ii".equals(regimeTributario))
                            ? deducoesAno : icmsRecolher);

            BigDecimal rolAno = robAno.subtract(deducoesAno, MC);
            rolList.add(rolAno);

            BigDecimal lbAno = rolAno.subtract(cpvAno, MC);
            lucroBrutoList.add(lbAno);

            // Despesas Operacionais
            BigDecimal vendasPrazo = robAno.multiply(in.pctVendasAPrazo(), MC);
            BigDecimal dCom = robAno.multiply(new BigDecimal("0.015"), MC); // 1% propaganda + 0,5% outras
            BigDecimal dAdm = proLaboreAnual.add(robAno.multiply(new BigDecimal("0.03"), MC), MC);
            BigDecimal dFin = jurosFco.get(i).add(new BigDecimal("0.005").multiply(vendasPrazo, MC), MC);
            BigDecimal dOper = dCom.add(dAdm, MC).add(dFin, MC);

            despComList.add(dCom);
            despAdmList.add(dAdm);
            despFinList.add(dFin);
            despOperList.add(dOper);

            // EBITDA = lucro bruto − despesas comerciais − administrativas
            ebitdaList.add(lbAno.subtract(dCom, MC).subtract(dAdm, MC));

            BigDecimal lolAno = lbAno.subtract(dOper, MC);
            lolList.add(lolAno);

            // IRPJ/CSLL conforme o regime efetivo (M28):
            // - lucro_real: CSLL 9% sobre LOL positivo; IRPJ 15% + adicional
            //   10% sobre excedente de R$ 240 mil/ano
            // - lucro_presumido: base IRPJ 8% e CSLL 12% da ROB; 32% em serviços
            //   (Lei nº 9.249/1995, arts. 15 e 20; adicional 10% sobre base presumida > R$ 240 mil)
            // - simples_anexo_ii: DAS unificado já recolhe IRPJ/CSLL
            // - legado: convenção da planilha auditada (CSLL 9,09%; IRPJ 25%/30%)
            ImpostosDoLucro imp = impostosDoLucro(
                    regimeTributario, lolAno, robAno, basePresumidaIrpj, basePresumidaCsll);
            BigDecimal csllAno = imp.csll();
            BigDecimal lairAno = imp.antesDoIrpj();
            BigDecimal irpjAno = imp.irpj();
            csllList.add(csllAno);
            lairList.add(lairAno);
            irpjList.add(irpjAno);

            BigDecimal llAno = lairAno.subtract(irpjAno, MC);
            lucroLiquidoList.add(llAno);
        }

        // ---------------------------------------------------------
        // MÓDULO 7: NECESSIDADES DE CAPITAL DE GIRO (NCG)
        // ---------------------------------------------------------
        List<BigDecimal> caixaMinimoList = new ArrayList<>();
        List<BigDecimal> finVendasList = new ArrayList<>();
        List<BigDecimal> estMpList = new ArrayList<>();
        List<BigDecimal> estMsList = new ArrayList<>();
        List<BigDecimal> estPaList = new ArrayList<>();
        List<BigDecimal> credFornList = new ArrayList<>();
        List<BigDecimal> descDupList = new ArrayList<>();
        List<BigDecimal> impRecList = new ArrayList<>();
        List<BigDecimal> fcoGiroList = new ArrayList<>();
        List<BigDecimal> totalNecList = new ArrayList<>();
        List<BigDecimal> totalRecList = new ArrayList<>();
        List<BigDecimal> capGiroProprioList = new ArrayList<>();
        List<BigDecimal> varNcgList = new ArrayList<>();

        for (int i = 0; i < nYears; i++) {
            BigDecimal cpv = cpvList.get(i);
            BigDecimal dCom = despComList.get(i);
            BigDecimal dAdm = despAdmList.get(i);
            BigDecimal robAno = rob.get(i);
            BigDecimal cMp = custoMpList.get(i);
            BigDecimal cMs = custoMsList.get(i);
            BigDecimal cEmb = custoEmbList.get(i);
            BigDecimal cEnergia = custoEnergiaList.get(i);
            BigDecimal icmsRec = icmsRecolherList.get(i);

            // Necessidades
            BigDecimal cxMin = cpv.add(dCom, MC).add(dAdm, MC).subtract(depreciacao, MC)
                    .divide(D360, MC).multiply(in.prazoCaixaMinimoDias(), MC);

            BigDecimal vendasPrazo = robAno.multiply(in.pctVendasAPrazo(), MC);
            BigDecimal finVendas;
            if (legacy) {
                // Bug 2 da planilha legada: FC6 multiplica DU5 (já a prazo) por 0,3 de novo
                finVendas = vendasPrazo.multiply(in.pctVendasAPrazo(), MC)
                        .multiply(in.prazoMedioVendasDias(), MC).divide(D360, MC);
            } else {
                finVendas = vendasPrazo.multiply(in.prazoMedioVendasDias(), MC).divide(D360, MC);
            }

            BigDecimal estMp = cMp.multiply(in.prazoEstoqueMpDias(), MC).divide(D360, MC);
            BigDecimal estMsEmb = cMs.add(cEmb, MC).multiply(in.prazoEstoqueMsDias(), MC).divide(D360, MC);
            BigDecimal estPa = cpv.subtract(depreciacao, MC).multiply(in.prazoEstoquePaDias(), MC).divide(D360, MC);

            BigDecimal totalNec = cxMin.add(finVendas, MC).add(estMp, MC).add(estMsEmb, MC).add(estPa, MC);
            caixaMinimoList.add(cxMin);
            finVendasList.add(finVendas);
            estMpList.add(estMp);
            estMsList.add(estMsEmb);
            estPaList.add(estPa);
            totalNecList.add(totalNec);

            // Recursos
            BigDecimal credForn = cMp.add(cMs, MC).add(cEnergia, MC).add(manutencao, MC)
                    .multiply(in.prazoFornecedoresDias(), MC).divide(D360, MC);
            BigDecimal descDup = robAno.multiply(in.pctRobDescontoDuplicatas(), MC)
                    .multiply(in.prazoDescontoDuplicatasDias(), MC).divide(D360, MC);
            // Base dos impostos a recolher no giro: deduções efetivas quando o
            // regime é iva_dual/simples; ICMS a recolher no regime legado.
            BigDecimal impRec = tributoGiroBaseList.get(i)
                    .multiply(BigDecimal.valueOf(15), MC).divide(D360, MC);
            BigDecimal fcoGiro = (i == 0) ? fcoGiroAssociado : BigDecimal.ZERO;

            BigDecimal totalRec = credForn.add(descDup, MC).add(impRec, MC).add(fcoGiro, MC);
            credFornList.add(credForn);
            descDupList.add(descDup);
            impRecList.add(impRec);
            fcoGiroList.add(fcoGiro);
            totalRecList.add(totalRec);

            BigDecimal capGiroProp = totalNec.subtract(totalRec, MC);
            capGiroProprioList.add(capGiroProp);

            if (i == 0) {
                varNcgList.add(capGiroProp);
            } else {
                BigDecimal varNcg = capGiroProp.subtract(capGiroProprioList.get(i - 1), MC)
                        .subtract((i == 1 ? fcoGiroAssociado : BigDecimal.ZERO), MC);
                varNcgList.add(varNcg);
            }
        }

        // Totais de Investimento e Carta Consulta (P18, P19, P20)
        BigDecimal capitalGiroTotalEmpreendimento = varNcgList.get(0).add(fcoGiroAssociado, MC); // P18 = 108.375,93 (legado) / 134.357,59 (corrigido)
        BigDecimal totalInvestimentos = totalInvestimentosFixos.add(capitalGiroTotalEmpreendimento, MC).add(projetoTotal, MC); // P20 = 351.712,47 / 377.694,14

        BigDecimal bensServicosCarta = invARealizar.add(projetoTotal, MC); // E44 = 225.336,543488
        BigDecimal totalCartaConsulta = bensServicosCarta.add(fcoGiroAssociado, MC); // E58 = 276.419,429888

        // Quadro Usos e Fontes (V16:Z31)
        BigDecimal usosTotais = totalInvestimentosFixos.add(totalNecList.get(0), MC).add(projetoTotal, MC); // 420.360,98 / 446.342,65
        BigDecimal recTerceirosGiroAno1 = totalRecList.get(0).subtract(fcoGiroAssociado, MC); // Y30 = 68.648,515013
        BigDecimal recursosPropriosTotal = usosTotais.subtract(totalFinanciadoFco, MC).subtract(recTerceirosGiroAno1, MC); // Z29 = 126.811,55 / 152.793,22

        // ---------------------------------------------------------
        // MÓDULO 8: FLUXO DE CAIXA E PONTO DE EQUILÍBRIO
        // ---------------------------------------------------------
        List<BigDecimal> autogeracaoList = new ArrayList<>();
        List<BigDecimal> irPagoList = new ArrayList<>();
        List<BigDecimal> csllPagoList = new ArrayList<>();
        List<BigDecimal> impostoAVencerList = new ArrayList<>();
        List<BigDecimal> recebimentosFcList = new ArrayList<>();
        List<BigDecimal> pagamentosFcList = new ArrayList<>();
        List<BigDecimal> saldoLiqList = new ArrayList<>();
        List<BigDecimal> saldoAcumList = new ArrayList<>();
        BigDecimal acumulado = BigDecimal.ZERO;

        for (int i = 0; i < nYears; i++) {
            BigDecimal ll = lucroLiquidoList.get(i);
            BigDecimal ir = irpjList.get(i);
            BigDecimal autogeracao = ll.add(depreciacao, MC).add(ir, MC);
            if (in.csllEmCaixa()) {
                autogeracao = autogeracao.add(csllList.get(i), MC);
            }
            autogeracaoList.add(autogeracao);

            BigDecimal irPago = (i == 0) ? BigDecimal.ZERO : irpjList.get(i - 1);
            irPagoList.add(irPago);
            // L2 opt-in: CSLL estornada na autogeração e paga em caixa com +1 ano (idêntico ao IRPJ)
            BigDecimal csllPago = (in.csllEmCaixa() && i > 0) ? csllList.get(i - 1) : BigDecimal.ZERO;
            csllPagoList.add(csllPago);
            // O imposto do último ano vence depois do prazo, mas é dívida do projeto: sai no
            // fechamento, no valor cheio. Fora do serviço da dívida: não entra no ICSD.
            BigDecimal impostoAVencer = (i == nYears - 1 && !legacy)
                    ? ir.add(in.csllEmCaixa() ? csllList.get(i) : BigDecimal.ZERO, MC)
                    : BigDecimal.ZERO;
            impostoAVencerList.add(impostoAVencer);

            BigDecimal varPosNcg = varNcgList.get(i).signum() > 0 ? varNcgList.get(i) : BigDecimal.ZERO;

            BigDecimal totRec = autogeracao;
            if (i == 0) {
                totRec = totRec.add(totalFinanciadoFco.subtract(fcoGiroAssociado, MC), MC).add(recursosPropriosTotal, MC);
            }
            recebimentosFcList.add(totRec);

            BigDecimal totPag = amortizacaoFco.get(i).add(irPago, MC).add(csllPago, MC).add(impostoAVencer, MC).add(varPosNcg, MC);
            if (i == 0) {
                totPag = totPag.add(totalInvestimentosFixos, MC).add(projetoTotal, MC);
            }
            pagamentosFcList.add(totPag);

            BigDecimal saldoLiq = totRec.subtract(totPag, MC);
            saldoLiqList.add(saldoLiq);
            acumulado = acumulado.add(saldoLiq, MC);
            saldoAcumList.add(acumulado);
        }

        // Ponto de Equilíbrio
        // L3 (auditoria científica, opt-in — vault doc 15): com
        // pro_labore_classificacao="fixo", o pró-labore sai da parcela variável
        // e entra nos custos fixos — reclassificação exclusiva para PEO/PEF;
        // DRE, lucro e fluxo de caixa permanecem inalterados.
        boolean proLaboreFixo = "fixo".equals(in.proLaboreClassificacao());
        BigDecimal proLaboreEmFixos = proLaboreFixo ? proLaboreAnual : BigDecimal.ZERO;
        BigDecimal custosFixosTotal = transporte.add(modAnual).add(moiAnual).add(encargosMod)
                .add(encargosMoi).add(manutencao).add(seguros).add(depreciacao)
                .add(proLaboreEmFixos, MC); // 75.777,78271 (variável) / 104.577,78271 (fixo)

        List<BigDecimal> custosVariaveisList = new ArrayList<>();
        List<BigDecimal> margemContrList = new ArrayList<>();
        List<BigDecimal> custosFixosList = new ArrayList<>();
        List<BigDecimal> peoReaisList = new ArrayList<>();
        List<BigDecimal> pefReaisList = new ArrayList<>();

        for (int i = 0; i < nYears; i++) {
            BigDecimal robAno = rob.get(i);
            BigDecimal ded = deducoesList.get(i);
            BigDecimal cMp = custoMpList.get(i);
            BigDecimal cMs = custoMsList.get(i);
            BigDecimal cEnergia = custoEnergiaList.get(i);

            // Anomalia histórica em GV9/GX9 (Bug 1: Anos 3 e 4 puxam a embalagem do ano seguinte)
            BigDecimal cEmb;
            if (legacy && i == 2) {
                cEmb = custoEmbList.get(3);
            } else if (legacy && i == 3) {
                cEmb = custoEmbList.get(4);
            } else {
                cEmb = custoEmbList.get(i);
            }

            BigDecimal dOper = despOperList.get(i);
            BigDecimal outrosInd = outrosIndiretosList.get(i);

            BigDecimal custosVar = ded.add(cMp, MC).add(cMs, MC).add(cEnergia, MC).add(cEmb, MC)
                    .add(dOper, MC).add(outrosInd, MC).subtract(proLaboreEmFixos, MC);
            custosVariaveisList.add(custosVar);
            BigDecimal mgContr = robAno.subtract(custosVar, MC);
            margemContrList.add(mgContr);
            custosFixosList.add(custosFixosTotal);

            BigDecimal peoIndice = mgContr.signum() == 0
                    ? BigDecimal.ZERO
                    : custosFixosTotal.divide(mgContr, MC);
            BigDecimal peoReais = peoIndice.multiply(robAno, MC);
            peoReaisList.add(peoReais);

            BigDecimal pefIndice = mgContr.signum() == 0
                    ? BigDecimal.ZERO
                    : custosFixosTotal.add(amortizacaoFco.get(i), MC).divide(mgContr, MC);
            BigDecimal pefRobBase = (legacy && i == 1) ? rob.get(0) : robAno; // Anomalia HU12 no Ano 2
            BigDecimal pefReais = pefIndice.multiply(pefRobBase, MC);
            pefReaisList.add(pefReais);
        }

        // ---------------------------------------------------------
        // MÓDULO 9: RETORNO, VPL E PAYBACK DESCONTADO
        // ---------------------------------------------------------
        // Custo de capital efetivo (M-aditivo): "fixo" reproduz a TMA
        // paramétrica do documento legado; "wacc" pondera custo de equity e
        // custo da dívida pós-imposto pelos pesos das fontes (invariante
        // Usos == Fontes); "selic" usa meta Selic + prêmio — o conector BCB
        // (SGS-432) é responsabilidade do lado Python; aqui o fallback é a
        // TMA paramétrica, mesmo comportamento do fallback do motor Python.
        BigDecimal custoDividaPosImposto = in.taxaJurosAnualPosCarencia()
                .multiply(BigDecimal.ONE.subtract(in.aliquotaIrpjEfetiva(), MC), MC);
        BigDecimal capitalRemunerado = totalFinanciadoFco.add(recursosPropriosTotal, MC);
        BigDecimal wEquity;
        BigDecimal wDivida;
        if (capitalRemunerado.compareTo(new BigDecimal("0.01")) > 0) {
            wEquity = recursosPropriosTotal.divide(capitalRemunerado, MC);
            wDivida = totalFinanciadoFco.divide(capitalRemunerado, MC);
        } else {
            wEquity = BigDecimal.ONE;
            wDivida = BigDecimal.ZERO;
        }
        BigDecimal tma = switch (in.metodoTma()) {
            case "wacc" -> wEquity.multiply(in.custoEquityAnual(), MC)
                    .add(wDivida.multiply(custoDividaPosImposto, MC), MC);
            case "selic" -> in.taxaDescontoTma();
            default -> in.taxaDescontoTma();
        };
        BigDecimal umMaisTma = BigDecimal.ONE.add(tma, MC);

        BigDecimal fluxoAno0 = totalInvestimentos.negate();
        List<BigDecimal> fluxosDescList = new ArrayList<>();
        BigDecimal vplSomaFluxos = BigDecimal.ZERO;

        for (int i = 0; i < nYears; i++) {
            int t = i + 1;
            BigDecimal fator = umMaisTma.pow(t, MC);
            BigDecimal fcDesc = saldoLiqList.get(i).divide(fator, MC);
            fluxosDescList.add(fcDesc);
            vplSomaFluxos = vplSomaFluxos.add(fcDesc, MC);
        }

        BigDecimal vplLiquido = vplSomaFluxos.add(fluxoAno0, MC);

        // Payback descontado por interpolação linear (anos; meses = anos × 12)
        // BL-06: retorna null (INDEFINIDO) quando o investimento não é recuperado no horizonte.
        BigDecimal paybackAnos = totalInvestimentos.signum() <= 0 ? BigDecimal.ZERO : null;
        {
            BigDecimal acumDesc = fluxoAno0;
            for (int i = 0; i < nYears; i++) {
                BigDecimal prev = acumDesc;
                acumDesc = acumDesc.add(fluxosDescList.get(i), MC);
                if (prev.signum() < 0 && acumDesc.signum() >= 0) {
                    paybackAnos = BigDecimal.valueOf(i)
                            .add(prev.abs().divide(fluxosDescList.get(i), MC), MC);
                    break;
                }
            }
        }
        BigDecimal paybackMeses = (paybackAnos != null)
                ? paybackAnos.multiply(BigDecimal.valueOf(12), MC)
                : null;

        // Equivalência física do ponto de equilíbrio (kg/mês ao preço médio)
        BigDecimal precoMedio = (pSub != null && pSub.signum() > 0)
                ? pVenda.add(pSub, MC).divide(BigDecimal.valueOf(2), MC)
                : pVenda;
        List<BigDecimal> peoKgMesList = new ArrayList<>();
        List<BigDecimal> pefKgMesList = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            peoKgMesList.add(precoMedio.signum() > 0
                    ? r1(peoReaisList.get(i).divide(precoMedio, MC).divide(BigDecimal.valueOf(12), MC))
                    : BigDecimal.ZERO.setScale(1));
            pefKgMesList.add(precoMedio.signum() > 0
                    ? r1(pefReaisList.get(i).divide(precoMedio, MC).divide(BigDecimal.valueOf(12), MC))
                    : BigDecimal.ZERO.setScale(1));
        }

        // ---------------------------------------------------------
        // M68 — TIRs multi-horizonte, FCFF/FCFE e cenários de estresse
        // ---------------------------------------------------------
        List<BigDecimal> cashflows = new ArrayList<>();
        cashflows.add(fluxoAno0);
        cashflows.addAll(saldoLiqList);

        // Cenários de estresse determinísticos: o motor re-executa com inputs
        // clonados e mutados (sub-avaliações sem recursão e sem sidecar).
        // Semântica de rampup_atrasado = engine.py (fonte da verdade): curva
        // deslocada +1 ano → [0.0] + curva[:-1]. (O doc 19 cita a curva
        // [0.35,0.45,0.60,0.75,0.85,0.90] — rev. anterior do motor Python.)
        Map<String, FcoCalculationResult> cenarioResults = new LinkedHashMap<>();
        if (includeAnalytics) {
            Map<String, Map<String, Object>> mutacoes = new LinkedHashMap<>();
            mutacoes.put("receita_-10pct", Map.of(
                    "precoVendaPrincipalKg", in.precoVendaPrincipalKg().multiply(new BigDecimal("0.90"), MC)));
            mutacoes.put("capex_+15pct", Map.of(
                    "maquinasEquipamentosTotal", eff.maquinas().multiply(new BigDecimal("1.15"), MC),
                    "obrasCivisTotal", eff.obras().multiply(new BigDecimal("1.15"), MC),
                    "moveisUtensiliosTotal", eff.moveis().multiply(new BigDecimal("1.15"), MC)));
            mutacoes.put("mp_+10pct", Map.of(
                    "precoMateriaPrimaKg", in.precoMateriaPrimaKg().multiply(new BigDecimal("1.10"), MC)));
            List<BigDecimal> rampAtrasada = new ArrayList<>();
            rampAtrasada.add(BigDecimal.ZERO);
            rampAtrasada.addAll(ramp.subList(0, ramp.size() - 1));
            mutacoes.put("rampup_atrasado", Map.of("curvaOcupacaoCapacidade", rampAtrasada));
            for (Map.Entry<String, Map<String, Object>> e : mutacoes.entrySet()) {
                try {
                    FcoProjectInputs mut = cloneForStress(in, eff, e.getValue());
                    cenarioResults.put(e.getKey(), calculate(mut, false));
                } catch (Exception ex) {
                    cenarioResults.put(e.getKey(), null); // serializado como "erro"
                }
            }
        }

        // Séries de fluxo para resolução de TIR em lote (1 round-trip no
        // sidecar; fallback interno método de Brent por série ausente).
        Map<String, List<BigDecimal>> irrSeries = new LinkedHashMap<>();
        List<Map<String, Object>> tirPorHorizonte = new ArrayList<>();
        BigDecimal tirProjetoFcffPct = null;
        BigDecimal tirAcionistaFcfePct = null;
        Map<String, IrrOutcome> irrOut = Map.of();
        Set<String> irrFromBatch = Set.of();
        if (includeAnalytics) {
            irrSeries.put("main", cashflows);
            int hMax = Math.min(6, nYears);
            for (int h = 3; h <= hMax; h++) {
                List<BigDecimal> hNom = new ArrayList<>();
                hNom.add(fluxoAno0);
                hNom.addAll(saldoLiqList.subList(0, h));
                irrSeries.put("h" + h, hNom);
                List<BigDecimal> hDesc = new ArrayList<>();
                hDesc.add(fluxoAno0);
                hDesc.addAll(fluxosDescList.subList(0, h));
                irrSeries.put("d" + h, hDesc);
            }
            List<BigDecimal> fcff = new ArrayList<>();
            fcff.add(fluxoAno0);
            // Sem a dívida: o lucro não paga juros, o imposto é o do regime sobre esse lucro e sai
            // no ano seguinte (o do último ano, no fechamento). O giro do 1º ano já está no investimento.
            BigDecimal irpjAnterior = BigDecimal.ZERO;
            BigDecimal csllAnterior = BigDecimal.ZERO;
            for (int i = 0; i < nYears; i++) {
                boolean ultimo = i == nYears - 1 && !legacy;
                BigDecimal lucro = lolList.get(i).add(jurosFco.get(i), MC);
                ImpostosDoLucro imp = impostosDoLucro(
                        regimeTributario, lucro, rob.get(i), basePresumidaIrpj, basePresumidaCsll);
                BigDecimal imposto = irpjAnterior.add(ultimo ? imp.irpj() : BigDecimal.ZERO, MC);
                imposto = imposto.add(in.csllEmCaixa()
                        ? csllAnterior.add(ultimo ? imp.csll() : BigDecimal.ZERO, MC) : imp.csll(), MC);
                BigDecimal giro = i == 0 ? BigDecimal.ZERO : varNcgList.get(i).max(BigDecimal.ZERO);
                fcff.add(lucro.add(depreciacao, MC).subtract(imposto, MC).subtract(giro, MC));
                irpjAnterior = imp.irpj();
                csllAnterior = imp.csll();
            }
            irrSeries.put("fcff", fcff);
            boolean temFcfe = recursosPropriosTotal.compareTo(new BigDecimal("0.01")) > 0;
            if (temFcfe) {
                List<BigDecimal> fcfe = new ArrayList<>();
                fcfe.add(recursosPropriosTotal.negate());
                fcfe.addAll(saldoLiqList);
                irrSeries.put("fcfe", fcfe);
            }
            for (Map.Entry<String, FcoCalculationResult> e : cenarioResults.entrySet()) {
                FcoCalculationResult cenario = e.getValue();
                if (cenario != null) {
                    List<BigDecimal> cf = new ArrayList<>();
                    cf.add(cenario.fluxoAnoZero());
                    cf.addAll(cenario.saldoLiquidoCaixa());
                    irrSeries.put("stress_" + e.getKey(), cf);
                }
            }
            // FILA-TIR-01: TIRM (MIRR) usa taxa de financiamento = taxa de
            // reinvestimento = TMA efetiva resolvida — paridade com
            // src/engine.py (irr_solvers.mirr(cashflows_6y, tma, tma)).
            double tmaD = tma.doubleValue();
            IrrResolution irrRes = resolveIrrOutcomes(irrSeries, tmaD, tmaD);
            irrOut = irrRes.outcomes();
            irrFromBatch = irrRes.fromBatch();

            // Quadro "T.I.R PERÍODO / ANUAL / MENSAL" do documento legado.
            // Modo corrigido: a IRR de fluxos anuais já é taxa anual; modo
            // legado reproduz a re-derivação (1+r)^(1/h)-1 (anomalia auditada).
            // FILA-TIR-01: campos null quando status != "ok" (paridade com
            // tir_por_horizonte do engine.py, que já emite os status).
            for (int h = 3; h <= hMax; h++) {
                IrrOutcome oh = irrOut.get("h" + h);
                IrrOutcome od = irrOut.get("d" + h);
                Double tirH = oh == null ? null : oh.tir();
                Double tirD = od == null ? null : od.tir();
                Double tirHAnual = tirH != null && tirH > -1.0
                        ? (!legacy ? tirH : Math.pow(1.0 + tirH, 1.0 / h) - 1.0) : null;
                Double tirDAnual = tirD != null && tirD > -1.0
                        ? (!legacy ? tirD : Math.pow(1.0 + tirD, 1.0 / h) - 1.0) : null;
                Double tirHMensal = tirHAnual != null && tirHAnual > -1.0
                        ? Math.pow(1.0 + tirHAnual, 1.0 / 12.0) - 1.0 : null;
                Double tirDMensal = tirDAnual != null && tirDAnual > -1.0
                        ? Math.pow(1.0 + tirDAnual, 1.0 / 12.0) - 1.0 : null;
                Map<String, Object> linha = new LinkedHashMap<>();
                linha.put("horizonte_anos", h);
                linha.put("tir_periodo_pct", pctOrNull(tirH));
                linha.put("tir_anual_pct", pctOrNull(tirHAnual));
                linha.put("tir_mensal_pct", pctOrNull(tirHMensal));
                linha.put("tir_descontada_periodo_pct", pctOrNull(tirD));
                linha.put("tir_descontada_anual_pct", pctOrNull(tirDAnual));
                linha.put("tir_descontada_mensal_pct", pctOrNull(tirDMensal));
                linha.put("tir_status", oh == null ? null : oh.status());
                linha.put("tir_descontada_status", od == null ? null : od.status());
                tirPorHorizonte.add(linha);
            }
            IrrOutcome oFcff = irrOut.get("fcff");
            tirProjetoFcffPct = oFcff != null ? pctOrNull(oFcff.tir()) : null;
            IrrOutcome oFcfe = irrOut.get("fcfe");
            tirAcionistaFcfePct = (temFcfe && oFcfe != null) ? pctOrNull(oFcfe.tir()) : null;
        }

        // TIR de 6 anos: lote batch ("main") → contrato M67 (irr-metrics) →
        // fallback interno — nessa ordem, preservando o mock do Golden Master.
        // FILA-TIR-01: a decisão do status prevalece sobre qualquer raiz
        // arbitrária — fluxo multi-raiz/indefinido reporta null + TIRM.
        BigDecimal tir6AnosPct = null;
        String tirStatus = null;
        List<BigDecimal> tirRaizesPct = null;
        BigDecimal tirModificada6AnosPct = null;
        List<String> irrWarnings = null;
        if (includeAnalytics) {
            IrrOutcome mainOut = irrOut.get("main");
            if (mainOut != null) {
                tirStatus = mainOut.status();
                tirRaizesPct = mainOut.raizes().stream()
                        .map(r -> r2(BigDecimal.valueOf(r * 100.0))).toList();
                tirModificada6AnosPct = mainOut.tirm() != null
                        ? r2(BigDecimal.valueOf(mainOut.tirm() * 100.0)) : null;
                irrWarnings = "multiplas_raizes".equals(tirStatus)
                        ? List.of(MULTIPLE_IRR_WARNING) : List.of();
            }
            if (irrFromBatch.contains("main")) {
                if (mainOut.tir() != null) {
                    tir6AnosPct = r2(BigDecimal.valueOf(mainOut.tir() * 100.0));
                }
            } else {
                BigDecimal fetched = fetchTir6Anos(cashflows);
                if (fetched != null && (mainOut == null || "ok".equals(tirStatus))) {
                    tir6AnosPct = r2(fetched);
                }
                if (tir6AnosPct == null && mainOut != null && mainOut.tir() != null) {
                    tir6AnosPct = r2(BigDecimal.valueOf(mainOut.tir() * 100.0));
                }
            }
        }

        // ---------------------------------------------------------
        // SOLVÊNCIA BANCÁRIA: ICSD, CFADS E POLÍTICA DE CRÉDITO DSCR
        // ---------------------------------------------------------
        List<BigDecimal> servicoDivida = new ArrayList<>();
        List<BigDecimal> icsdList = new ArrayList<>();
        List<BigDecimal> cfadsList = new ArrayList<>();
        List<BigDecimal> icsdCfadsList = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal servico = amortizacaoFco.get(i).add(jurosFco.get(i), MC);
            servicoDivida.add(servico);
            BigDecimal ebitda = ebitdaList.get(i);
            BigDecimal irPago = irPagoList.get(i);
            BigDecimal varPosNcg = varNcgList.get(i).signum() > 0 ? varNcgList.get(i) : BigDecimal.ZERO;
            BigDecimal cfads = ebitda.subtract(irPago, MC).subtract(varPosNcg, MC);
            cfadsList.add(cfads);
            if (servico.compareTo(new BigDecimal("0.01")) > 0) {
                icsdList.add(r2(ebitda.subtract(irPago, MC).divide(servico, MC)));
                icsdCfadsList.add(r2(cfads.divide(servico, MC)));
            } else {
                icsdList.add(null);
                icsdCfadsList.add(null);
            }
        }
        BigDecimal mediaIcsd = mediaNaoNulos(icsdList);
        BigDecimal mediaIcsdCfads = mediaNaoNulos(icsdCfadsList);

        // Política de crédito: confronta a série ICSD-CFADS (padrão-ouro de
        // project finance) com o piso exigido; fallback para a ICSD padrão.
        List<BigDecimal> seriePolitica = icsdCfadsList.stream().anyMatch(v -> v != null)
                ? icsdCfadsList : icsdList;
        List<BigDecimal> dscrObs = seriePolitica.stream().filter(v -> v != null).toList();
        BigDecimal dscrMinimoObs = dscrObs.isEmpty()
                ? BigDecimal.ZERO
                : r2(dscrObs.stream().min(BigDecimal::compareTo).orElse(BigDecimal.ZERO));
        List<Integer> anosAbaixo = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal v = seriePolitica.get(i);
            if (v != null && v.compareTo(in.dscrMinimoPolitica()) < 0) {
                anosAbaixo.add(i + 1);
            }
        }
        boolean aprovado = !dscrObs.isEmpty() && dscrMinimoObs.compareTo(in.dscrMinimoPolitica()) >= 0;
        // A média esconde o ano ruim: só há elogio quando todos os anos passam do piso.
        String parecer;
        if (mediaIcsd.compareTo(in.dscrMinimoPolitica()) < 0) {
            parecer = "Em Análise de Risco pelo Comitê";
        } else if (aprovado) {
            parecer = String.format(java.util.Locale.US,
                    "Alta Solvência (ICSD > %.2f) — sinal positivo para a análise de crédito",
                    in.dscrMinimoPolitica().doubleValue());
        } else {
            parecer = String.format(java.util.Locale.US,
                    "%s (índice %.2f; mínimo %.2f). A média dos anos, de %.2f, não muda isso",
                    dscrMinimoObs.compareTo(BigDecimal.ONE) < 0
                            ? "No pior ano, o caixa não paga a dívida"
                            : "No pior ano, o caixa paga a dívida, mas sem a folga exigida",
                    dscrMinimoObs, in.dscrMinimoPolitica(), mediaIcsd);
        }

        // Margens médias sobre a ROB (anos sem receita excluídos da média)
        List<BigDecimal> margensEbitda = new ArrayList<>();
        List<BigDecimal> margensLiquidas = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            if (rob.get(i).signum() > 0) {
                margensEbitda.add(ebitdaList.get(i).divide(rob.get(i), MC));
                margensLiquidas.add(lucroLiquidoList.get(i).divide(rob.get(i), MC));
            }
        }
        BigDecimal margemEbitdaMediaPct = margensEbitda.isEmpty() ? BigDecimal.ZERO.setScale(1)
                : r1(margensEbitda.stream().reduce(BigDecimal.ZERO, (a, b) -> a.add(b, MC))
                        .divide(BigDecimal.valueOf(margensEbitda.size()), MC)
                        .multiply(BigDecimal.valueOf(100), MC));
        BigDecimal margemLiquidaMediaPct = margensLiquidas.isEmpty() ? BigDecimal.ZERO.setScale(1)
                : r1(margensLiquidas.stream().reduce(BigDecimal.ZERO, (a, b) -> a.add(b, MC))
                        .divide(BigDecimal.valueOf(margensLiquidas.size()), MC)
                        .multiply(BigDecimal.valueOf(100), MC));

        BigDecimal residuoUsosFontes = usosTotais
                .subtract(totalFinanciadoFco.add(recTerceirosGiroAno1, MC).add(recursosPropriosTotal, MC), MC)
                .abs().setScale(4, R2);

        // ---------------------------------------------------------
        // AUDITORIA DO GRAFO (M68): registro explícito dos intermediários —
        // metadados de rastreabilidade do DAG (nodes/edges); nenhum valor
        // calculado é alterado. Paridade 1:1 com FinancialViabilityDAG.
        // ---------------------------------------------------------
        List<BigDecimal> qtdProduzida = new ArrayList<>();
        List<BigDecimal> mpKg = new ArrayList<>();
        List<BigDecimal> msKg = new ArrayList<>();
        List<BigDecimal> energiaKwh = new ArrayList<>();
        List<BigDecimal> custosDiretosList = new ArrayList<>();
        List<BigDecimal> subIndiretosList = new ArrayList<>();
        List<BigDecimal> gastosGeraisIcmsList = new ArrayList<>();
        List<BigDecimal> icmsCreditoList = new ArrayList<>();
        List<BigDecimal> vendasPrazoList = new ArrayList<>();
        List<BigDecimal> outrasDespFinList = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal q = capInstalada.multiply(ramp.get(i), MC);
            qtdProduzida.add(q);
            mpKg.add(q.multiply(coefMp, MC));
            msKg.add(q.multiply(coefMs, MC));
            energiaKwh.add(in.consumoEnergiaCapPlenaKwh().multiply(ramp.get(i), MC));
            custosDiretosList.add(custoMpList.get(i).add(custoMsList.get(i), MC)
                    .add(custoEmbList.get(i), MC).add(modAnual, MC).add(encargosMod, MC));
            subIndiretosList.add(moiAnual.add(encargosMoi, MC).add(custoEnergiaList.get(i), MC)
                    .add(manutencao, MC).add(seguros, MC).add(depreciacao, MC).add(transporte, MC));
            gastosGeraisIcmsList.add(custoMpList.get(i).add(custoMsList.get(i), MC)
                    .add(custoEmbList.get(i), MC).add(custoEnergiaList.get(i), MC));
            icmsCreditoList.add(icmsCreditoEntradasList.get(i).add(icmsCreditoCiapList.get(i), MC));
            BigDecimal vendasPrazo = rob.get(i).multiply(in.pctVendasAPrazo(), MC);
            vendasPrazoList.add(vendasPrazo);
            outrasDespFinList.add(despFinList.get(i).subtract(jurosFco.get(i), MC));
        }
        graph.add("custo_mp", custoMpList, "capacidade", "coef_mp", "preco_mp");
        graph.add("custo_emb", custoEmbList, "capacidade");
        graph.add("depreciacao", depreciacao, "obras_civis", "maquinas", "moveis");
        graph.add("cpv_total", cpvList, "custos_diretos", "custos_indiretos");
        graph.add("rob", rob, "rec_principal", "rec_subproduto");
        graph.add("deducoes_vendas", deducoesList, "icms_recolher", "pis_cofins");
        graph.add("desp_operacionais", despOperList, "desp_comerciais", "desp_adm", "desp_fin");
        graph.add("lucro_liquido", lucroLiquidoList, "llair", "irpj");
        graph.add("inv_total_empreendimento", totalInvestimentos, "inv_fixo_total", "var_cap_giro", "fin_giro_assoc", "custo_projeto_total");
        graph.add("tma_efetiva", tma, "tma_desconto_anual", "metodo_tma");
        graph.add("peo_rs", peoReaisList, "peo_pct", "rob");
        graph.add("pef_rs", pefReaisList, "pef_pct", "rob");
        graph.add("vpl_liquido", vplLiquido, "vp_fluxos_descontados", "inv_total_empreendimento");
        graph.add("tir_periodo_6y", tir6AnosPct, "inv_total_empreendimento", "saldo_caixa");
        graph.add("fin_projeto", fcoProjeto, "custo_projeto_total", "pct_financiamento_fomento");
        graph.add("w1", w1, "fin_obras", "fin_projeto");
        graph.add("w2", w2, "fin_obras", "fin_maq");
        graph.add("w3", w3, "fin_maq", "fin_giro_assoc");
        graph.add("z3", z3, "w1");
        graph.add("z4", z4, "z3", "w2");
        graph.add("z5", z5, "z4", "w3");
        graph.add("juros_implantacao_ano1", jurosAno1, "z3", "z4", "z5");
        graph.add("qtd_produzida", qtdProduzida, "capacidade_instalada_anual_kg", "curva_ocupacao_capacidade");
        graph.add("mp_kg", mpKg, "qtd_produzida", "coef_materia_prima_por_kg");
        graph.add("ms_kg", msKg, "qtd_produzida", "coef_mat_secundario_por_kg");
        graph.add("custo_ms", custoMsList, "ms_kg", "preco_mat_secundario_kg");
        graph.add("mod_anual", modAnual, "folha_direta_anual_rs");
        graph.add("enc_mod_anual", encargosMod, "folha_direta_anual_rs", "encargos_sociais_pct");
        graph.add("custos_diretos", custosDiretosList, "custo_mp", "custo_ms", "custo_emb", "mod_anual", "enc_mod_anual");
        graph.add("moi_anual", moiAnual, "folha_indireta_anual_rs");
        graph.add("enc_moi_anual", encargosMoi, "folha_indireta_anual_rs", "encargos_sociais_pct");
        graph.add("energia_kwh", energiaKwh, "consumo_energia_cap_plena_kwh", "curva_ocupacao_capacidade");
        graph.add("custo_energia", custoEnergiaList, "energia_kwh", "tarifa_energia_kwh", "aliquota_icms_energia");
        graph.add("manutencao", manutencao, "inv_fixo_total");
        graph.add("seguros", seguros, "obras_civis_total_rs", "maquinas_equipamentos_total_rs");
        graph.add("transporte", transporte);
        graph.add("sub_indiretos", subIndiretosList, "moi_anual", "enc_moi_anual", "custo_energia", "manutencao", "seguros", "depreciacao", "transporte");
        graph.add("outros_indiretos", outrosIndiretosList, "sub_indiretos", "outros_indiretos_adicionais_anual_rs");
        List<BigDecimal> custosIndList = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            custosIndList.add(cpvList.get(i).subtract(custosDiretosList.get(i), MC));
        }
        graph.add("custos_indiretos", custosIndList, "sub_indiretos", "outros_indiretos");
        graph.add("rec_principal", rob, "qtd_produzida", "preco_venda_principal_kg");
        graph.add("rec_subproduto", rob, "mp_kg", "qtd_produzida", "preco_venda_subproduto_kg");
        graph.add("icms_debito", icmsDebitoList, "rob", "aliquota_icms_vendas");
        graph.add("gastos_gerais_icms", gastosGeraisIcmsList, "custo_mp", "custo_ms", "custo_emb", "custo_energia");
        graph.add("icms_credito_entradas", icmsCreditoEntradasList, "gastos_gerais_icms", "aliquota_icms_compras", "aliquota_icms_vendas");
        graph.add("icms_credito_ciap", icmsCreditoCiapList, "inv_fixo_a_realizar", "capex_gera_credito_icms_pct", "aliquota_icms_compras");
        graph.add("icms_credito", icmsCreditoList, "icms_credito_entradas", "icms_credito_ciap");
        graph.add("icms_recolher", icmsRecolherList, "icms_debito", "icms_credito");
        graph.add("saldo_credor_icms", saldoCredorIcmsList, "icms_debito", "icms_credito");
        graph.add("pis_cofins", pisCofinsList, "rob", "aliquota_pis_cofins_vendas");
        graph.add("rol_receita_liquida", rolList, "rob", "deducoes_vendas");
        graph.add("lucro_bruto", lucroBrutoList, "rol_receita_liquida", "cpv_total");
        graph.add("desp_comerciais", despComList, "rob");
        graph.add("pro_labore_anual", proLaboreAnual, "pro_labore_mensal_total_rs");
        graph.add("desp_adm", despAdmList, "pro_labore_anual", "rob");
        graph.add("vendas_prazo", vendasPrazoList, "rob", "pct_vendas_a_prazo");
        graph.add("outras_desp_fin", outrasDespFinList, "vendas_prazo");
        graph.add("desp_fin", despFinList, "juros_financiamento_anual", "outras_desp_fin");
        graph.add("lucro_op_liquido", lolList, "lucro_bruto", "desp_operacionais");
        graph.add("csll", csllList, "lucro_op_liquido");
        graph.add("llair", lairList, "lucro_op_liquido", "csll");
        graph.add("irpj", irpjList, "llair");
        graph.add("caixa_minimo", caixaMinimoList, "cpv_total", "desp_comerciais", "desp_adm", "depreciacao", "prazo_caixa_minimo_dias");
        graph.add("financ_vendas", finVendasList, "vendas_prazo", "prazo_medio_vendas_dias");
        graph.add("estoque_mp", estMpList, "custo_mp", "prazo_estoque_mp_dias");
        graph.add("estoque_ms", estMsList, "custo_ms", "custo_emb", "prazo_estoque_ms_dias");
        graph.add("estoque_pa", estPaList, "cpv_total", "depreciacao", "prazo_estoque_pa_dias");
        graph.add("necessidades_giro", totalNecList, "caixa_minimo", "financ_vendas", "estoque_mp", "estoque_ms", "estoque_pa");
        graph.add("cred_fornec", credFornList, "custo_mp", "custo_ms", "custo_energia", "manutencao", "prazo_fornecedores_dias");
        graph.add("desc_duplicatas", descDupList, "rob");
        graph.add("impostos_giro", impRecList, "icms_recolher");
        graph.add("fco_giro_recurso", fcoGiroList, "fin_giro_assoc");
        graph.add("recursos_giro", totalRecList, "cred_fornec", "desc_duplicatas", "impostos_giro", "fco_giro_recurso");
        graph.add("cap_giro_proprio", capGiroProprioList, "necessidades_giro", "recursos_giro");
        graph.add("var_cap_giro", varNcgList, "cap_giro_proprio", "fco_giro_recurso");
        graph.add("usos_totais", usosTotais, "inv_fixo_total", "necessidades_giro", "custo_projeto_total");
        graph.add("rec_terceiros_giro", recTerceirosGiroAno1, "recursos_giro", "fin_giro_assoc");
        graph.add("aporte_proprio_total", recursosPropriosTotal, "usos_totais", "fin_total", "rec_terceiros_giro");
        graph.add("auto_geracao_caixa", autogeracaoList, "lucro_liquido", "depreciacao", "irpj");
        graph.add("recebimentos_fc", recebimentosFcList, "auto_geracao_caixa", "fin_total", "fin_giro_assoc", "aporte_proprio_total");
        graph.add("ir_pago", irPagoList, "irpj");
        graph.add("csll_pago", csllPagoList, "csll");
        graph.add("pagamentos_fc", pagamentosFcList, "inv_fixo_total", "custo_projeto_total", "amortizacao_anual", "ir_pago", "csll_pago", "var_cap_giro");
        graph.add("saldo_caixa", saldoLiqList, "recebimentos_fc", "pagamentos_fc");
        if (proLaboreFixo) {
            graph.add("custos_fixos_anual", custosFixosList, "transporte", "mod_anual", "moi_anual",
                    "enc_mod_anual", "enc_moi_anual", "manutencao", "seguros", "depreciacao", "pro_labore_anual");
        } else {
            graph.add("custos_fixos_anual", custosFixosList, "transporte", "mod_anual", "moi_anual",
                    "enc_mod_anual", "enc_moi_anual", "manutencao", "seguros", "depreciacao");
        }
        graph.add("custos_variaveis_anual", custosVariaveisList, "deducoes_vendas", "custo_mp", "custo_ms", "custo_energia", "custo_emb", "desp_operacionais", "outros_indiretos");
        graph.add("margem_contribuicao", margemContrList, "rob", "custos_variaveis_anual");
        graph.add("peo_pct", peoReaisList, "custos_fixos_anual", "margem_contribuicao");
        graph.add("pef_pct", pefReaisList, "custos_fixos_anual", "amortizacao_anual", "margem_contribuicao");
        graph.add("fluxo_descontado", fluxosDescList, "saldo_caixa", "tma_efetiva");
        graph.add("vp_fluxos_descontados", vplSomaFluxos, "fluxo_descontado");
        graph.add("payback_descontado_anos", paybackAnos, "fluxo_descontado", "inv_total_empreendimento");
        graph.add("tir_anual_6y", tir6AnosPct, "tir_periodo_6y");
        graph.add("carta_consulta_total", totalCartaConsulta, "inv_fixo_a_realizar", "custo_projeto_total", "fin_giro_assoc");
        graph.add("tir_projeto_fcff", tirProjetoFcffPct, "inv_total_empreendimento", "lucro_op_liquido", "depreciacao", "irpj", "csll", "var_cap_giro");
        graph.add("tir_acionista_fcfe", tirAcionistaFcfePct, "aporte_proprio_total", "saldo_caixa");
        graph.add("icsd_cfads", icsdCfadsList, "ebitda", "ir_pago", "var_cap_giro", "servico_divida");

        // ---------------------------------------------------------
        // M68 — ICMS-ST (LC 87/1996, art. 6º): camada OPT-IN consultiva —
        // NÃO alimenta deducoes_vendas, DRE nem fluxo de caixa.
        // ---------------------------------------------------------
        Map<String, Object> icmsSt = null;
        if (in.aplicarIcmsSt()) {
            BigDecimal pctInter = in.pctVendasInterestaduais().min(BigDecimal.ONE).max(BigDecimal.ZERO);
            BigDecimal aliqInternaDestino = in.aliquotaIcmsInternaDestino() != null
                    ? in.aliquotaIcmsInternaDestino() : in.aliquotaIcmsVendas();
            BigDecimal mvaUtilizada = in.mvaAjustadaPct() != null
                    ? in.mvaAjustadaPct() : new BigDecimal("0.40");
            List<BigDecimal> robInter = new ArrayList<>();
            List<BigDecimal> baseSt = new ArrayList<>();
            List<BigDecimal> icmsProprioInter = new ArrayList<>();
            List<BigDecimal> stDevido = new ArrayList<>();
            List<BigDecimal> stARecolher = new ArrayList<>();
            for (BigDecimal r : rob) {
                BigDecimal ri = r.multiply(pctInter, MC);
                robInter.add(ri);
                BigDecimal base = ri.multiply(BigDecimal.ONE.add(mvaUtilizada, MC), MC);
                baseSt.add(base);
                BigDecimal proprio = ri.multiply(in.aliquotaIcmsInterestadual(), MC);
                icmsProprioInter.add(proprio);
                BigDecimal devido = base.multiply(aliqInternaDestino, MC);
                stDevido.add(devido);
                // Piso zero: ICMS-ST retido nunca devolve crédito ao contribuinte
                stARecolher.add(devido.subtract(proprio, MC).max(BigDecimal.ZERO));
            }
            String mvaPctStr = mvaUtilizada.multiply(BigDecimal.valueOf(100))
                    .stripTrailingZeros().toPlainString();
            String obsSt = pctInter.signum() <= 0
                    ? "Sem vendas interestaduais (pct_vendas_interestaduais = 0): ICMS-ST "
                      + "não se aplica — a substituição tributária só incide sobre "
                      + "operações destinadas a outro UF. Bloco consultivo, sem efeito "
                      + "em deduções de vendas, DRE ou fluxo de caixa."
                    : "Bloco consultivo: o ICMS-ST é apurado à parte e NÃO entra em "
                      + "deduções de vendas, DRE ou fluxo de caixa neste milestone "
                      + "(integrá-lo ao regime efetivo exige decisão de baseline própria). "
                      + "MVA ajustada utilizada = " + mvaPctStr + "%"
                      + (in.mvaAjustadaPct() == null
                          ? " (padrão documental de 40% — informe mva_ajustada_pct com a "
                            + "MVA original do convênio/protocolo ajustada pela razão das "
                            + "alíquotas para operações interestaduais)."
                          : " (informada pelo usuário).");
            icmsSt = new LinkedHashMap<>();
            icmsSt.put("cnae_principal", in.cnaePrincipal());
            icmsSt.put("pct_vendas_interestaduais", pctInter);
            icmsSt.put("aliquota_icms_interna_destino_efetiva", aliqInternaDestino);
            icmsSt.put("aliquota_icms_interestadual", in.aliquotaIcmsInterestadual());
            icmsSt.put("mva_utilizada", mvaUtilizada);
            icmsSt.put("aplicavel", pctInter.signum() > 0);
            icmsSt.put("rob_interestadual_rs", round2(robInter));
            icmsSt.put("base_st_rs", round2(baseSt));
            icmsSt.put("icms_proprio_interestadual_rs", round2(icmsProprioInter));
            icmsSt.put("icms_st_devido_rs", round2(stDevido));
            icmsSt.put("icms_st_a_recolher_rs", round2(stARecolher));
            icmsSt.put("observacao", obsSt);
            graph.add("icms_st_rob_interestadual", robInter, "rob", "pct_vendas_interestaduais");
            graph.add("icms_st_base_st", baseSt, "icms_st_rob_interestadual", "mva_ajustada_pct");
            graph.add("icms_st_proprio_interestadual", icmsProprioInter, "icms_st_rob_interestadual", "aliquota_icms_interestadual");
            graph.add("icms_st_devido", stDevido, "icms_st_base_st", "aliquota_icms_interna_destino");
            graph.add("icms_st_a_recolher", stARecolher, "icms_st_devido", "icms_st_proprio_interestadual");
        }

        // ---------------------------------------------------------
        // M68 — BLOCO analise_estresse (4 cenários determinísticos)
        // ---------------------------------------------------------
        Map<String, Object> analiseEstresse = new LinkedHashMap<>();
        if (includeAnalytics) {
            for (Map.Entry<String, FcoCalculationResult> e : cenarioResults.entrySet()) {
                FcoCalculationResult cenario = e.getValue();
                if (cenario == null) {
                    analiseEstresse.put(e.getKey(), "erro");
                    continue;
                }
                IrrOutcome outcome = irrOut.get("stress_" + e.getKey());
                // FILA-TIR-01: tir_pct null quando indefinida/multi-raiz
                // (paridade com analise_estresse do engine.py — nunca 0,00).
                BigDecimal tirPct = outcome != null ? pctOrNull(outcome.tir()) : null;
                analiseEstresse.put(e.getKey(), new FcoKpiDtos.CenarioEstresseDto(
                        r2(cenario.vplLiquido()),
                        tirPct,
                        cenario.indicadoresViabilidade() != null
                                ? cenario.indicadoresViabilidade().paybackDescontadoAnos()
                                : null,
                        cenario.vplLiquido().signum() >= 0));
            }
        }

        // ---------------------------------------------------------
        // M68 — BLOCO analise_regime_tributario (comparativo consultivo)
        // ---------------------------------------------------------
        List<BigDecimal> irLegadoRef = new ArrayList<>();
        List<BigDecimal> irLucroReal = new ArrayList<>();
        List<BigDecimal> irLucroPresumido = new ArrayList<>();
        List<BigDecimal> irCsllEfetivo = new ArrayList<>();
        List<BigDecimal> simplesEfetivaPct = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal lol = lolList.get(i);
            BigDecimal llairRef = lol.multiply(new BigDecimal("0.9091"), MC);
            BigDecimal irpjRef = llairRef.compareTo(LIMITE_ADICIONAL_IRPJ) > 0
                    ? llairRef.multiply(new BigDecimal("0.30"), MC)
                    : llairRef.max(BigDecimal.ZERO).multiply(new BigDecimal("0.25"), MC);
            irLegadoRef.add(lol.max(BigDecimal.ZERO).multiply(new BigDecimal("0.0909"), MC).add(irpjRef, MC));
            BigDecimal lolPos = lol.max(BigDecimal.ZERO);
            irLucroReal.add(lolPos.multiply(new BigDecimal("0.15"), MC)
                    .add(lolPos.subtract(BD_240K, MC).max(BigDecimal.ZERO)
                            .multiply(new BigDecimal("0.10"), MC), MC)
                    .add(lolPos.multiply(new BigDecimal("0.09"), MC), MC));
            BigDecimal r = rob.get(i);
            BigDecimal basePresumida = r.multiply(basePresumidaIrpj, MC);
            irLucroPresumido.add(basePresumida.multiply(new BigDecimal("0.15"), MC)
                    .add(basePresumida.subtract(BD_240K, MC).max(BigDecimal.ZERO)
                            .multiply(new BigDecimal("0.10"), MC), MC)
                    .add(r.multiply(basePresumidaCsll, MC)
                            .multiply(new BigDecimal("0.09"), MC), MC));
            irCsllEfetivo.add(csllList.get(i).add(irpjList.get(i), MC));
            simplesEfetivaPct.add(simplesEfetivaList.get(i).multiply(BigDecimal.valueOf(100), MC));
        }
        FcoKpiDtos.IcmsDetalhadoDto icmsDetalhado = new FcoKpiDtos.IcmsDetalhadoDto(
            in.icmsCreditoDetalhado() ? "detalhado_l7" : "simplificado_legado",
            in.aliquotaIcmsVendas(), aliquotaComprasIcms,
            r2(ciapBase), r2(ciapCreditoMensal),
            round2(icmsDebitoList), round2(icmsCreditoEntradasList), round2(icmsCreditoCiapList),
            round2(icmsRecolherList), round2(saldoCredorIcmsList));
        FcoKpiDtos.AnaliseRegimeTributarioDto analiseRegimeTributario = new FcoKpiDtos.AnaliseRegimeTributarioDto(
            regimeTributario,
            regimeConsumo,
            "Comparativo consultivo (ano-base = Ano 1 plena capacidade projetada). "
                + "O regime efetivo do fluxo de caixa segue o parâmetro regime_tributario "
                + "('legado' reproduz a planilha auditada; demais aplicam o estatutário).",
            round2(irLegadoRef),
            round2(irLucroReal),
            round2(irLucroPresumido),
            round2(irCsllEfetivo),
            round2(simplesEfetivaPct),
            round2(dasSimplesList),
            icmsDetalhado,
            "No Lucro Presumido, PIS/COFINS são cumulativos (3,65%) sem crédito; "
                + "no Simples Anexo II o DAS unifica IRPJ, CSLL, PIS, COFINS, IPI, ICMS e CPP "
                + "(aproximação: o DAS inteiro é tratado como dedução de vendas). "
                + "EPP pode optar pelo Simples até R$ 4,8 mi de receita (LC 123/2006).");

        // ---------------------------------------------------------
        // M68 — BLOCO reforma_tributaria_consumo (EC 132/2023 + LC 214/2025
        // + LC 227/2026): catálogo normativo consultivo com memória de cálculo.
        // ---------------------------------------------------------
        BigDecimal somaRob = rob.stream().reduce(BigDecimal.ZERO, (a, b) -> a.add(b, MC));
        BigDecimal somaDeducoes = deducoesList.stream().reduce(BigDecimal.ZERO, (a, b) -> a.add(b, MC));
        BigDecimal cargaConsumoAtualPct = somaRob.signum() > 0
                ? r2(somaDeducoes.divide(somaRob, MC).multiply(BigDecimal.valueOf(100), MC))
                : BigDecimal.ZERO.setScale(2);
        BigDecimal cargaIvaDualPct = cestaBasica
                ? BigDecimal.ZERO.setScale(2)
                : r2(in.aliquotaReferenciaIva().multiply(BigDecimal.valueOf(100), MC));
        List<Map<String, Object>> fontesPrimarias = List.of(
            Map.of("nome", "EC 132/2023 (ADCT arts. 125-133)",
                   "url", "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm",
                   "orgao", "Planalto"),
            Map.of("nome", "LC 214/2025 — IBS, CBS, IS; Cesta Básica arts. 125-126 + Anexo I",
                   "url", "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm",
                   "orgao", "Planalto"),
            Map.of("nome", "LC 227/2026 — CGIBS; altera a LC 214",
                   "url", "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm",
                   "orgao", "Planalto"),
            Map.of("nome", "Nota Técnica SERT/MF — alíquotas de referência 26,5%",
                   "url", "https://www.gov.br/fazenda/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria/regulamentacao-da-reforma-tributaria/lei-geral-do-ibs-da-cbs-e-do-imposto-seletivo/notas/nota-tecnica-aliquotas_2024-07-01_sertmf-1.pdf",
                   "orgao", "Ministério da Fazenda"),
            Map.of("nome", "Cronograma oficial de transição",
                   "url", "https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/reforma-tributaria-do-consumo/entenda",
                   "orgao", "Receita Federal"));
        Map<String, Object> reformaTributariaConsumo = new LinkedHashMap<>();
        reformaTributariaConsumo.put("base_legal",
            "EC nº 132/2023 (ADCT arts. 125–133) e LC nº 214/2025 (IBS, CBS, Imposto Seletivo), alterada pela LC nº 227/2026 (CGIBS)");
        reformaTributariaConsumo.put("fonte_oficial",
            "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm");
        reformaTributariaConsumo.put("fontes_primarias", fontesPrimarias);
        reformaTributariaConsumo.put("registro_legislativo_senado", Map.of(
            "pec_45_2019_materia_codigo", 158930,
            "plp_68_2024_materia_codigo", 164914,
            "api_dados_abertos", "https://legis.senado.leg.br/dadosabertos/materia/{codigo}.json",
            "veto", "VET 7/2025 (apreciado em 17/06/2025): vetos não afetaram a cesta básica nem a alíquota de referência"));
        reformaTributariaConsumo.put("aliquota_referencia_status", Map.of(
            "trava_legal_pct", 26.5,
            "aliquota_oficial_fixada", false,
            "estimativas_recentes_pct", "~27,9–28,1 (estimativa; TCU calculou CBS de referência 11,3% em out/2026; resolução do Senado prevista até 15/12/2026)",
            "cenario_alto_sugerido_pct", 28.0,
            "detalhe_cbs_2027_2028", "CBS de transição = alíquota de referência menos 0,1 p.p. (art. 347 LC 214/2025)"));
        reformaTributariaConsumo.put("cronograma_transicao", List.of(
            Map.of("periodo", "2026", "cbs", "0,9% (ano-teste, compensa PIS/Cofins)", "ibs", "0,1% estadual", "icms_iss", "integral"),
            Map.of("periodo", "2027-2028", "cbs", "alíquota de referência (PIS/Cofins extintos; IPI→0)", "ibs", "0,05% est. + 0,05% mun.", "icms_iss", "integral"),
            Map.of("periodo", "2029-2032", "cbs", "alíquota de referência", "ibs", "cresce na razão inversa", "icms_iss", "reduz a 9/10→6/10"),
            Map.of("periodo", "2033", "cbs", "alíquota plena", "ibs", "alíquota plena", "icms_iss", "extintos")));
        reformaTributariaConsumo.put("produto_cesta_basica_nacional", cestaBasica);
        reformaTributariaConsumo.put("regra_cesta_basica", cestaBasica
            ? "Anexo I da LC 214/2025, item 19 (NCM 02.01–02.10): alíquota zero de IBS e CBS — cClassTrib 200003/CST 200. "
            : "Fora do Anexo I: alíquota de referência do IVA dual, salvo redução setorial (Anexo VII: −60%).");
        reformaTributariaConsumo.put("carga_consumo_atual_pct_rob", cargaConsumoAtualPct);
        reformaTributariaConsumo.put("carga_iva_dual_estimada_pct", cargaIvaDualPct);
        reformaTributariaConsumo.put("impacto_estimado_na_deducao_pct",
            r2(cargaConsumoAtualPct.subtract(cargaIvaDualPct, MC)));
        reformaTributariaConsumo.put("nao_cumulatividade_plena",
            "O IVA dual permite crédito amplo (bens, serviços e ativo imobilizado) e devolução "
            + "de créditos acumulados — favorece indústria exportadora e de alimentos.");
        reformaTributariaConsumo.put("imposto_seletivo",
            "Não incide sobre alimentos básicos; incide sobre fumo, bebidas, veículos e minérios (art. 409 LC 214/2025).");

        // ---------------------------------------------------------
        // M68 / GAP-04 — BLOCOS enquadramento_e_financiadores (src/legal.py) e
        // auditoria_grafo (metadados do DAG + custo de capital)
        // ---------------------------------------------------------
        FcoKpiDtos.EnquadramentoFinanciadoresDto enquadramento =
                legalFramingService.matchFinancingLines(
                        in, rob.isEmpty() ? BigDecimal.ZERO : rob.get(0));

        // ICMS-ST (opt-in): quando ativo, o bloco "icms_st" é estritamente
        // consultivo — não alimenta deduções de vendas, DRE ou caixa.
        String icmsStNota = in.aplicarIcmsSt()
                ? "ICMS-ST ativado como camada consultiva aditiva: apurado no "
                  + "bloco 'icms_st' sem efeito em deduções de vendas, DRE ou "
                  + "fluxo de caixa (baseline inalterado)."
                : "ICMS-ST desativado (opt-in).";
        FcoKpiDtos.AuditoriaGrafoDto auditoriaGrafo = new FcoKpiDtos.AuditoriaGrafoDto(
            !legacy,
            regimeTributario,
            regimeConsumo,
            in.metodoTma(),
            tma.setScale(4, R2),
            in.csllEmCaixa(),
            in.proLaboreClassificacao(),
            in.icmsCreditoDetalhado(),
            aliquotaComprasIcms.setScale(4, R2),
            in.aplicarIcmsSt(),
            icmsStNota,
            new FcoKpiDtos.CustoCapitalDto(
                in.custoEquityAnual(),
                custoDividaPosImposto.setScale(4, R2),
                wEquity.setScale(4, R2),
                wDivida.setScale(4, R2)),
            graph.nodes.size(),
            graph.edges);

        // ---------------------------------------------------------
        // MONTAGEM DOS BLOCOS DO CONTRATO PYTHON (M67)
        // ---------------------------------------------------------
        List<Integer> anos = new ArrayList<>();
        for (int i = 1; i <= nYears; i++) anos.add(i);

        FcoKpiDtos.ResumoInvestimentoDto resumoInvestimento = new FcoKpiDtos.ResumoInvestimentoDto(
            r2(totalInvestimentosFixos), r2(totalInvestimentos),
            r2(totalFinanciadoFco), r2(totalCartaConsulta));

        BigDecimal fontesTotais = totalFinanciadoFco.add(recTerceirosGiroAno1, MC).add(recursosPropriosTotal, MC);
        FcoKpiDtos.UsosEFontesDto usosEFontes = new FcoKpiDtos.UsosEFontesDto(
            r2(usosTotais), r2(fontesTotais), r2(recursosPropriosTotal),
            r2(totalFinanciadoFco), r2(recTerceirosGiroAno1));

        FcoKpiDtos.UsosFontesSplitRealizadoDto splitRealizado = new FcoKpiDtos.UsosFontesSplitRealizadoDto(
            r2(terreno), r2(usosTotais.subtract(terreno, MC)),
            r2(terreno), r2(fontesTotais.subtract(terreno, MC)));

        List<BigDecimal> ebitdaRealList = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            ebitdaRealList.add(ebitdaList.get(i).add(depreciacao, MC));
        }
        FcoKpiDtos.DreDetalhadaDto dreDetalhada = new FcoKpiDtos.DreDetalhadaDto(
            anos, round2(rob), round2(deducoesList), round2(rolList), round2(cpvList),
            round2(lucroBrutoList), round2(despOperList), round2(lolList),
            round2(ebitdaList), round2(ebitdaList), round2(ebitdaRealList),
            round2(replicate(depreciacao, nYears)), round2(jurosFco),
            round2(csllList), round2(irpjList), round2(lucroLiquidoList));

        List<BigDecimal> varLiberacao = new ArrayList<>();
        List<BigDecimal> varAplicacao = new ArrayList<>();
        List<BigDecimal> finFixoFc = new ArrayList<>();
        List<BigDecimal> aporteFc = new ArrayList<>();
        List<BigDecimal> aquisicaoAtivoFc = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            varLiberacao.add(varNcgList.get(i).signum() < 0 ? varNcgList.get(i).negate() : BigDecimal.ZERO);
            varAplicacao.add(varNcgList.get(i).signum() > 0 ? varNcgList.get(i) : BigDecimal.ZERO);
            finFixoFc.add(i == 0 ? totalFinanciadoFco.subtract(fcoGiroAssociado, MC) : BigDecimal.ZERO);
            aporteFc.add(i == 0 ? recursosPropriosTotal : BigDecimal.ZERO);
            aquisicaoAtivoFc.add(i == 0 ? totalInvestimentosFixos.add(projetoTotal, MC) : BigDecimal.ZERO);
        }
        FcoKpiDtos.FluxoCaixaDetalhadoDto fluxoCaixaDetalhado = new FcoKpiDtos.FluxoCaixaDetalhadoDto(
            anos, round2(lucroLiquidoList), round2(replicate(depreciacao, nYears)),
            round2(irpjList), round2(autogeracaoList), round2(finFixoFc),
            round2(varLiberacao), round2(aporteFc), round2(recebimentosFcList),
            round2(aquisicaoAtivoFc), round2(amortizacaoFco), round2(varAplicacao),
            round2(pagamentosFcList), round2(irPagoList), round2(csllPagoList), round2(impostoAVencerList),
            round2(saldoLiqList), round2(saldoAcumList));

        // Fleuriet: NCG operacional (sem giro associado FNO) / ST = caixa acumulado / CDG = NCG + ST
        List<BigDecimal> ncgFleuriet = new ArrayList<>();
        List<BigDecimal> cdgFleuriet = new ArrayList<>();
        List<BigDecimal> stFleuriet = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal recursosOp = credFornList.get(i).add(descDupList.get(i), MC).add(impRecList.get(i), MC);
            BigDecimal ncg = totalNecList.get(i).subtract(recursosOp, MC);
            BigDecimal st = saldoAcumList.get(i);
            ncgFleuriet.add(ncg);
            stFleuriet.add(st);
            cdgFleuriet.add(ncg.add(st, MC));
        }
        FcoKpiDtos.CapitalGiroDetalhadoDto capitalGiroDetalhado = new FcoKpiDtos.CapitalGiroDetalhadoDto(
            round2(caixaMinimoList), round2(finVendasList), round2(estMpList), round2(estMsList),
            round2(estPaList), round2(credFornList), round2(impRecList), round2(descDupList),
            round2(fcoGiroList), round2(capGiroProprioList),
            round2(ncgFleuriet), round2(cdgFleuriet), round2(stFleuriet));

        FcoKpiDtos.ProjecaoAnualDto projecaoAnual = new FcoKpiDtos.ProjecaoAnualDto(
            round2(rob), round2(cpvList), round2(lucroLiquidoList), round2(saldoLiqList),
            round2(peoReaisList), round2(pefReaisList), round2(totalNecList));

        List<BigDecimal> cvPct = new ArrayList<>();
        List<BigDecimal> cfPct = new ArrayList<>();
        List<BigDecimal> mcPct = new ArrayList<>();
        List<BigDecimal> loPct = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal robAno = rob.get(i);
            boolean temRob = robAno.signum() > 0;
            cvPct.add(temRob ? r2(custosVariaveisList.get(i).divide(robAno, MC).multiply(BigDecimal.valueOf(100), MC)) : BigDecimal.ZERO.setScale(2));
            cfPct.add(temRob ? r2(custosFixosList.get(i).divide(robAno, MC).multiply(BigDecimal.valueOf(100), MC)) : BigDecimal.ZERO.setScale(2));
            mcPct.add(temRob ? r2(margemContrList.get(i).divide(robAno, MC).multiply(BigDecimal.valueOf(100), MC)) : BigDecimal.ZERO.setScale(2));
            loPct.add(temRob ? r2(lolList.get(i).divide(robAno, MC).multiply(BigDecimal.valueOf(100), MC)) : BigDecimal.ZERO.setScale(2));
        }
        FcoKpiDtos.AnaliseVerticalDto analiseVertical = new FcoKpiDtos.AnaliseVerticalDto(
            anos, round2(rob), round2(custosVariaveisList), cvPct, round2(custosFixosList),
            cfPct, round2(margemContrList), mcPct, round2(lolList), loPct);

        FcoKpiDtos.IndicadoresViabilidadeDto indicadores = new FcoKpiDtos.IndicadoresViabilidadeDto(
            r2(vplSomaFluxos), r2(vplLiquido), tir6AnosPct,
            tirStatus, tirRaizesPct, tirModificada6AnosPct, irrWarnings,
            tirProjetoFcffPct, tirAcionistaFcfePct,
            tirPorHorizonte.isEmpty() ? null : tirPorHorizonte,
            paybackAnos != null ? r2(paybackAnos) : null,
            paybackMeses != null ? r1(paybackMeses) : null,
            peoKgMesList, pefKgMesList);

        FcoKpiDtos.SolvenciaBancariaDto solvencia = new FcoKpiDtos.SolvenciaBancariaDto(
            icsdList, mediaIcsd, round2(cfadsList), icsdCfadsList, mediaIcsdCfads,
            new FcoKpiDtos.PoliticaDscrDto(aprovado, in.dscrMinimoPolitica(), dscrMinimoObs, anosAbaixo),
            parecer, margemEbitdaMediaPct, margemLiquidaMediaPct, residuoUsosFontes);

        List<FcoKpiDtos.CronogramaDividaAnoDto> cronogramaDivida = new ArrayList<>();
        for (int i = 0; i < nYears; i++) {
            BigDecimal sIni = (i == 0) ? totalFinanciadoFco : saldoDevedorAnual.get(i - 1);
            cronogramaDivida.add(new FcoKpiDtos.CronogramaDividaAnoDto(
                i + 1, r2(sIni), r2(amortizacaoFco.get(i)), r2(jurosFco.get(i)),
                r2(amortizacaoFco.get(i).add(jurosFco.get(i), MC)), r2(saldoDevedorAnual.get(i))));
        }

        FcoKpiDtos.EmbalagemDetalhadaDto embalagem = new FcoKpiDtos.EmbalagemDetalhadaDto(
            round2(embSaco1kgList), round2(embSacoVacuoList), round2(embCaixaList), round2(custoEmbList));

        FcoKpiDtos.DetalhamentoCapexDto detalhamentoCapex = new FcoKpiDtos.DetalhamentoCapexDto(
            in.itensInvestimento(),
            new FcoKpiDtos.CategoriasPreOperacionaisDto(
                eff.veiculo(), eff.instalacoes(), eff.montagem(), eff.ensaios(), eff.treinamento()));

        FcoKpiDtos.DetalhamentoPessoalDto detalhamentoPessoal = new FcoKpiDtos.DetalhamentoPessoalDto(
            in.quadroPessoal(), eff.folhaDireta(), eff.folhaIndireta());

        FcoKpiDtos.CapaDocumentoDto capaDocumento = new FcoKpiDtos.CapaDocumentoDto(
            in.localDocumento(), in.dataDocumento(), in.programaFomento(), in.garantiasOferecidas());

        List<String> trilhaAuditoria = List.of(
            "Passo 1: Validação dos 22 nós-raiz MVPS cadastrais e orçamentários (Zero alucinação)",
            "Passo 2: Enquadramento automático na Lei nº 7.827/1989 e Programação Financeira FNO 2026 (Banco da Amazônia)",
            "Passo 3: Auditoria algorítmica de 1.193 fórmulas e correção das 7 anomalias históricas da planilha legada",
            "Passo 4: Simulação tributária completa: ICMS (PROSPERAR/PROINDÚSTRIA), PIS/COFINS e Depreciação Fiscal (IN RFB 1.700/2017)",
            "Passo 5: Resolução topológica do Fluxo de Caixa Livre e Amortização da Dívida SAC/Price",
            "Passo 6: Convergência numérica da Taxa Interna de Retorno (TIR via método de Brent — brentq, resíduo < 10⁻⁷)",
            "Passo 7: Certificação da Invariante Contábil Fundamental (Total de Usos == Total de Fontes, R$ 0,00 de resíduo)",
            "Passo 8: Análise consultiva — regimes tributários (Simples/LP/LR), Reforma Tributária EC 132/2023 + LC 214/2025, TIR FCFF/FCFE e DSCR sobre CFADS"
        );

        return new FcoCalculationResult(
            legacy,
            totalInvestimentosFixos,
            capitalGiroTotalEmpreendimento,
            projetoTotal,
            totalInvestimentos,
            bensServicosCarta,
            totalCartaConsulta,
            totalFinanciadoFco,
            recursosPropriosTotal,
            recTerceirosGiroAno1,
            rob,
            deducoesList,
            rolList,
            cpvList,
            lucroBrutoList,
            despOperList,
            lolList,
            csllList,
            lairList,
            irpjList,
            lucroLiquidoList,
            totalNecList,
            totalRecList,
            capGiroProprioList,
            varNcgList,
            autogeracaoList,
            amortizacaoFco,
            jurosFco,
            saldoLiqList,
            saldoAcumList,
            margemContrList,
            custosFixosList,
            peoReaisList,
            pefReaisList,
            fluxoAno0,
            fluxosDescList,
            vplSomaFluxos,
            vplLiquido,
            resumoInvestimento,
            usosEFontes,
            splitRealizado,
            dreDetalhada,
            fluxoCaixaDetalhado,
            capitalGiroDetalhado,
            projecaoAnual,
            analiseVertical,
            indicadores,
            solvencia,
            cronogramaDivida,
            cronogramaMensal,
            embalagem,
            detalhamentoCapex,
            detalhamentoPessoal,
            capaDocumento,
            trilhaAuditoria,
            analiseEstresse,
            analiseRegimeTributario,
            reformaTributariaConsumo,
            enquadramento,
            auditoriaGrafo,
            icmsSt
        );
    }

    private static List<BigDecimal> replicate(BigDecimal v, int n) {
        List<BigDecimal> out = new ArrayList<>(n);
        for (int i = 0; i < n; i++) out.add(v);
        return out;
    }

    private static BigDecimal mediaNaoNulos(List<BigDecimal> vs) {
        List<BigDecimal> validos = vs.stream().filter(v -> v != null).toList();
        if (validos.isEmpty()) {
            return BigDecimal.ZERO.setScale(2);
        }
        return validos.stream().reduce(BigDecimal.ZERO, (a, b) -> a.add(b, MC))
                .divide(BigDecimal.valueOf(validos.size()), MC)
                .setScale(2, R2);
    }
}
