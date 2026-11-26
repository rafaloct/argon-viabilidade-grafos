"""Acesso offline às tabelas RTC versionadas + cronograma de transição do
IVA dual (LC nº 214/2025, arts. 343-348) — fatia F2 do plano RTC
(docs/vault/26_PLANO_RTC.md, §7-F2).

``src/rtc_data/*.json`` é o snapshot estático gerado pela fatia F1
(``scripts/extract_rtc_tables.py``) a partir do repositório oficial da
Receita Federal pinado no commit hasheado pela Portaria Cotec nº 342/2026
(``150cccbe…``). Padrão ``connectors_bcb``: cache em memória, leitura
preguiçosa, NUNCA fetch em runtime e NUNCA levanta exceção — qualquer
falha devolve fallback honesto (o art. 6º da Portaria define o código como
implementação de referência, sem garantia de manutenção).

Conteúdo:
- ``load_table``/``table_meta``/``snapshot_provenance``: snapshot versionado;
- ``ICMS_UF_MODAL`` + ``aliquota_icms_modal_uf``: alíquota interna modal de
  ICMS por UF (G1 do plano — TO corrige para 20%, Lei nº 4.141/2023);
- ``fase_transicao``: fatores do blend ano a ano (2026 teste → 2027-28 CBS
  plena + IBS 0,1% → 2029-32 ICMS/ISS 90→60% inverso → 2033 pleno);
- ``aliquota_iva_referencia``: cenários de referência (trava 26,5% /
  oficial / estresse 28% / manual);
- ``resolver_codigo_ibge``/``classificar_ncm``: jurisdição e cClassTrib
  pelo snapshot (NCM → NCMA_CLTR_ID → reduções ``PERCENTUAL_REDUCAO``).
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RTC_DATA_DIR = Path(__file__).resolve().parent / "rtc_data"

# IDs do tributo na tabela TRIBUTO do snapshot (V0059).
TBTO_ID_CBS = 2
TBTO_ID_IBS_UF = 3
TBTO_ID_IBS_MUN = 4

_table_cache: Dict[str, List[Dict[str, Any]]] = {}
_meta_cache: Dict[str, Dict[str, Any]] = {}


def _payload(nome: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads((RTC_DATA_DIR / f"{nome}.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - snapshot ausente/corrompido → fallback, nunca quebra
        return None


def load_table(nome: str) -> List[Dict[str, Any]]:
    """Linhas da tabela ``nome`` do snapshot (lista de dicts) ou ``[]`` em
    qualquer falha. Cache em memória — o arquivo é estático por versão."""
    if nome not in _table_cache:
        payload = _payload(nome)
        dados = (payload or {}).get("dados")
        _table_cache[nome] = dados if isinstance(dados, list) else []
        if payload is not None:
            _meta_cache[nome] = payload.get("_meta") or {}
    return _table_cache[nome]


def table_meta(nome: str) -> Dict[str, Any]:
    """``_meta`` de lastro do JSON (fonte, repo, commit, hashes, portaria)."""
    if nome not in _meta_cache:
        payload = _payload(nome)
        _meta_cache[nome] = (payload or {}).get("_meta") or {}
    return _meta_cache[nome]


def snapshot_provenance() -> Dict[str, Any]:
    """Procedência do snapshot (manifest ``_meta``): commit pinado, hashes
    da Portaria e versão da base — usado no lastro documental."""
    payload = _payload("manifest") or {}
    meta = dict(payload.get("_meta") or {})
    meta["total_tabelas"] = payload.get("total_tabelas")
    meta["total_linhas"] = payload.get("total_linhas")
    return meta


# =============================================================================
# G1 — Alíquota interna modal de ICMS por UF (tabela jurisdicional curada)
# =============================================================================
# Fonte: COMSEFAZ, quadro "Alíquotas modais praticadas 2022–2025" (vigência
# 2025). São as alíquotas MODAIS (mercadorias em geral) SEM o adicional de
# fundos estaduais de combate à pobreza (FCP/FECOEP/FUNDAP, +0 a 2 p.p.
# conforme o produto e o UF) — o adicional, quando incidente, é
# específico da mercadoria e fica a cargo de override manual.
# TO = 20% desde 01/04/2023 (Lei nº 4.141/2023, art. 27, II, da Lei nº
# 1.287/2001) — corrige o default legado de 17% no modo transição (§7-F2).
ICMS_UF_MODAL: Dict[str, float] = {
    "AC": 0.19, "AL": 0.19, "AM": 0.20, "AP": 0.18, "BA": 0.205, "CE": 0.20,
    "DF": 0.20, "ES": 0.17, "GO": 0.19, "MA": 0.23, "MG": 0.18, "MS": 0.17,
    "MT": 0.17, "PA": 0.19, "PB": 0.20, "PE": 0.205, "PI": 0.225, "PR": 0.195,
    "RJ": 0.20, "RN": 0.20, "RO": 0.195, "RR": 0.20, "RS": 0.17, "SC": 0.17,
    "SE": 0.19, "SP": 0.18, "TO": 0.20,
}
ICMS_UF_MODAL_FONTE = (
    "COMSEFAZ — 'Alíquotas modais praticadas' (vigência 2025); TO 20%: "
    "Lei nº 4.141/2023 (art. 27, II, Lei nº 1.287/2001). Adicional FCP/"
    "FECOEP por produto não incluído — override via aliquota_icms_vendas."
)


def aliquota_icms_modal_uf(uf: Optional[str], fallback: Optional[float] = None) -> Optional[float]:
    """Alíquota interna modal do ``uf`` (decimal). ``fallback`` quando a UF
    é desconhecida/ausente da tabela."""
    if not uf:
        return fallback
    return ICMS_UF_MODAL.get(str(uf).strip().upper(), fallback)


# =============================================================================
# Cronograma de transição do IVA dual — LC nº 214/2025, arts. 343-348
# =============================================================================
# 2026        : ano-teste — CBS 0,9% + IBS 0,1%, integralmente compensáveis
#               com PIS/COFINS e ICMS devidos (efeito líquido nulo).
# 2027-2028   : PIS/COFINS extintos; CBS na alíquota de referência menos
#               0,1 p.p. (art. 347); IBS 0,1% (0,05% UF + 0,05% município);
#               ICMS/ISS seguem integrais.
# 2029-2032   : ICMS/ISS reduzidos a 90% → 60% da alíquota (art. 344);
#               IBS sobe na razão inversa: 10% → 40% da referência.
# 2033+       : regime pleno — ICMS/ISS extintos; CBS+IBS na referência.
_TRANSICAO_RAMP_ICMS = {2029: 0.9, 2030: 0.8, 2031: 0.7, 2032: 0.6}
CBS_DESCONTO_TRANSICAO_PP = 0.001  # −0,1 p.p. na CBS de referência em 2027-28
IBS_TESTE_2027_28_UF = 0.0005   # 0,05% estadual
IBS_TESTE_2027_28_MUN = 0.0005  # 0,05% municipal (total IBS 0,1%)


def fase_transicao(ano: int) -> Dict[str, Any]:
    """Fase da transição LC 214 para o ano civil ``ano``.

    Retorna ``fase`` (rótulo), ``icms_fator`` (fração da alíquota interna
    de ICMS/ISS ainda vigente), ``pis_cofins_fator`` (1 até 2026; 0 a
    partir de 2027, extinção) e ``ibs_fator`` (fração da referência de IBS
    cobrada na rampa 2029-32; ``None`` fora dela).
    """
    if ano <= 2026:
        return {
            "fase": "ano_teste",
            "icms_fator": 1.0,
            "pis_cofins_fator": 1.0,
            "ibs_fator": None,
            "descricao": "Ano-teste: CBS 0,9% + IBS 0,1% compensáveis com PIS/COFINS e ICMS (efeito líquido nulo).",
        }
    if ano <= 2028:
        return {
            "fase": "cbs_plena_ibs_teste",
            "icms_fator": 1.0,
            "pis_cofins_fator": 0.0,
            "ibs_fator": None,
            "descricao": "PIS/COFINS extintos; CBS na referência −0,1 p.p.; IBS 0,1% (0,05% UF + 0,05% município); ICMS/ISS integrais.",
        }
    if ano <= 2032:
        icms_fator = _TRANSICAO_RAMP_ICMS[ano]
        return {
            "fase": "rampa_substituicao",
            "icms_fator": icms_fator,
            "pis_cofins_fator": 0.0,
            "ibs_fator": round(1.0 - icms_fator, 2),
            "descricao": "ICMS/ISS reduzem a {icms:.0%} da alíquota e IBS sobe a {ibs:.0%} da referência (rampa inversa).".format(
                icms=icms_fator, ibs=round(1.0 - icms_fator, 2)
            ),
        }
    return {
        "fase": "regime_pleno",
        "icms_fator": 0.0,
        "pis_cofins_fator": 0.0,
        "ibs_fator": 1.0,
        "descricao": "Regime pleno: ICMS/ISS extintos; CBS + IBS na alíquota de referência.",
    }


def aliquota_teste_2026() -> Dict[str, float]:
    """Alíquotas do ano-teste lidas da tabela ALIQUOTA_REFERENCIA do
    snapshot (vigência 2026): CBS 0,9%, IBS-UF 0,1%, IBS-Mun 0,0%.
    Fallback honesto aos valores legais se a tabela faltar."""
    valores = {"cbs": 0.009, "ibs_uf": 0.001, "ibs_mun": 0.0}
    for row in load_table("aliquota_referencia"):
        tbto, valor = row.get("ALRE_TBTO_ID"), row.get("ALRE_VALOR")
        if valor is None:
            continue
        if tbto == TBTO_ID_CBS:
            valores["cbs"] = float(valor) / 100.0
        elif tbto == TBTO_ID_IBS_UF:
            valores["ibs_uf"] = float(valor) / 100.0
        elif tbto == TBTO_ID_IBS_MUN:
            valores["ibs_mun"] = float(valor) / 100.0
    return valores


# =============================================================================
# Cenários da alíquota de referência (trava EC 132 / oficial / estresse)
# =============================================================================
ALIQUOTA_REFERENCIA_TRAVA = 0.265   # trava do ADCT art. 127 EC 132/2023
ALIQUOTA_REFERENCIA_ESTRESSE = 0.28  # cenário alto (estimativas ~27,9–28,1%)

CENARIOS_ALIQUOTA_IVA = ("trava_265", "oficial", "estresse_28", "manual")


def aliquota_iva_referencia(
    cenario: Optional[str],
    manual_ref: float,
) -> Tuple[float, str]:
    """Resolve a alíquota de referência total do IVA dual (CBS+IBSUF+IBSMun).

    Retorna ``(valor_decimal, fonte)``:
    - ``estresse_28`` → 28% (cenário alto);
    - ``manual`` → ``manual_ref`` (input ``aliquota_referencia_iva``);
    - ``oficial`` → tabelas oficiais do snapshot (ALIQUOTA_REFERENCIA/
      ALIQUOTA_PADRAO) quando vigentes — ainda só publicadas para o
      ano-teste 2026, que não é a referência plena: fallback a
      ``manual_ref`` com fonte honesta ``fallback_nao_fixada``;
    - ``trava_265`` (e qualquer outro valor) → 26,5% (trava do ADCT).
    """
    if cenario == "estresse_28":
        return ALIQUOTA_REFERENCIA_ESTRESSE, "estresse_28pct"
    if cenario == "manual":
        return manual_ref, "input_aliquota_referencia_iva"
    if cenario == "oficial":
        # A base oficial (V0059) só traz as alíquotas do ano-teste 2026 —
        # a referência plena 2027+ ainda não foi fixada por resolução
        # (previsão até 15/12/2026). Honestamente: sem fallback silencioso,
        # a fonte registra que se usou a trava legal.
        return manual_ref, "fallback_trava_ec132_referencia_nao_fixada"
    return ALIQUOTA_REFERENCIA_TRAVA, "trava_ec132_adct_art127"


# =============================================================================
# Jurisdição — código IBGE do município (tabela MUNICIPIO do snapshot)
# =============================================================================
def _chave_texto(txt: Optional[str]) -> str:
    nfkd = unicodedata.normalize("NFKD", (txt or "").strip().lower())
    return "".join(c for c in nfkd if c.isalnum())


def _uf_cd_por_sigla(uf: Optional[str]) -> Optional[int]:
    if not uf:
        return None
    alvo = str(uf).strip().upper()
    for row in load_table("uf"):
        if str(row.get("UF_SIGLA", "")).upper() == alvo:
            return row.get("UF_CD")
    return None


def resolver_codigo_ibge(municipio: Optional[str], uf: Optional[str]) -> Optional[int]:
    """Código IBGE do município via tabela MUNICIPIO do snapshot (5.572
    registros, oficial IBGE/RFB). ``None`` quando não resolve."""
    if not municipio:
        return None
    uf_cd = _uf_cd_por_sigla(uf)
    alvo = _chave_texto(municipio)
    candidato: Optional[int] = None
    for row in load_table("municipio"):
        if uf_cd is not None and row.get("MUNI_UF_CD") != uf_cd:
            continue
        if _chave_texto(str(row.get("MUNI_NOME", ""))) == alvo:
            return row.get("MUNI_CD")
        if candidato is None and alvo and alvo in _chave_texto(str(row.get("MUNI_NOME", ""))):
            candidato = row.get("MUNI_CD")
    # Match exato não achou: só usa prefixo quando a UF restringe a busca
    # (evita falso-positivo entre homônimos de UFs distintas).
    return candidato if uf_cd is not None else None


# =============================================================================
# Classificação tributária por NCM (G3) — NCM → cClassTrib → reduções
# =============================================================================
def _ncm_digitos(ncm: Optional[str]) -> Optional[str]:
    if not ncm:
        return None
    digitos = re.sub(r"\D", "", str(ncm))
    return digitos or None


def classificar_ncm(ncm: Optional[str]) -> Optional[Dict[str, Any]]:
    """Classificação tributária oficial do produto pelo NCM.

    Encadeia ``NCM_APLICAVEL`` (NCM → CLTR_ID, com casamento exato e, em
    seguida, maior prefixo — hierarquia TIPI), ``CLASSIFICACAO_TRIBUTARIA``
    (cClassTrib/CST/descrição/anexo), ``SITUACAO_TRIBUTARIA`` e
    ``PERCENTUAL_REDUCAO`` (redução por tributo, 0-100%).

    Retorna ``None`` quando o NCM não é informado ou não mapeia para
    nenhuma classificação — o chamador mantém a heurística por
    palavras-chave nesse caso (fallback honesto, sinalizado).
    """
    digitos = _ncm_digitos(ncm)
    if not digitos:
        return None
    aplicaveis = load_table("ncm_aplicavel")
    # Casamento exato dos 8 dígitos; senão maior prefixo cadastrado.
    match = [r for r in aplicaveis if str(r.get("NCMA_NCM_CD")) == digitos]
    if not match:
        prefixos = [
            r for r in aplicaveis
            if digitos.startswith(str(r.get("NCMA_NCM_CD") or ""))
        ]
        if prefixos:
            melhor = max(len(str(r["NCMA_NCM_CD"])) for r in prefixos)
            match = [r for r in prefixos if len(str(r["NCMA_NCM_CD"])) == melhor]
    if not match:
        return None
    ncma = max(match, key=lambda r: str(r.get("NCMA_INICIO_VIGENCIA") or ""))
    cltr_id = ncma.get("NCMA_CLTR_ID")
    cltr = next(
        (r for r in load_table("classificacao_tributaria") if r.get("CLTR_ID") == cltr_id),
        None,
    )
    if cltr is None:
        return None
    sitr = next(
        (r for r in load_table("situacao_tributaria") if r.get("SITR_ID") == cltr.get("CLTR_SITR_ID")),
        None,
    )
    reducoes = {"cbs": 0.0, "ibs_uf": 0.0, "ibs_mun": 0.0}
    for row in load_table("percentual_reducao"):
        if row.get("PERE_CLTR_ID") != cltr_id:
            continue
        valor = float(row.get("PERE_VALOR") or 0.0)
        if row.get("PERE_TBTO_ID") == TBTO_ID_CBS:
            reducoes["cbs"] = max(reducoes["cbs"], valor)
        elif row.get("PERE_TBTO_ID") == TBTO_ID_IBS_UF:
            reducoes["ibs_uf"] = max(reducoes["ibs_uf"], valor)
        elif row.get("PERE_TBTO_ID") == TBTO_ID_IBS_MUN:
            reducoes["ibs_mun"] = max(reducoes["ibs_mun"], valor)
    aliquota_zero = all(v >= 100.0 for v in reducoes.values())
    return {
        "ncm": digitos,
        "ncm_aplicavel_id": ncma.get("NCMA_ID"),
        "cltr_id": cltr_id,
        "cclasstrib": cltr.get("CLTR_CD"),
        "cst": (sitr or {}).get("SITR_CD"),
        "descricao": cltr.get("CLTR_DESCRICAO"),
        "anexo": cltr.get("CLTR_ANEXO"),
        "reducao_pct": reducoes,
        "aliquota_zero": aliquota_zero,
        "fonte": "snapshot_rfb_ncm_aplicavel",
    }


def reset_cache() -> None:
    """Limpa o cache de tabelas (testes / hot-reload do snapshot)."""
    _table_cache.clear()
    _meta_cache.clear()


# =============================================================================
# FILA-RTC-01 — Tabelas normativas bitemporais
# (viabilidade_graph.normative_tables, migration 016)
# =============================================================================
# Modelagem bitemporal: ``valid_at`` (tempo de vigência — quando a norma vale
# no mundo) × ``tx_at`` (tempo de transação — quando o registro entrou na
# base). A constraint EXCLUDE gist (chave, valid_at) rejeita vigências
# sobrepostas da mesma chave. ``normative_seed_rows()`` é a fonte única de
# verdade das linhas-semente — a migration 016 carrega exatamente estas
# linhas e o teste FILA-RTC-01 confere chave + payload_sha256 literais no SQL.
NORMATIVE_TABLE = "viabilidade_graph.normative_tables"

_PLANALTO_LCP214_URL = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm"
_PLANALTO_EC132_URL = (
    "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm"
)
_CONFAZ_ALIQUOTAS_URL = (
    "https://www.confaz.fazenda.gov.br/legislacao/aliquotas-e-diferencial-de-aliquotas-por-estados"
)
# Data-limite legal para fixação da alíquota de referência do IVA dual
# (LC 214/2025 — painel estimado até 15/12/2026): após ela, os parâmetros
# normativos marcados devem ser revalidados contra a fonte oficial.
REVALIDATE_REFERENCIA_IVA = "2026-12-15T00:00:00+00:00"


def _canon_payload(valor: Dict[str, Any]) -> str:
    """Serialização JSON canônica gravada na coluna ``valor`` (e hasheada em
    ``payload_sha256``): chaves ordenadas, separadores mínimos, UTF-8."""
    return json.dumps(valor, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def normative_payload_sha256(valor: Dict[str, Any]) -> str:
    """SHA-256 hex do payload canônico — integridade da linha normativa."""
    return hashlib.sha256(_canon_payload(valor).encode("utf-8")).hexdigest()


def _seed(
    chave: str,
    valor: Dict[str, Any],
    valid_from: str,
    valid_to: Optional[str],
    normative_act: str,
    source_url: str,
    revalidate_after: Optional[str],
) -> Dict[str, Any]:
    return {
        "chave": chave,
        "valor": valor,
        "valor_canon": _canon_payload(valor),
        "payload_sha256": normative_payload_sha256(valor),
        "valid_from": valid_from,
        "valid_to": valid_to,  # None → 'infinity' (vigência aberta)
        "normative_act": normative_act,
        "source_url": source_url,
        "revalidate_after": revalidate_after,
    }


def normative_seed_rows() -> List[Dict[str, Any]]:
    """Linhas-semente das tabelas normativas bitemporais.

    Cobre os parâmetros legais já modelados pelo motor: ano-teste 2026
    (CBS 0,9% / IBS-UF 0,1% / IBS-Mun 0,0%), desconto de −0,1 p.p. da CBS e
    IBS-teste 0,05%+0,05% em 2027-2028 (art. 347 LC 214/2025), rampa ICMS/ISS
    90%→60% em 2029-2032 e extinção 2033+ (art. 344), trava de referência
    26,5% (art. 127 ADCT EC 132/2023) e a alíquota modal de ICMS por UF
    (COMSEFAZ vigência 2025; TO com ato próprio — Lei nº 4.141/2023).
    """
    rows: List[Dict[str, Any]] = []
    act_ano_teste = (
        "EC nº 132/2023 (ADCT — ano-teste 2026) + LC nº 214/2025, arts. 343-348; "
        "LC nº 227/2026 — CBS 0,9% / IBS 0,1% integralmente compensáveis"
    )
    for sufixo, tributo, aliquota in (
        ("cbs", "CBS", 0.009),
        ("ibs_uf", "IBS-UF", 0.001),
        ("ibs_mun", "IBS-Mun", 0.0),
    ):
        rows.append(_seed(
            f"rtc.aliquota_teste_2026.{sufixo}",
            {"tributo": tributo, "aliquota": aliquota},
            "2026-01-01T00:00:00+00:00",
            "2027-01-01T00:00:00+00:00",
            act_ano_teste,
            _PLANALTO_LCP214_URL,
            REVALIDATE_REFERENCIA_IVA,
        ))
    rows.append(_seed(
        "rtc.cbs.desconto_transicao_2027_2028",
        {"tributo": "CBS", "desconto_pp": CBS_DESCONTO_TRANSICAO_PP},
        "2027-01-01T00:00:00+00:00",
        "2029-01-01T00:00:00+00:00",
        "LC nº 214/2025, art. 347 — CBS na alíquota de referência menos 0,1 p.p. em 2027-2028",
        _PLANALTO_LCP214_URL,
        REVALIDATE_REFERENCIA_IVA,
    ))
    for sufixo, tributo, aliquota in (
        ("ibs_uf", "IBS-UF", IBS_TESTE_2027_28_UF),
        ("ibs_mun", "IBS-Mun", IBS_TESTE_2027_28_MUN),
    ):
        rows.append(_seed(
            f"rtc.ibs_teste_2027_2028.{sufixo}",
            {"tributo": tributo, "aliquota": aliquota},
            "2027-01-01T00:00:00+00:00",
            "2029-01-01T00:00:00+00:00",
            "LC nº 214/2025, art. 347 — IBS 0,1% (0,05% UF + 0,05% município) em 2027-2028",
            _PLANALTO_LCP214_URL,
            REVALIDATE_REFERENCIA_IVA,
        ))
    # Rampa de substituição ICMS/ISS → IBS (art. 344 LC 214/2025).
    rampa = dict(_TRANSICAO_RAMP_ICMS)
    rampa[2033] = 0.0
    for ano, fator in sorted(rampa.items()):
        rows.append(_seed(
            f"rtc.transicao.icms_iss_fator.{ano}",
            {"tributo": "ICMS/ISS", "fator_vigente": fator},
            f"{ano}-01-01T00:00:00+00:00",
            None if ano == 2033 else f"{ano + 1}-01-01T00:00:00+00:00",
            "LC nº 214/2025, art. 344 — redução progressiva de ICMS/ISS (90%→60%) e extinção em 2033",
            _PLANALTO_LCP214_URL,
            None,
        ))
    rows.append(_seed(
        "rtc.iva_referencia.trava_ec132",
        {"aliquota_referencia_max": ALIQUOTA_REFERENCIA_TRAVA, "base": "ADCT art. 127"},
        "2027-01-01T00:00:00+00:00",
        None,
        "EC nº 132/2023, art. 127 do ADCT — trava de 26,5% da carga tributária de referência",
        _PLANALTO_EC132_URL,
        REVALIDATE_REFERENCIA_IVA,
    ))
    # Alíquota interna modal de ICMS por UF (tabela COMSEFAZ, vigência 2025).
    for uf, aliquota in sorted(ICMS_UF_MODAL.items()):
        eh_to = uf == "TO"
        rows.append(_seed(
            f"icms.modal_uf.{uf}",
            {"uf": uf, "aliquota_modal": aliquota},
            "2023-04-01T00:00:00+00:00" if eh_to else "2025-01-01T00:00:00+00:00",
            None,
            (
                "Lei nº 4.141/2023 (TO) — art. 27, II, da Lei nº 1.287/2001: modal 20%"
                if eh_to else
                "CONFAZ/COMSEFAZ — 'Alíquotas modais praticadas' (vigência 2025)"
            ),
            _CONFAZ_ALIQUOTAS_URL,
            "2027-01-01T00:00:00+00:00",
        ))
    return rows
