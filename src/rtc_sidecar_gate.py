"""Gatilho executável da fatia F5 — sidecar ``desenvolveto-rtc``
(docs/vault/26_PLANO_RTC.md §6 e §7-F5; ADR-007).

O plano RTC (Opção C — híbrida) decidiu: port das tabelas oficiais como
snapshot versionado agora (fatias F1/F2, entregues em TRIB-4/TRIB-5) e
subida do sidecar do motor oficial da Receita Federal SOMENTE quando um
dos gatilhos disparar:

(i)   alíquotas oficiais 2027+ fixadas e presentes na base oficial;
(ii)  veredito cClassTrib do motor oficial exigido em produção;
(iii) o memorial (lastro TRIB-3) demandar cálculo assinado pela engine
      RFB — ``CALCULO_SIMULADO`` real do sidecar.

O gatilho (i) é mecanicamente verificável contra o snapshot pinado em
``src/rtc_data``: qualquer linha de ``ALIQUOTA_REFERENCIA`` cuja vigência
cubra período posterior ao ano-teste 2026, ou ``ALIQUOTA_PADRAO``
populada (overrides jurisdicionais UF/município), indica que a RFB
publicou alíquotas pós-teste → hora de reavaliar a F5. Os gatilhos
(ii)/(iii) são decisões de produto — registrados como parâmetros.

``avaliar_gatilhos_f5()`` é re-executável a cada regeração do snapshot
(``scripts/extract_rtc_tables.py`` sobre um novo release RFB): o teste
``tests/test_rtc_sidecar_gate.py`` atua como tripwire deliberado —
quando o Fisco publicar a referência plena, o contrato quebra e sinaliza
a reavaliação. A função NUNCA levanta exceção e nunca faz fetch: lê
apenas o snapshot versionado (padrão ``rtc_tables``/``connectors_bcb``).
"""

from __future__ import annotations

from typing import Any, Dict

from src.rtc_tables import load_table, snapshot_provenance

# Fim da vigência do ano-teste (LC nº 214/2025: CBS 0,9% + IBS 0,1%
# compensáveis em 2026). Linha com vigência cobrindo período posterior
# a esta data = alíquota oficial pós-teste publicada.
FIM_ANO_TESTE = "2026-12-31"
INICIO_POS_TESTE = "2027-01-01"


def _cobre_pos_teste(row: Dict[str, Any]) -> bool:
    """``True`` quando a linha de ALIQUOTA_REFERENCIA tem vigência que
    se estende além do ano-teste 2026 (fim > 2026-12-31 ou início em
    2027+)."""
    fim = str(row.get("ALRE_FIM_VIGENCIA") or "")
    ini = str(row.get("ALRE_INICIO_VIGENCIA") or "")
    return (fim and fim > FIM_ANO_TESTE) or (ini and ini >= INICIO_POS_TESTE)


def avaliar_gatilhos_f5(
    *,
    exigir_cclasstrib_oficial: bool = False,
    exigir_calculo_assinado_memorial: bool = False,
) -> Dict[str, Any]:
    """Avalia os três gatilhos da decisão §6 do plano RTC.

    Parâmetros (gatilhos de produto, não deriváveis do snapshot):
    - ``exigir_cclasstrib_oficial``: produção passou a exigir o veredito
      cClassTrib emitido pelo motor oficial RFB (gatilho ii);
    - ``exigir_calculo_assinado_memorial``: o memorial bancário passou a
      exigir cálculo assinado pela engine RFB (gatilho iii — TRIB-3).

    Retorna dict com ``sidecar_necessario`` (bool), ``decisao``
    (``executar_fatia_f5``/``adiar_fatia_f5``), o detalhe dos três
    gatilhos e as ``evidencias`` do snapshot. Mesmo com gatilho aceso a
    subida do ``desenvolveto-rtc`` exige o capacity check do §8 (host
    Dokploy já opera sob carga alta — ``desenvolveto-core-java`` em
    crash-loop registrado na fila): o veredito aqui é *pré-condição*,
    não autorização de deploy.
    """
    referencia = load_table("aliquota_referencia")
    padrao = load_table("aliquota_padrao")
    proveniencia = snapshot_provenance()

    pos_teste = [r for r in referencia if _cobre_pos_teste(r)]
    gatilho_i = bool(pos_teste or padrao)
    necessario = bool(
        gatilho_i or exigir_cclasstrib_oficial or exigir_calculo_assinado_memorial
    )
    vigencias_fim = sorted(
        str(r.get("ALRE_FIM_VIGENCIA") or "") for r in referencia
    )
    return {
        "sidecar_necessario": necessario,
        "decisao": "executar_fatia_f5" if necessario else "adiar_fatia_f5",
        "gatilhos": {
            "i_aliq_oficiais_pos_2026_na_base": gatilho_i,
            "ii_veredito_cclasstrib_oficial_exigido": bool(exigir_cclasstrib_oficial),
            "iii_calculo_assinado_rfb_no_memorial": bool(exigir_calculo_assinado_memorial),
        },
        "evidencias": {
            "aliquota_referencia_linhas": len(referencia),
            "aliquota_referencia_vigencia_fim_max": vigencias_fim[-1] if vigencias_fim else None,
            "aliquota_referencia_pos_2026_linhas": len(pos_teste),
            "aliquota_padrao_linhas": len(padrao),
            "snapshot_commit": proveniencia.get("commit"),
            "snapshot_gerado_em": proveniencia.get("gerado_em"),
            "snapshot_portaria": proveniencia.get("portaria"),
        },
        "condicao_adicional": (
            "capacity check do §8 do plano 26: mesmo com gatilho aceso, "
            "o sidecar só sobe com host Dokploy saudável "
            "(desenvolveto-core-java em crash-loop registrado na fila)"
        ),
        "nota": (
            "veredito = pré-condição da F5, não autorização de deploy; "
            "registrar reavaliação em OVERNIGHT_OPERATIONS_LOG ao executar"
        ),
        "fonte": "docs/vault/26_PLANO_RTC.md §6/§7-F5; ADR-007",
    }
