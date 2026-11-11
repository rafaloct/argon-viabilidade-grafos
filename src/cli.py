"""CLI do motor: `python -m src.cli --self-test` (comparativo legado vs corrigido)."""

from __future__ import annotations
import argparse
import json

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Argon Viability Graph Engine")
    parser.add_argument("--self-test", action="store_true", help="Executa comparativo entre Planilha Original e Grafo Corrigido")
    args = parser.parse_args()

    # Comparar o modo Legado (reproduzindo exatamente a planilha original) vs Modo Corrigido
    dag_legado = FinancialViabilityDAG(MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False))
    res_legado = dag_legado.evaluate()

    dag_corrigido = FinancialViabilityDAG(MinimumViableProjectInputs(corrigir_bugs_planilha_legada=True))
    res_corrigido = dag_corrigido.evaluate()

    if args.self_test:
        # Verificar reprodução fiel dos valores originais da planilha no modo legado
        assert abs(res_legado["resumo_investimento"]["inv_total_empreendimento_rs"] - 351712.47) < 0.05
        assert abs(res_legado["resumo_investimento"]["financiamento_fomento_rs"] - 224900.92) < 0.05
        assert abs(res_legado["indicadores_viabilidade"]["vp_fluxos_descontados_rs"] - 809125.53) < 0.05
        assert abs(res_legado["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] - 457413.06) < 0.05

    output_report = {
        "comparativo_auditoria": {
            "planilha_original_com_bugs": res_legado["projecao_anual"],
            "grafo_dag_corrigido": res_corrigido["projecao_anual"],
        },
        "indicadores_viabilidade": res_corrigido["indicadores_viabilidade"],
        "enquadramento_automatico": res_corrigido["enquadramento_e_financiadores"],
    }
    print(json.dumps(output_report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
