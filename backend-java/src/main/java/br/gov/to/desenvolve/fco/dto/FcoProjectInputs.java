package br.gov.to.desenvolve.fco.dto;

import java.math.BigDecimal;
import java.util.List;

public record FcoProjectInputs(
    String proponenteRazaoSocial,
    String cnpjCpf,
    String municipio,
    String uf,
    String setor,
    boolean legacyExcelMode,
    BigDecimal terrenoRealizado,
    BigDecimal obrasCivisTotal,
    BigDecimal maquinasEquipamentosTotal,
    BigDecimal moveisUtensiliosTotal,
    BigDecimal capacidadeInstaladaAnualKg,
    BigDecimal precoVendaPrincipalKg,
    BigDecimal precoVendaSubprodutoKg,
    BigDecimal coefMateriaPrima,
    BigDecimal precoMateriaPrimaKg,
    BigDecimal coefMaterialSecundario,
    BigDecimal precoMaterialSecundarioKg,
    BigDecimal taxaDescontoTma,
    List<BigDecimal> curvaOcupacaoCapacidade
) {
    public static FcoProjectInputs defaultDutyCharque(boolean legacyExcelMode) {
        return new FcoProjectInputs(
            "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda.",
            "00.000.000/0001-91",
            "Palmas",
            "TO",
            "INDUSTRIA",
            legacyExcelMode,
            new BigDecimal("18000.00"),
            new BigDecimal("134221.86"),
            new BigDecimal("78623.50"),
            new BigDecimal("8064.00"),
            new BigDecimal("2000000.00"),
            new BigDecimal("2.20"),
            new BigDecimal("0.05"),
            new BigDecimal("1.54"),
            new BigDecimal("1.00"),
            new BigDecimal("0.02"),
            new BigDecimal("0.12"),
            new BigDecimal("0.12"),
            List.of(
                new BigDecimal("0.50"),
                new BigDecimal("0.60"),
                new BigDecimal("0.70"),
                new BigDecimal("0.80"),
                new BigDecimal("0.90"),
                new BigDecimal("0.90")
            )
        );
    }
}
