package br.gov.to.desenvolve.fco;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Gramática de path + formatação canônica do contrato de paridade
 * Python×Java (FILA-PARITY-01/FILA-STRAN-01). Espelha
 * {@code src.parity_metrics.extract_path}/{@code format_money} e
 * {@code src.strangler_report.format_general_value}.
 *
 * <ul>
 *   <li>{@code a.b}, {@code a.b[i]}, {@code a[i].b} — índice negativo conta do fim;</li>
 *   <li>{@code format2} — setScale(2, HALF_EVEN) + toPlainString, "-0.00"→"0.00";</li>
 *   <li>{@code formatMetric} — sentinela {@code INDEFINIDO} para null,
 *       {@code BEYOND_F64} acima de 9e12, strings literais para texto/bool.</li>
 * </ul>
 */
final class ParityPaths {

    static final String BEYOND_F64 = "BEYOND_F64";
    static final String INDEFINIDO = "INDEFINIDO";
    static final BigDecimal F64_LIMIT = new BigDecimal("9e12");

    private static final Pattern SEG = Pattern.compile("([^.\\[\\]]+)|\\[(-?\\d+)\\]");

    private ParityPaths() {
    }

    /** {@code a.b}, {@code a.b[i]}, {@code a[i].b} — índice negativo conta do fim. */
    static Object extract(Map<String, Object> payload, String path) {
        Object cur = payload;
        for (String seg : path.split("\\.")) {
            Matcher m = SEG.matcher(seg);
            int pos = 0;
            while (m.find()) {
                pos = m.end();
                if (m.group(1) != null) {
                    if (!(cur instanceof Map<?, ?>)) {
                        return null;
                    }
                    cur = ((Map<?, ?>) cur).get(m.group(1));
                } else {
                    if (!(cur instanceof List<?>)) {
                        return null;
                    }
                    List<?> l = (List<?>) cur;
                    int i = Integer.parseInt(m.group(2));
                    int idx = i < 0 ? l.size() + i : i;
                    if (idx < 0 || idx >= l.size()) {
                        return null;
                    }
                    cur = l.get(idx);
                }
                if (cur == null) {
                    return null;
                }
            }
            if (pos != seg.length()) {
                throw new IllegalArgumentException("segmento inválido: " + seg);
            }
        }
        return cur;
    }

    /** setScale(2, HALF_EVEN) + toPlainString; "-0.00" normaliza para "0.00". */
    static String format2(Object v) {
        BigDecimal bd = v instanceof BigDecimal b ? b : new BigDecimal(v.toString());
        BigDecimal r = bd.setScale(2, RoundingMode.HALF_EVEN);
        return r.compareTo(BigDecimal.ZERO) == 0 ? "0.00" : r.toPlainString();
    }

    /**
     * Formatação de métrica geral do contrato strangler: {@code null} →
     * {@code INDEFINIDO}; numérico → {@link #format2} (com {@code BEYOND_F64}
     * acima de 9e12); {@code Boolean} → "true"/"false"; demais → texto literal.
     */
    static String formatMetric(Object v) {
        if (v == null) {
            return INDEFINIDO;
        }
        if (v instanceof Boolean b) {
            return b ? "true" : "false";
        }
        if (v instanceof Number) {
            BigDecimal bd = v instanceof BigDecimal b ? b : new BigDecimal(v.toString());
            if (bd.abs().compareTo(F64_LIMIT) > 0) {
                return BEYOND_F64;
            }
            return format2(bd);
        }
        return v.toString();
    }
}
