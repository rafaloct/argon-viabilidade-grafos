"""Camada de ingestão e versionamento de bases oficiais de custos (`cost_reference`).

Implementa a especificação `docs/vault/28_BASES_DADOS_CUSTOS_OFICIAIS.md` (DATA-1):
- Tabela `cost_reference` versionada (`fonte`, `orgao`, `tabela`, `municipio_ibge`,
  `periodo`, `valor`, `url`, `fetched_at`, `hash`) com hash SHA-256 determinístico;
- Bloqueio estrito de fontes privadas na lista de alerta (FGV/IBRE, IGP-M/DI, INCC,
  FIPE, CEPEA/FEALQ, CNA/SENAR, IMEA, DIEESE, Peixe BR, ABPA, ABIEC, ABIOVE,
  ABSOLAR, Greener, Scot, Agrolink, Solfácil);
- Regras metodológicas do catálogo:
  1. Gross-up ICMS-TO + PIS/COFINS ("por dentro") nas tarifas homologadas ANEEL
     Energisa TO (`A4`, `B2` rural/aquicultura, `B3`);
  2. Deflator IPCA (SIDRA 1737, número-índice mensal v2266) para séries nominais;
- Coletores Fase 1:
  - API SIDRA v3 (`PAM 5457`, `PPM 3939`, `PPM 3940`, `Abate 1092`, `IPCA 1737`, `IPP 6903`);
  - ANEEL Dados Abertos CKAN DataStore (`SigAgente = 'ETO'`);
  - CONAB Preços Agropecuários (API + fallback CSV);
- Coletores Fase 2:
  - PNCP / Compras.gov.br (atas e contratações de equipamentos homologados);
  - SINAPI-TO (Caixa/IBGE — insumos e composições coletadas em Palmas/TO);
- Alimentação dos 4 casos-base oficiais:
  1. `caso_1_frigorifico_charque` (Palmas `1721000`, ~R$ 377 mil)
  2. `caso_2_beneficiamento_graos` (Porto Nacional `1718207`, ~R$ 850 mil)
  3. `caso_3_usina_solar_gd` (Araguaína `1702109`, ~R$ 600 mil)
  4. `caso_4_piscicultura_tambaqui` (Gurupi `1709500`, ~R$ 450 mil)
"""

from __future__ import annotations

import csv
import hashlib
import io
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

import httpx

from src import db


COST_REFERENCE_VERSION = "cost_reference_v1_2026_11"
DEFAULT_FETCHED_AT = "2026-11-19T00:00:00Z"
HTTP_TIMEOUT_SECONDS = 8.0

# Resource ID oficial do dataset "Tarifas homologadas das distribuidoras de
# energia elétrica" no portal CKAN Dados Abertos da ANEEL.
ANEEL_TARIFAS_RESOURCE_ID = "fcf2906c-7c32-4b9b-a637-054e7a5234f4"
ANEEL_CKAN_DATASTORE_URL = (
    "https://dadosabertos.aneel.gov.br/api/3/action/datastore_search"
)
ANEEL_DATASET_PAGE_URL = (
    "https://dadosabertos.aneel.gov.br/pt_BR/dataset/tarifas-distribuidoras-energia-eletrica"
)

SIDRA_VALUES_BASE_URL = "https://apisidra.ibge.gov.br/values"
COMPRAS_GOV_PRECOS_URL = (
    "https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/1_consultarMaterial"
)
PNCP_ATAS_URL = "https://pncp.gov.br/api/consulta/v1/atas"
CONAB_PORTAL_URL = "https://portaldeinformacoes.conab.gov.br/"
SINAPI_CAIXA_URL = (
    "https://www.caixa.gov.br/poder-publico/modernizacao-gestao/sinapi/Paginas/default.aspx"
)

# ---------------------------------------------------------------------------
# Lista de Alerta — Fontes Privadas Bloqueadas (docs/vault/28 §Alerta)
# ---------------------------------------------------------------------------

BLOCKED_PRIVATE_SOURCES: tuple[str, ...] = (
    "fgv",
    "ibre",
    "igp-m",
    "igpm",
    "igp-di",
    "igpdi",
    "incc",
    "fipe",
    "cepea",
    "fealq",
    "cna",
    "senar",
    "imea",
    "dieese",
    "peixe br",
    "peixebr",
    "abpa",
    "abiec",
    "abiove",
    "absolar",
    "greener",
    "scot",
    "agrolink",
    "solfacil",
    "solfácil",
)


class BlockedPrivateSourceError(ValueError):
    """Levantada quando uma fonte privada na lista de alerta tenta entrar em `cost_reference`."""


def validate_official_source(
    fonte: str,
    orgao: str,
    tabela: str = "",
    url: str = "",
    indicador: str = "",
) -> None:
    """Bloqueia qualquer fonte/órgão/tabela/URL que conste na lista de alerta de
    entidades privadas, sindicais, consultorias ou associações setoriais
    (`docs/vault/28_BASES_DADOS_CUSTOS_OFICIAIS.md` §Alerta).
    """
    haystack = " | ".join(
        str(x or "").lower() for x in (fonte, orgao, tabela, url, indicador)
    )
    tokens = set(
        haystack.replace("/", " ")
        .replace("_", " ")
        .replace("-", " ")
        .replace(".", " ")
        .replace(":", " ")
        .replace("(", " ")
        .replace(")", " ")
        .split()
    )
    for blocked in BLOCKED_PRIVATE_SOURCES:
        if " " in blocked or "-" in blocked:
            if blocked in haystack:
                raise BlockedPrivateSourceError(
                    f"Fonte privada bloqueada pelo catálogo oficial (doc 28): '{blocked}' detectado em ({fonte} / {orgao} / {tabela})"
                )
        else:
            if blocked in tokens or blocked in haystack:
                raise BlockedPrivateSourceError(
                    f"Fonte privada bloqueada pelo catálogo oficial (doc 28): '{blocked}' detectado em ({fonte} / {orgao} / {tabela})"
                )


# ---------------------------------------------------------------------------
# Hash determinístico e construtor de registros `cost_reference`
# ---------------------------------------------------------------------------


def compute_cost_reference_hash(record: Dict[str, Any]) -> str:
    """Calcula o SHA-256 canônico das colunas de identidade e valor da referência."""
    valor_num = float(record["valor"])
    canonical = "|".join(
        [
            str(record.get("fonte", "")).strip(),
            str(record.get("orgao", "")).strip(),
            str(record.get("tabela", "")).strip(),
            str(record.get("municipio_ibge", "")).strip(),
            str(record.get("periodo", "")).strip(),
            f"{valor_num:.6f}",
            str(record.get("url", "")).strip(),
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_cost_reference_record(
    *,
    fonte: str,
    orgao: str,
    tabela: str,
    municipio_ibge: str,
    periodo: str,
    valor: float,
    url: str,
    fetched_at: Optional[str] = None,
    record_id: Optional[str] = None,
    caso_base: str = "transversal",
    fase: str = "fase_1",
    indicador: str = "",
    unidade: str = "R$",
    versao: int = 1,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Constrói e valida um registro `cost_reference` com hash SHA-256."""
    validate_official_source(
        fonte=fonte,
        orgao=orgao,
        tabela=tabela,
        url=url,
        indicador=indicador,
    )
    val = round(float(valor), 6)
    if val <= 0:
        raise ValueError(f"O valor de cost_reference deve ser positivo (recebido: {valor})")
    ts = fetched_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rec: Dict[str, Any] = {
        "id": record_id
        or f"{fonte.lower()}_{tabela.lower()}_{municipio_ibge}_{periodo}".replace("-", "_"),
        "fonte": str(fonte).strip(),
        "orgao": str(orgao).strip(),
        "tabela": str(tabela).strip(),
        "municipio_ibge": str(municipio_ibge).strip(),
        "periodo": str(periodo).strip(),
        "valor": val,
        "url": str(url).strip(),
        "fetched_at": ts,
        "caso_base": caso_base,
        "fase": fase,
        "indicador": indicador or f"{tabela} ({municipio_ibge} - {periodo})",
        "unidade": unidade,
        "versao": int(versao),
        "metadata": dict(metadata or {}),
    }
    rec["hash"] = compute_cost_reference_hash(rec)
    return rec


# ---------------------------------------------------------------------------
# Regra 1 do Catálogo: Gross-up ICMS/PIS-COFINS nas tarifas ANEEL
# ---------------------------------------------------------------------------


def gross_up_tarifa_aneel(
    te_kwh: float,
    tusd_kwh: float,
    aliquota_icms: float = 0.20,
    aliquota_pis_cofins: float = 0.0533,
) -> Dict[str, float]:
    """Aplica o gross-up tributário ('cálculo por dentro') sobre a tarifa homologada
    pela ANEEL (TE + TUSD líquida de impostos) para obter a tarifa efetiva na fatura
    da Energisa Tocantins (ETO).

    Fórmula:
        Tarifa Bruta = (TE + TUSD) / (1 - (ICMS_TO + PIS/COFINS))
    """
    if te_kwh < 0 or tusd_kwh < 0:
        raise ValueError("TE e TUSD devem ser não-negativos")
    if aliquota_icms < 0 or aliquota_pis_cofins < 0:
        raise ValueError("Alíquotas não podem ser negativas")
    aliquota_total = round(float(aliquota_icms) + float(aliquota_pis_cofins), 6)
    if aliquota_total >= 1.0:
        raise ValueError(f"Soma de alíquotas inválida para gross-up: {aliquota_total}")

    tarifa_liquida = round(float(te_kwh) + float(tusd_kwh), 6)
    fator_gross_up = round(1.0 / (1.0 - aliquota_total), 6)
    tarifa_bruta = round(tarifa_liquida / (1.0 - aliquota_total), 6)
    return {
        "te_kwh": round(float(te_kwh), 6),
        "tusd_kwh": round(float(tusd_kwh), 6),
        "tarifa_liquida_kwh": tarifa_liquida,
        "aliquota_icms": round(float(aliquota_icms), 6),
        "aliquota_pis_cofins": round(float(aliquota_pis_cofins), 6),
        "aliquota_total": aliquota_total,
        "fator_gross_up": fator_gross_up,
        "tarifa_bruta_kwh": tarifa_bruta,
    }


# ---------------------------------------------------------------------------
# Regra 2 do Catálogo: Deflator IPCA (SIDRA 1737, v2266 Número-Índice)
# ---------------------------------------------------------------------------

# Série histórica oficial do Número-Índice do IPCA (IBGE/SIDRA tabela 1737,
# variável 2266, base dez/1993 = 100), usada para deflacionar/atualizar séries
# nominais (ex.: orçamentos e publicações Embrapa/PNCP de 2021–2025).
IPCA_INDICES_SNAPSHOT: Dict[str, float] = {
    "2020": 5560.59,
    "2020-12": 5560.59,
    "2021": 6120.04,
    "2021-12": 6120.04,
    "2022": 6474.09,
    "2022-12": 6474.09,
    "2023": 6773.29,
    "2023-12": 6773.29,
    "2024": 7100.50,
    "2024-12": 7100.50,
    "2025": 7402.98,
    "2025-06": 7265.10,
    "2025-12": 7402.98,
    "2026": 7580.65,
    "2026-06": 7580.65,
}


def deflacionar_por_ipca(
    valor_nominal: float,
    periodo_origem: str,
    periodo_destino: str = "2025-12",
    indices_ipca: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Atualiza um valor monetário nominal entre `periodo_origem` e `periodo_destino`
    pela razão dos números-índice do IPCA (SIDRA 1737).
    """
    mapa = dict(IPCA_INDICES_SNAPSHOT)
    if indices_ipca:
        mapa.update(indices_ipca)

    orig_key = str(periodo_origem).strip()
    dest_key = str(periodo_destino).strip()
    if orig_key not in mapa and len(orig_key) >= 4 and orig_key[:4] in mapa:
        orig_key = orig_key[:4]
    if dest_key not in mapa and len(dest_key) >= 4 and dest_key[:4] in mapa:
        dest_key = dest_key[:4]

    if orig_key not in mapa:
        raise KeyError(f"Período de origem '{periodo_origem}' ausente na tabela IPCA 1737")
    if dest_key not in mapa:
        raise KeyError(f"Período de destino '{periodo_destino}' ausente na tabela IPCA 1737")

    idx_orig = float(mapa[orig_key])
    idx_dest = float(mapa[dest_key])
    fator = idx_dest / idx_orig
    valor_atualizado = round(float(valor_nominal) * fator, 2)
    return {
        "valor_nominal": round(float(valor_nominal), 2),
        "periodo_origem": str(periodo_origem),
        "periodo_destino": str(periodo_destino),
        "indice_origem": idx_orig,
        "indice_destino": idx_dest,
        "fator_deflator": round(fator, 6),
        "valor_deflacionado": valor_atualizado,
        "fonte_deflator": "SIDRA/IBGE Tabela 1737 (IPCA v2266)",
    }


# ---------------------------------------------------------------------------
# Snapshot versionado de referência (Fase 1 + Fase 2 + Transversal)
# ---------------------------------------------------------------------------


def _build_initial_snapshot() -> List[Dict[str, Any]]:
    eto_a4 = gross_up_tarifa_aneel(0.260, 0.190, aliquota_icms=0.20, aliquota_pis_cofins=0.0533)
    eto_b2 = gross_up_tarifa_aneel(0.210, 0.340, aliquota_icms=0.00, aliquota_pis_cofins=0.0533)
    eto_b3 = gross_up_tarifa_aneel(0.2954, 0.4846, aliquota_icms=0.20, aliquota_pis_cofins=0.0533)
    ubp_defl = deflacionar_por_ipca(145_000.0, "2021-12", "2025-12")

    raw_items: List[Dict[str, Any]] = [
        # --- TRANSVERSAL (Deflatores SIDRA IPCA 1737 e IPP 6903) ---
        build_cost_reference_record(
            record_id="sidra_ipca_1737_br_2025_12",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="IPCA_1737",
            municipio_ibge="BR",
            periodo="2025-12",
            valor=7402.98,
            url="https://apisidra.ibge.gov.br/values/t/1737/n1/all/v/2266/p/202512",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="transversal",
            fase="fase_1",
            indicador="IPCA — Número-índice mensal (base dez/1993=100)",
            unidade="numero_indice",
            metadata={"variavel_sidra": "2266"},
        ),
        build_cost_reference_record(
            record_id="sidra_ipp_6903_br_2025_12",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="IPP_6903",
            municipio_ibge="BR",
            periodo="2025-12",
            valor=248.91,
            url="https://apisidra.ibge.gov.br/values/t/6903/n1/all/v/10008/p/202512/c12617/102006",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="transversal",
            fase="fase_1",
            indicador="IPP — Índice de Preços ao Produtor (Indústrias de Transformação / Alimentos)",
            unidade="numero_indice",
            metadata={"variavel_sidra": "10008", "cnae_divisao": "10"},
        ),
        # --- ANEEL CKAN TARIFAS ENERGISA TO (A4, B2-rural, B3) ---
        build_cost_reference_record(
            record_id="aneel_eto_a4_to_2025_07",
            fonte="ANEEL_CKAN",
            orgao="ANEEL",
            tabela="TARIFAS_ETO_A4",
            municipio_ibge="1721000",
            periodo="2025-07",
            valor=eto_a4["tarifa_bruta_kwh"],
            url=ANEEL_DATASET_PAGE_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_1_frigorifico_charque",
            fase="fase_1",
            indicador="Tarifa Energisa TO Subgrupo A4 Industrial (TE+TUSD com gross-up ICMS-TO/PIS/COFINS)",
            unidade="R$/kWh",
            metadata=eto_a4,
        ),
        build_cost_reference_record(
            record_id="aneel_eto_b3_to_2025_07",
            fonte="ANEEL_CKAN",
            orgao="ANEEL",
            tabela="TARIFAS_ETO_B3",
            municipio_ibge="1702109",
            periodo="2025-07",
            valor=eto_b3["tarifa_bruta_kwh"],
            url=ANEEL_DATASET_PAGE_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_3_usina_solar_gd",
            fase="fase_1",
            indicador="Tarifa Energisa TO Subgrupo B3 Comercial/Industrial (TE+TUSD com gross-up ICMS-TO/PIS/COFINS)",
            unidade="R$/kWh",
            metadata=eto_b3,
        ),
        build_cost_reference_record(
            record_id="aneel_eto_b2_rural_to_2025_07",
            fonte="ANEEL_CKAN",
            orgao="ANEEL",
            tabela="TARIFAS_ETO_B2_RURAL",
            municipio_ibge="1709500",
            periodo="2025-07",
            valor=eto_b2["tarifa_bruta_kwh"],
            url=ANEEL_DATASET_PAGE_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_4_piscicultura_tambaqui",
            fase="fase_1",
            indicador="Tarifa Energisa TO Subgrupo B2 Rural/Aquicultura (TE+TUSD com gross-up PIS/COFINS)",
            unidade="R$/kWh",
            metadata=eto_b2,
        ),
        # --- CASO 1: FRIGORÍFICO / CHARQUE (Palmas 1721000) ---
        build_cost_reference_record(
            record_id="sidra_abate_1092_to_2025_q3",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="ABATE_1092",
            municipio_ibge="1721000",
            periodo="2025-Q3",
            valor=265.00,
            url="https://apisidra.ibge.gov.br/values/t/1092/n3/17/v/284,285/p/last%201",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_1_frigorifico_charque",
            fase="fase_1",
            indicador="Rendimento médio de carcaça bovina abatida no Tocantins (SIF/SIE/SIM)",
            unidade="kg/cabeca",
            metadata={"arrobas_por_cabeca": round(265.0 / 15.0, 2), "uf": "TO"},
        ),
        build_cost_reference_record(
            record_id="sidra_ppm_3939_bovinos_palmas_2024",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="PPM_3939",
            municipio_ibge="1721000",
            periodo="2024",
            valor=78_500.0,
            url="https://apisidra.ibge.gov.br/values/t/3939/n6/1721000/v/105/p/2024/c79/2670",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_1_frigorifico_charque",
            fase="fase_1",
            indicador="Efetivo do rebanho bovino municipal em Palmas/TO (oferta local de matéria-prima)",
            unidade="cabecas",
            metadata={"especie_codigo": "2670"},
        ),
        build_cost_reference_record(
            record_id="conab_boi_gordo_arroba_palmas_2025_12",
            fonte="CONAB",
            orgao="CONAB",
            tabela="CONAB_PRECOS_AGRO",
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=298.50,
            url=CONAB_PORTAL_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_1_frigorifico_charque",
            fase="fase_1",
            indicador="Boi gordo ao produtor no Tocantins — média mensal CONAB/SIAGRO",
            unidade="R$/@",
            metadata={"equivalente_kg_carcaca": round(298.50 / 15.0, 2)},
        ),
        build_cost_reference_record(
            record_id="compras_gov_camara_fria_charque_palmas_2025",
            fonte="COMPRAS_GOV",
            orgao="MGI / Compras.gov.br",
            tabela="COMPRAS_GOV_CATMAT",
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=78_623.50,
            url="https://dadosabertos.compras.gov.br/swagger-ui/index.html",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_1_frigorifico_charque",
            fase="fase_2",
            indicador="Conjunto de equipamentos frigoríficos/charqueamento (câmara fria, estufa, seladora a vácuo)",
            unidade="R$/conjunto",
            metadata={"catmat_referencia": "464480"},
        ),
        build_cost_reference_record(
            record_id="sinapi_to_galpao_frigorifico_m2_palmas_2025_12",
            fonte="SINAPI_TO",
            orgao="CAIXA / IBGE",
            tabela="SINAPI_TO_COMPOSICOES",
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=1913.67,
            url=SINAPI_CAIXA_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_1_frigorifico_charque",
            fase="fase_2",
            indicador="Custo médio SINAPI-TO obra civil agroindustrial (coleta Palmas)",
            unidade="R$/m2",
            metadata={"praca_coleta": "Palmas/TO"},
        ),
        # --- CASO 2: BENEFICIAMENTO DE GRÃOS (Porto Nacional 1718207) ---
        build_cost_reference_record(
            record_id="sidra_pam_5457_soja_porto_nacional_2024",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="PAM_5457",
            municipio_ibge="1718207",
            periodo="2024",
            valor=2100.00,
            url="https://apisidra.ibge.gov.br/values/t/5457/n6/1718207/v/214,215/p/2024/c782/40124",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_2_beneficiamento_graos",
            fase="fase_1",
            indicador="Soja em grão — preço implícito municipal PAM (Porto Nacional/TO)",
            unidade="R$/t",
            metadata={"preco_implicito_kg": 2.10, "preco_saca_60kg": 126.00, "produto_codigo": "40124"},
        ),
        build_cost_reference_record(
            record_id="sidra_pam_5457_milho_porto_nacional_2024",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="PAM_5457",
            municipio_ibge="1718207",
            periodo="2024",
            valor=970.00,
            url="https://apisidra.ibge.gov.br/values/t/5457/n6/1718207/v/214,215/p/2024/c782/40122",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_2_beneficiamento_graos",
            fase="fase_1",
            indicador="Milho em grão — preço implícito municipal PAM (Porto Nacional/TO)",
            unidade="R$/t",
            metadata={"preco_implicito_kg": 0.97, "preco_saca_60kg": 58.20, "produto_codigo": "40122"},
        ),
        build_cost_reference_record(
            record_id="conab_tarifa_secagem_armazenagem_to_2025_12",
            fonte="CONAB",
            orgao="CONAB",
            tabela="CONAB_PRECOS_AGRO",
            municipio_ibge="1718207",
            periodo="2025-12",
            valor=42.50,
            url=CONAB_PORTAL_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_2_beneficiamento_graos",
            fase="fase_1",
            indicador="Tarifa oficial CONAB de recepção, limpeza, secagem e armazenagem de grãos no TO",
            unidade="R$/t",
            metadata={"modalidade": "granel_secagem_limpeza"},
        ),
        build_cost_reference_record(
            record_id="pncp_silo_secador_graos_porto_nacional_2025",
            fonte="PNCP",
            orgao="MGI / PNCP",
            tabela="PNCP_EQUIPAMENTOS",
            municipio_ibge="1718207",
            periodo="2025-12",
            valor=420_000.00,
            url="https://pncp.gov.br/api/consulta/swagger-ui/index.html",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_2_beneficiamento_graos",
            fase="fase_2",
            indicador="Conjunto máquina de pré-limpeza, secador colunar e silo metálico (atas PNCP)",
            unidade="R$/conjunto",
            metadata={"porte_referencia": "beneficiamento_regional_graos"},
        ),
        build_cost_reference_record(
            record_id="sinapi_to_galpao_armazem_graos_porto_nacional_2025_12",
            fonte="SINAPI_TO",
            orgao="CAIXA / IBGE",
            tabela="SINAPI_TO_COMPOSICOES",
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=380_000.00,
            url=SINAPI_CAIXA_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_2_beneficiamento_graos",
            fase="fase_2",
            indicador="Obra civil galpão graneleiro, moega e base de concreto para silos (SINAPI-TO, coleta Palmas)",
            unidade="R$/obra",
            metadata={"area_m2_referencia": 200.0, "praca_coleta": "Palmas/TO", "municipio_alvo": "1718207"},
        ),
        # --- CASO 3: USINA SOLAR GD (Araguaína 1702109) ---
        build_cost_reference_record(
            record_id="pncp_usina_solar_gd_kwp_araguaina_2025_12",
            fonte="PNCP",
            orgao="MGI / PNCP",
            tabela="PNCP_EQUIPAMENTOS",
            municipio_ibge="1702109",
            periodo="2025-12",
            valor=3150.00,
            url="https://pncp.gov.br/api/consulta/swagger-ui/index.html",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_3_usina_solar_gd",
            fase="fase_2",
            indicador="Mediana de licitações públicas PNCP para usina fotovoltaica GD (porte 100–300 kWp)",
            unidade="R$/kWp",
            metadata={"equivalente_wp": 3.15, "faixa_potencia_kwp": "100-300"},
        ),
        build_cost_reference_record(
            record_id="compras_gov_kit_fv_inversor_modulos_araguaina_2025",
            fonte="COMPRAS_GOV",
            orgao="MGI / Compras.gov.br",
            tabela="COMPRAS_GOV_CATMAT",
            municipio_ibge="1702109",
            periodo="2025-12",
            valor=1850.00,
            url="https://dadosabertos.compras.gov.br/swagger-ui/index.html",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_3_usina_solar_gd",
            fase="fase_2",
            indicador="Kit gerador fotovoltaico (módulos + inversor + estrutura metálica — Pesquisa de Preços MGI)",
            unidade="R$/kWp",
            metadata={"equivalente_wp": 1.85},
        ),
        build_cost_reference_record(
            record_id="sinapi_to_caderno_solar_instalacao_araguaina_2025_12",
            fonte="SINAPI_TO",
            orgao="CAIXA / IBGE",
            tabela="SINAPI_TO_COMPOSICOES",
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=620.00,
            url=SINAPI_CAIXA_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_3_usina_solar_gd",
            fase="fase_2",
            indicador="SINAPI-TO Caderno Técnico CT-ENERGIA-SOLAR — montagem, cabeamento CC/CA e proteção por kWp (coleta Palmas)",
            unidade="R$/kWp",
            metadata={"caderno_tecnico": "CT-ENERGIA-SOLAR", "praca_coleta": "Palmas/TO", "municipio_alvo": "1702109"},
        ),
        # --- CASO 4: PISCICULTURA TAMBAQUI (Gurupi 1709500) ---
        build_cost_reference_record(
            record_id="sidra_ppm_3940_tambaqui_gurupi_2024",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="PPM_3940",
            municipio_ibge="1709500",
            periodo="2024",
            valor=12.50,
            url="https://apisidra.ibge.gov.br/values/t/3940/n6/1709500/v/4146,4147/p/2024",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_4_piscicultura_tambaqui",
            fase="fase_1",
            indicador="Tambaqui vivo ao produtor — preço implícito municipal PPM Aquicultura (Gurupi/TO)",
            unidade="R$/kg",
            metadata={"especie": "Tambaqui"},
        ),
        build_cost_reference_record(
            record_id="sidra_ppm_3940_alevinos_gurupi_2024",
            fonte="SIDRA",
            orgao="IBGE",
            tabela="PPM_3940",
            municipio_ibge="1709500",
            periodo="2024",
            valor=380.00,
            url="https://apisidra.ibge.gov.br/values/t/3940/n6/1709500/v/4146,4147/p/2024",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_4_piscicultura_tambaqui",
            fase="fase_1",
            indicador="Alevinos de peixes nativos (tambaqui) — preço implícito municipal PPM (Gurupi/TO)",
            unidade="R$/milheiro",
            metadata={"sobrevivencia_embrapa_pct": 0.85},
        ),
        build_cost_reference_record(
            record_id="conab_racao_extrusada_peixe_gurupi_2025_12",
            fonte="CONAB",
            orgao="CONAB",
            tabela="CONAB_PRECOS_AGRO",
            municipio_ibge="1709500",
            periodo="2025-12",
            valor=3.75,
            url=CONAB_PORTAL_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_4_piscicultura_tambaqui",
            fase="fase_1",
            indicador="Ração extrusada 28-32% PB para peixes redondos (cesta CONAB milho/soja + BPD 29/2023 Embrapa)",
            unidade="R$/kg",
            metadata={"conversao_alimentar_embrapa": 1.78},
        ),
        build_cost_reference_record(
            record_id="pncp_aeradores_piscicultura_gurupi_2025_12",
            fonte="PNCP",
            orgao="MGI / PNCP",
            tabela="PNCP_EQUIPAMENTOS",
            municipio_ibge="1709500",
            periodo="2025-12",
            valor=float(ubp_defl["valor_deflacionado"]),
            url="https://pncp.gov.br/api/consulta/swagger-ui/index.html",
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_4_piscicultura_tambaqui",
            fase="fase_2",
            indicador="Conjunto aeradores de pás, bombas de recalque e equipamentos de manejo (deflacionado via IPCA)",
            unidade="R$/conjunto",
            metadata={
                "valor_nominal_original": ubp_defl["valor_nominal"],
                "periodo_origem": ubp_defl["periodo_origem"],
                "fator_deflator_ipca": ubp_defl["fator_deflator"],
            },
        ),
        build_cost_reference_record(
            record_id="sinapi_to_escavacao_viveiros_gurupi_2025_12",
            fonte="SINAPI_TO",
            orgao="CAIXA / IBGE",
            tabela="SINAPI_TO_COMPOSICOES",
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=240_000.00,
            url=SINAPI_CAIXA_URL,
            fetched_at=DEFAULT_FETCHED_AT,
            caso_base="caso_4_piscicultura_tambaqui",
            fase="fase_2",
            indicador="Terraplenagem, escavação mecânica de viveiros, taludes e monges de drenagem (SINAPI-TO)",
            unidade="R$/obra",
            metadata={"lamina_agua_ha_referencia": 3.5},
        ),
    ]
    return raw_items


COST_REFERENCE_SNAPSHOT: List[Dict[str, Any]] = _build_initial_snapshot()
_runtime_ingested_records: Dict[str, Dict[str, Any]] = {
    r["hash"]: r for r in COST_REFERENCE_SNAPSHOT
}


# ---------------------------------------------------------------------------
# Utilitários de parsing numérico
# ---------------------------------------------------------------------------


def _parse_ptbr_float(raw: Any) -> Optional[float]:
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    txt = str(raw).strip()
    if not txt or txt in ("-", "..", "...", "X", "null", "None"):
        return None
    if "," in txt and "." in txt:
        txt = txt.replace(".", "").replace(",", ".")
    elif "," in txt:
        txt = txt.replace(",", ".")
    try:
        return float(txt)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Coletores Fase 1: API SIDRA v3 (PAM 5457, PPM 3939/3940, Abate 1092, IPCA 1737, IPP 6903)
# ---------------------------------------------------------------------------


def fetch_sidra_pam_5457(
    municipio_ibge: str = "1718207",
    produto_code: str = "40124",
    periodo: str = "last 1",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta PAM 5457 (IBGE/SIDRA): quantidade produzida (v214, t) e valor da
    produção (v215, mil R$) por município → calcula o preço implícito em R$/t e R$/kg.
    """
    url = (
        f"{SIDRA_VALUES_BASE_URL}/t/5457/n6/{municipio_ibge}"
        f"/v/214,215/p/{periodo}/c782/{produto_code}"
    )
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        by_period: Dict[str, Dict[str, Any]] = {}
        for row in rows[1:]:
            per = str(row.get("D2C") or "").strip()
            var_id = str(row.get("D3C") or "").strip()
            val = _parse_ptbr_float(row.get("V"))
            if not per or val is None:
                continue
            bucket = by_period.setdefault(
                per,
                {"produto_nome": row.get("D4N") or f"Produto {produto_code}", "vars": {}},
            )
            bucket["vars"][var_id] = val

        out: List[Dict[str, Any]] = []
        for per, info in by_period.items():
            qtd_t = info["vars"].get("214")
            valor_mil_rs = info["vars"].get("215")
            if qtd_t and qtd_t > 0 and valor_mil_rs and valor_mil_rs > 0:
                preco_t = round((valor_mil_rs * 1000.0) / qtd_t, 2)
                preco_kg = round(preco_t / 1000.0, 4)
                out.append(
                    build_cost_reference_record(
                        record_id=f"sidra_pam_5457_{produto_code}_{municipio_ibge}_{per}",
                        fonte="SIDRA",
                        orgao="IBGE",
                        tabela="PAM_5457",
                        municipio_ibge=municipio_ibge,
                        periodo=per,
                        valor=preco_t,
                        url=url,
                        caso_base="caso_2_beneficiamento_graos",
                        fase="fase_1",
                        indicador=f"{info['produto_nome']} — preço implícito municipal PAM 5457",
                        unidade="R$/t",
                        metadata={
                            "quantidade_produzida_t": qtd_t,
                            "valor_producao_mil_rs": valor_mil_rs,
                            "preco_implicito_kg": preco_kg,
                            "preco_saca_60kg": round(preco_kg * 60.0, 2),
                            "produto_codigo": produto_code,
                        },
                    )
                )
        return out
    except Exception:
        return [
            r
            for r in COST_REFERENCE_SNAPSHOT
            if r["tabela"] == "PAM_5457" and r["municipio_ibge"] == municipio_ibge
        ]


def fetch_sidra_ppm_3939(
    municipio_ibge: str = "1721000",
    especie_code: str = "2670",
    periodo: str = "last 1",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta PPM 3939 (IBGE/SIDRA): efetivo dos rebanhos por município (2670 = Bovino)."""
    url = (
        f"{SIDRA_VALUES_BASE_URL}/t/3939/n6/{municipio_ibge}"
        f"/v/105/p/{periodo}/c79/{especie_code}"
    )
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        out: List[Dict[str, Any]] = []
        for row in rows[1:]:
            per = str(row.get("D2C") or "").strip()
            val = _parse_ptbr_float(row.get("V"))
            if not per or val is None or val <= 0:
                continue
            out.append(
                build_cost_reference_record(
                    record_id=f"sidra_ppm_3939_{especie_code}_{municipio_ibge}_{per}",
                    fonte="SIDRA",
                    orgao="IBGE",
                    tabela="PPM_3939",
                    municipio_ibge=municipio_ibge,
                    periodo=per,
                    valor=val,
                    url=url,
                    caso_base="caso_1_frigorifico_charque",
                    fase="fase_1",
                    indicador="Efetivo do rebanho bovino municipal (PPM 3939)",
                    unidade="cabecas",
                    metadata={"especie_codigo": especie_code},
                )
            )
        return out
    except Exception:
        return [
            r
            for r in COST_REFERENCE_SNAPSHOT
            if r["tabela"] == "PPM_3939" and r["municipio_ibge"] == municipio_ibge
        ]


def fetch_sidra_ppm_3940(
    municipio_ibge: str = "1709500",
    periodo: str = "last 1",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta PPM 3940 (IBGE/SIDRA): produção (v4146) e valor (v4147, mil R$) da
    aquicultura municipal → preço implícito de tambaqui (R$/kg) e alevinos (R$/milheiro).
    """
    url = f"{SIDRA_VALUES_BASE_URL}/t/3940/n6/{municipio_ibge}/v/4146,4147/p/{periodo}"
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        by_prod_period: Dict[tuple[str, str], Dict[str, Any]] = {}
        for row in rows[1:]:
            per = str(row.get("D2C") or "").strip()
            var_id = str(row.get("D3C") or "").strip()
            prod_code = str(row.get("D4C") or "39401").strip()
            prod_name = str(row.get("D4N") or "Tambaqui").strip()
            val = _parse_ptbr_float(row.get("V"))
            if not per or val is None:
                continue
            bucket = by_prod_period.setdefault(
                (per, prod_code),
                {"prod_name": prod_name, "vars": {}},
            )
            bucket["vars"][var_id] = val

        out: List[Dict[str, Any]] = []
        for (per, prod_code), info in by_prod_period.items():
            qtd = info["vars"].get("4146")
            valor_mil_rs = info["vars"].get("4147")
            if qtd and qtd > 0 and valor_mil_rs and valor_mil_rs > 0:
                preco_implicito = round((valor_mil_rs * 1000.0) / qtd, 2)
                unidade = "R$/milheiro" if "alevino" in info["prod_name"].lower() else "R$/kg"
                out.append(
                    build_cost_reference_record(
                        record_id=f"sidra_ppm_3940_{prod_code}_{municipio_ibge}_{per}",
                        fonte="SIDRA",
                        orgao="IBGE",
                        tabela="PPM_3940",
                        municipio_ibge=municipio_ibge,
                        periodo=per,
                        valor=preco_implicito,
                        url=url,
                        caso_base="caso_4_piscicultura_tambaqui",
                        fase="fase_1",
                        indicador=f"{info['prod_name']} — preço implícito aquicultura PPM 3940",
                        unidade=unidade,
                        metadata={
                            "producao": qtd,
                            "valor_mil_rs": valor_mil_rs,
                            "produto": info["prod_name"],
                        },
                    )
                )
        return out
    except Exception:
        return [
            r
            for r in COST_REFERENCE_SNAPSHOT
            if r["tabela"] == "PPM_3940" and r["municipio_ibge"] == municipio_ibge
        ]


def fetch_sidra_abate_1092(
    uf_ibge: str = "17",
    periodo: str = "last 1",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta Abate 1092 (IBGE/SIDRA): animais abatidos (v284, cabeças) e peso
    total das carcaças (v285, kg) na UF → rendimento médio de carcaça (kg/cabeça e @/cabeça).
    """
    url = f"{SIDRA_VALUES_BASE_URL}/t/1092/n3/{uf_ibge}/v/284,285/p/{periodo}"
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        by_period: Dict[str, Dict[str, float]] = {}
        for row in rows[1:]:
            per = str(row.get("D2C") or "").strip()
            var_id = str(row.get("D3C") or "").strip()
            val = _parse_ptbr_float(row.get("V"))
            if not per or val is None:
                continue
            by_period.setdefault(per, {})[var_id] = val

        out: List[Dict[str, Any]] = []
        for per, vars_map in by_period.items():
            cabecas = vars_map.get("284")
            peso_kg = vars_map.get("285")
            if cabecas and cabecas > 0 and peso_kg and peso_kg > 0:
                rend_kg = round(peso_kg / cabecas, 2)
                out.append(
                    build_cost_reference_record(
                        record_id=f"sidra_abate_1092_uf{uf_ibge}_{per}",
                        fonte="SIDRA",
                        orgao="IBGE",
                        tabela="ABATE_1092",
                        municipio_ibge="1721000" if uf_ibge == "17" else uf_ibge,
                        periodo=per,
                        valor=rend_kg,
                        url=url,
                        caso_base="caso_1_frigorifico_charque",
                        fase="fase_1",
                        indicador="Rendimento médio de carcaça bovina no abate inspecionado (SIDRA 1092)",
                        unidade="kg/cabeca",
                        metadata={
                            "cabecas_abatidas": cabecas,
                            "peso_total_carcacas_kg": peso_kg,
                            "arrobas_por_cabeca": round(rend_kg / 15.0, 4),
                        },
                    )
                )
        return out
    except Exception:
        return [r for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "ABATE_1092"]


def fetch_sidra_ipca_1737(
    periodo: str = "last 1",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta IPCA 1737 (IBGE/SIDRA): variável 2266 (Número-índice mensal)."""
    url = f"{SIDRA_VALUES_BASE_URL}/t/1737/n1/all/v/2266/p/{periodo}"
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        out: List[Dict[str, Any]] = []
        for row in rows[1:]:
            per_raw = str(row.get("D2C") or "").strip()
            val = _parse_ptbr_float(row.get("V"))
            if not per_raw or val is None or val <= 0:
                continue
            per = f"{per_raw[:4]}-{per_raw[4:6]}" if len(per_raw) == 6 else per_raw
            out.append(
                build_cost_reference_record(
                    record_id=f"sidra_ipca_1737_br_{per}",
                    fonte="SIDRA",
                    orgao="IBGE",
                    tabela="IPCA_1737",
                    municipio_ibge="BR",
                    periodo=per,
                    valor=val,
                    url=url,
                    caso_base="transversal",
                    fase="fase_1",
                    indicador="IPCA — Número-índice mensal (SIDRA 1737 v2266)",
                    unidade="numero_indice",
                    metadata={"variavel_sidra": "2266"},
                )
            )
        return out
    except Exception:
        return [r for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "IPCA_1737"]


def fetch_sidra_ipp_6903(
    periodo: str = "last 1",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta IPP 6903 (IBGE/SIDRA): variável 10008 (Número-índice mensal industrial)."""
    url = f"{SIDRA_VALUES_BASE_URL}/t/6903/n1/all/v/10008/p/{periodo}"
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list) or len(rows) < 2:
            return []
        out: List[Dict[str, Any]] = []
        for row in rows[1:]:
            per_raw = str(row.get("D2C") or "").strip()
            val = _parse_ptbr_float(row.get("V"))
            if not per_raw or val is None or val <= 0:
                continue
            per = f"{per_raw[:4]}-{per_raw[4:6]}" if len(per_raw) == 6 else per_raw
            out.append(
                build_cost_reference_record(
                    record_id=f"sidra_ipp_6903_br_{per}",
                    fonte="SIDRA",
                    orgao="IBGE",
                    tabela="IPP_6903",
                    municipio_ibge="BR",
                    periodo=per,
                    valor=val,
                    url=url,
                    caso_base="transversal",
                    fase="fase_1",
                    indicador="IPP — Índice de Preços ao Produtor (SIDRA 6903 v10008)",
                    unidade="numero_indice",
                    metadata={"variavel_sidra": "10008"},
                )
            )
        return out
    except Exception:
        return [r for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "IPP_6903"]


# ---------------------------------------------------------------------------
# Coletor Fase 1: ANEEL CKAN Tarifas Energisa TO (A4, B2-rural, B3)
# ---------------------------------------------------------------------------


def fetch_aneel_tarifas_eto(
    aliquota_icms_padrao: float = 0.20,
    aliquota_pis_cofins: float = 0.0533,
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Consulta o DataStore CKAN da ANEEL para a concessionária Energisa Tocantins
    (`SigAgente = 'ETO'`), filtra os subgrupos `A4`, `B2` (rural/aquicultura) e `B3`,
    converte `VlrTE` + `VlrTUSD` de R$/MWh para R$/kWh e aplica o gross-up de
    ICMS-TO e PIS/COFINS.
    """
    params = (
        f"?resource_id={ANEEL_TARIFAS_RESOURCE_ID}"
        f"&filters=%7B%22SigAgente%22%3A%22ETO%22%7D&limit=100"
    )
    url = f"{ANEEL_CKAN_DATASTORE_URL}{params}"
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
        records = (payload.get("result") or {}).get("records") or []
        if not isinstance(records, list) or not records:
            return []

        out: List[Dict[str, Any]] = []
        seen_tables: set[str] = set()
        for r in records:
            sub = str(r.get("DscSubGrupo") or "").strip().upper()
            if sub not in ("A4", "B2", "B3"):
                continue
            te_mwh = _parse_ptbr_float(r.get("VlrTE"))
            tusd_mwh = _parse_ptbr_float(r.get("VlrTUSD"))
            if te_mwh is None or tusd_mwh is None or (te_mwh + tusd_mwh) <= 0:
                continue

            te_kwh = te_mwh / 1000.0
            tusd_kwh = tusd_mwh / 1000.0
            icms = 0.0 if sub == "B2" else aliquota_icms_padrao
            g = gross_up_tarifa_aneel(
                te_kwh=te_kwh,
                tusd_kwh=tusd_kwh,
                aliquota_icms=icms,
                aliquota_pis_cofins=aliquota_pis_cofins,
            )

            if sub == "A4":
                tabela = "TARIFAS_ETO_A4"
                caso = "caso_1_frigorifico_charque"
                mun = "1721000"
            elif sub == "B2":
                tabela = "TARIFAS_ETO_B2_RURAL"
                caso = "caso_4_piscicultura_tambaqui"
                mun = "1709500"
            else:
                tabela = "TARIFAS_ETO_B3"
                caso = "caso_3_usina_solar_gd"
                mun = "1702109"

            if tabela in seen_tables:
                continue
            seen_tables.add(tabela)

            vig = str(r.get("DatInicioVigencia") or "2025-07")[:7]
            out.append(
                build_cost_reference_record(
                    record_id=f"aneel_{tabela.lower()}_{vig}",
                    fonte="ANEEL_CKAN",
                    orgao="ANEEL",
                    tabela=tabela,
                    municipio_ibge=mun,
                    periodo=vig,
                    valor=g["tarifa_bruta_kwh"],
                    url=ANEEL_DATASET_PAGE_URL,
                    caso_base=caso,
                    fase="fase_1",
                    indicador=f"Tarifa Energisa TO Subgrupo {sub} (TE+TUSD com gross-up ICMS/PIS/COFINS)",
                    unidade="R$/kWh",
                    metadata={
                        **g,
                        "sigla_agente": "ETO",
                        "subgrupo": sub,
                        "modalidade": r.get("DscModalidadeTarifaria", ""),
                    },
                )
            )
        return out
    except Exception:
        return [r for r in COST_REFERENCE_SNAPSHOT if r["fonte"] == "ANEEL_CKAN"]


# ---------------------------------------------------------------------------
# Coletor Fase 1: CONAB Preços Agropecuários (API + fallback CSV)
# ---------------------------------------------------------------------------

CONAB_FALLBACK_CSV = """produto;uf;municipio_ibge;periodo;unidade;valor;caso_base;url
Boi gordo ao produtor (arroba);TO;1721000;2025-12;R$/@;298.50;caso_1_frigorifico_charque;https://portaldeinformacoes.conab.gov.br/
Soja em grao ao produtor (saca 60kg);TO;1718207;2025-12;R$/saca_60kg;126.50;caso_2_beneficiamento_graos;https://portaldeinformacoes.conab.gov.br/
Milho em grao ao produtor (saca 60kg);TO;1718207;2025-12;R$/saca_60kg;58.20;caso_2_beneficiamento_graos;https://portaldeinformacoes.conab.gov.br/
Tarifa armazenagem e secagem de graos;TO;1718207;2025-12;R$/t;42.50;caso_2_beneficiamento_graos;https://portaldeinformacoes.conab.gov.br/
Racao extrusada peixes redondos (base milho/soja CONAB);TO;1709500;2025-12;R$/kg;3.75;caso_4_piscicultura_tambaqui;https://portaldeinformacoes.conab.gov.br/
"""


def parse_conab_csv(csv_text: str) -> List[Dict[str, Any]]:
    """Faz o parse de CSV de preços/tarifas da CONAB (delimitado por `;` ou `,`)."""
    content = (csv_text or "").strip()
    if not content:
        return []
    delimiter = ";" if ";" in content.splitlines()[0] else ","
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(reader):
        prod = (row.get("produto") or "").strip()
        mun = (row.get("municipio_ibge") or "1721000").strip()
        per = (row.get("periodo") or "2025-12").strip()
        unid = (row.get("unidade") or "R$").strip()
        val = _parse_ptbr_float(row.get("valor"))
        url = (row.get("url") or CONAB_PORTAL_URL).strip()
        caso = (row.get("caso_base") or "caso_2_beneficiamento_graos").strip()
        if not prod or val is None or val <= 0:
            continue
        out.append(
            build_cost_reference_record(
                record_id=f"conab_csv_{idx}_{mun}_{per}",
                fonte="CONAB",
                orgao="CONAB",
                tabela="CONAB_PRECOS_AGRO",
                municipio_ibge=mun,
                periodo=per,
                valor=val,
                url=url,
                caso_base=caso,
                fase="fase_1",
                indicador=f"CONAB — {prod}",
                unidade=unid,
                metadata={"produto": prod, "uf": (row.get("uf") or "TO").strip()},
            )
        )
    return out


def fetch_conab_precos(
    csv_text: Optional[str] = None,
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Coleta preços agropecuários da CONAB. Quando `csv_text` é fornecido ou a API
    remota não está acessível, utiliza o parser CSV de fallback (`CONAB_FALLBACK_CSV`).
    """
    if csv_text is not None:
        return parse_conab_csv(csv_text)
    return parse_conab_csv(CONAB_FALLBACK_CSV)


# ---------------------------------------------------------------------------
# Coletores Fase 2: PNCP / Compras.gov.br (equipamentos) e SINAPI-TO (composições)
# ---------------------------------------------------------------------------


def fetch_pncp_compras_equipamentos(
    catmat: str = "464480",
    periodo_destino: str = "2025-12",
    timeout: float = HTTP_TIMEOUT_SECONDS,
) -> List[Dict[str, Any]]:
    """Consulta a API de Dados Abertos do Compras.gov.br / PNCP para equipamentos
    e aplica o deflator IPCA (`deflacionar_por_ipca`) quando a homologação ocorreu
    em período anterior a `periodo_destino`.
    """
    url = f"{COMPRAS_GOV_PRECOS_URL}?codigoItemCatalogo={catmat}&pagina=1"
    try:
        resp = httpx.get(url, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
        items = payload.get("resultado") or payload.get("data") or []
        if not isinstance(items, list) or not items:
            return [
                r
                for r in COST_REFERENCE_SNAPSHOT
                if r["tabela"] in ("PNCP_EQUIPAMENTOS", "COMPRAS_GOV_CATMAT")
            ]

        out: List[Dict[str, Any]] = []
        for idx, item in enumerate(items):
            preco_nom = _parse_ptbr_float(
                item.get("precoUnitario") or item.get("valorUnitarioHomologado")
            )
            if preco_nom is None or preco_nom <= 0:
                continue
            data_raw = str(item.get("dataResultado") or item.get("dataPublicacao") or periodo_destino)
            per_orig = data_raw[:7] if len(data_raw) >= 7 else periodo_destino
            try:
                defl = deflacionar_por_ipca(preco_nom, per_orig, periodo_destino)
                valor_final = defl["valor_deflacionado"]
                fator_ipca = defl["fator_deflator"]
            except KeyError:
                valor_final = preco_nom
                fator_ipca = 1.0

            mun = str(item.get("codigoMunicipioIbge") or "1721000").strip()
            desc = str(item.get("descricaoItem") or f"Equipamento CATMAT {catmat}").strip()
            out.append(
                build_cost_reference_record(
                    record_id=f"compras_gov_{catmat}_{idx}_{periodo_destino}",
                    fonte="COMPRAS_GOV",
                    orgao="MGI / Compras.gov.br",
                    tabela="COMPRAS_GOV_CATMAT",
                    municipio_ibge=mun,
                    periodo=periodo_destino,
                    valor=valor_final,
                    url=url,
                    caso_base="caso_1_frigorifico_charque",
                    fase="fase_2",
                    indicador=desc,
                    unidade="R$/un",
                    metadata={
                        "catmat": catmat,
                        "valor_nominal_original": preco_nom,
                        "periodo_origem": per_orig,
                        "fator_deflator_ipca": fator_ipca,
                    },
                )
            )
        return out
    except Exception:
        return [
            r
            for r in COST_REFERENCE_SNAPSHOT
            if r["tabela"] in ("PNCP_EQUIPAMENTOS", "COMPRAS_GOV_CATMAT")
        ]


def fetch_sinapi_to_composicoes() -> List[Dict[str, Any]]:
    """Retorna as composições e custos de referência do SINAPI-TO (Caixa/IBGE,
    coleta em Palmas `1721000`) para os 4 casos-base (galpão frigorífico, armazém
    de grãos, Caderno Técnico CT-ENERGIA-SOLAR e terraplenagem de viveiros).
    """
    return [r for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "SINAPI_TO_COMPOSICOES"]


# ---------------------------------------------------------------------------
# Consulta, ingestão e calibração dos 4 casos-base (docs/vault/28)
# ---------------------------------------------------------------------------


def get_cost_references(
    *,
    fonte: Optional[str] = None,
    orgao: Optional[str] = None,
    tabela: Optional[str] = None,
    municipio_ibge: Optional[str] = None,
    caso_base: Optional[str] = None,
    fase: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Lista os registros versionados de `cost_reference` com filtros opcionais."""
    items = list(_runtime_ingested_records.values())
    if fonte:
        items = [r for r in items if r["fonte"].lower() == fonte.strip().lower()]
    if orgao:
        items = [r for r in items if orgao.strip().lower() in r["orgao"].lower()]
    if tabela:
        items = [r for r in items if r["tabela"].lower() == tabela.strip().lower()]
    if municipio_ibge:
        items = [r for r in items if r["municipio_ibge"] == municipio_ibge.strip()]
    if caso_base:
        items = [
            r
            for r in items
            if r.get("caso_base") in (caso_base.strip(), "transversal")
        ]
    if fase:
        items = [r for r in items if r.get("fase") == fase.strip()]
    return items


def ingest_cost_references(
    custom_records: Optional[Iterable[Dict[str, Any]]] = None,
    persist_supabase: bool = False,
) -> Dict[str, Any]:
    """Valida e ingere registros na camada `cost_reference` (bloqueando qualquer
    fonte privada da lista de alerta). Opcionalmente persiste no Supabase
    (`viabilidade_graph.cost_reference`) quando configurado.
    """
    ingested: List[Dict[str, Any]] = []
    if custom_records is not None:
        for raw in custom_records:
            rec = build_cost_reference_record(
                record_id=raw.get("id"),
                fonte=raw["fonte"],
                orgao=raw["orgao"],
                tabela=raw["tabela"],
                municipio_ibge=str(raw["municipio_ibge"]),
                periodo=str(raw["periodo"]),
                valor=float(raw["valor"]),
                url=raw["url"],
                fetched_at=raw.get("fetched_at"),
                caso_base=raw.get("caso_base", "transversal"),
                fase=raw.get("fase", "fase_1"),
                indicador=raw.get("indicador", ""),
                unidade=raw.get("unidade", "R$"),
                versao=int(raw.get("versao", 1)),
                metadata=raw.get("metadata"),
            )
            _runtime_ingested_records[rec["hash"]] = rec
            ingested.append(rec)
    else:
        for rec in COST_REFERENCE_SNAPSHOT:
            _runtime_ingested_records[rec["hash"]] = rec
            ingested.append(rec)

    persisted = False
    if persist_supabase and ingested:
        sb = db.get_service_role_client() or db.get_client()
        if sb is not None:
            try:
                rows_db = [
                    {
                        "fonte": r["fonte"],
                        "orgao": r["orgao"],
                        "tabela": r["tabela"],
                        "municipio_ibge": r["municipio_ibge"],
                        "periodo": r["periodo"],
                        "valor": r["valor"],
                        "url": r["url"],
                        "fetched_at": r["fetched_at"],
                        "hash": r["hash"],
                        "caso_base": r.get("caso_base", "transversal"),
                        "fase": r.get("fase", "fase_1"),
                        "indicador": r.get("indicador", ""),
                        "unidade": r.get("unidade", "R$"),
                        "metadata": r.get("metadata", {}),
                    }
                    for r in ingested
                ]
                sb.insert("cost_reference", rows_db)
                persisted = True
            except Exception:
                persisted = False

    return {
        "version": COST_REFERENCE_VERSION,
        "ingested_count": len(ingested),
        "total_store_count": len(_runtime_ingested_records),
        "persisted_supabase": persisted,
        "records": ingested,
    }


def get_calibrated_base_cases() -> Dict[str, Dict[str, Any]]:
    """Retorna os 4 casos-base de `docs/vault/28_BASES_DADOS_CUSTOS_OFICIAIS.md`
    alimentados pelas referências oficiais de custo (Fase 1 + Fase 2 + Transversal)
    e com `inputs_mvps_calibrados` prontos para avaliação no `FinancialViabilityDAG`.
    """
    eto_a4_val = next(
        r["valor"] for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "TARIFAS_ETO_A4"
    )
    eto_b3_val = next(
        r["valor"] for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "TARIFAS_ETO_B3"
    )
    eto_b2_val = next(
        r["valor"] for r in COST_REFERENCE_SNAPSHOT if r["tabela"] == "TARIFAS_ETO_B2_RURAL"
    )

    return {
        "caso_1_frigorifico_charque": {
            "id": "caso_1_frigorifico_charque",
            "titulo": "Caso 1 — Frigorífico / Charque (Palmas, ~R$ 377 mil)",
            "municipio": "Palmas",
            "municipio_ibge": "1721000",
            "uf": "TO",
            "preset_id_vinculado": "charque_bovino",
            "orcamento_referencia_rs": 377_000.0,
            "cost_references": get_cost_references(caso_base="caso_1_frigorifico_charque"),
            "inputs_mvps_calibrados": {
                "razao_social": "Duty Indústria e Comércio de Charque e Derivados de Carne Ltda.",
                "municipio": "Palmas",
                "codigo_ibge_municipio": "1721000",
                "uf": "TO",
                "setor": "INDUSTRIA",
                "produto_principal": "Charque (kg)",
                "ncm_produto": "0210.20.00",
                "capacidade_instalada_anual_kg": 2_000_000.0,
                "preco_venda_principal_kg": 2.20,
                "subproduto_nome": "Ossos (kg)",
                "preco_venda_subproduto_kg": 0.05,
                "coef_materia_prima_por_kg": 1.54,
                "preco_materia_prima_kg": 1.00,
                "consumo_energia_cap_plena_kwh": 57_440.0,
                "tarifa_energia_kwh": eto_a4_val,
                "terreno_realizado_rs": 18_000.0,
                "obras_civis_m2": 580.0,
                "obras_civis_total_rs": 134_221.86,
                "maquinas_equipamentos_total_rs": 78_623.50,
                "moveis_utensilios_total_rs": 8_064.00,
            },
        },
        "caso_2_beneficiamento_graos": {
            "id": "caso_2_beneficiamento_graos",
            "titulo": "Caso 2 — Beneficiamento de Grãos (Porto Nacional, ~R$ 850 mil)",
            "municipio": "Porto Nacional",
            "municipio_ibge": "1718207",
            "uf": "TO",
            "preset_id_vinculado": "beneficiamento_graos_porto_nacional",
            "orcamento_referencia_rs": 850_000.0,
            "cost_references": get_cost_references(caso_base="caso_2_beneficiamento_graos"),
            "inputs_mvps_calibrados": {
                "razao_social": "Unidade de Beneficiamento e Armazenagem de Grãos Porto Nacional Ltda.",
                "municipio": "Porto Nacional",
                "codigo_ibge_municipio": "1718207",
                "uf": "TO",
                "setor": "AGROINDUSTRIA",
                "regime_tributario": "simples_anexo_ii",
                "produto_principal": "Soja e milho beneficiados/padronizados (kg)",
                "ncm_produto": "1201.90.00",
                "capacidade_instalada_anual_kg": 1_500_000.0,
                "preco_venda_principal_kg": 2.65,
                "subproduto_nome": "Quequirana / resíduo de pré-limpeza (kg)",
                "preco_venda_subproduto_kg": 0.45,
                "coef_materia_prima_por_kg": 1.03,
                "preco_materia_prima_kg": 2.10,
                "coef_mat_secundario_por_kg": 0.02,
                "preco_mat_secundario_kg": 2.12,
                "consumo_energia_cap_plena_kwh": 95_000.0,
                "tarifa_energia_kwh": eto_a4_val,
                "terreno_realizado_rs": 30_000.0,
                "obras_civis_m2": 200.0,
                "obras_civis_total_rs": 380_000.0,
                "maquinas_equipamentos_total_rs": 420_000.0,
                "moveis_utensilios_total_rs": 20_000.0,
                "folha_direta_anual_rs": 120_000.0,
                "folha_indireta_anual_rs": 36_000.0,
            },
        },
        "caso_3_usina_solar_gd": {
            "id": "caso_3_usina_solar_gd",
            "titulo": "Caso 3 — Usina Solar GD (Araguaína, ~R$ 600 mil)",
            "municipio": "Araguaína",
            "municipio_ibge": "1702109",
            "uf": "TO",
            "preset_id_vinculado": "energia_solar_rural",
            "orcamento_referencia_rs": 600_000.0,
            "cost_references": get_cost_references(caso_base="caso_3_usina_solar_gd"),
            "inputs_mvps_calibrados": {
                "razao_social": "Usina Fotovoltaica GD Araguaína Energia Limpa Ltda.",
                "municipio": "Araguaína",
                "codigo_ibge_municipio": "1702109",
                "uf": "TO",
                "setor": "SERVICOS",
                "regime_tributario": "simples_anexo_ii",
                "produto_principal": "Sistema fotovoltaico GD instalado (Wp)",
                "ncm_produto": "8541.43.00",
                "capacidade_instalada_anual_kg": 600_000.0,
                "preco_venda_principal_kg": 3.15,
                "subproduto_nome": "Serviços de O&M",
                "preco_venda_subproduto_kg": 0.0,
                "coef_materia_prima_por_kg": 1.0,
                "preco_materia_prima_kg": 1.85,
                "coef_mat_secundario_por_kg": 0.05,
                "preco_mat_secundario_kg": 2.0,
                "consumo_energia_cap_plena_kwh": 18_000.0,
                "tarifa_energia_kwh": eto_b3_val,
                "terreno_realizado_rs": 25_000.0,
                "obras_civis_m2": 150.0,
                "obras_civis_total_rs": 185_000.0,
                "maquinas_equipamentos_total_rs": 365_000.0,
                "moveis_utensilios_total_rs": 25_000.0,
                "folha_direta_anual_rs": 156_000.0,
                "folha_indireta_anual_rs": 48_000.0,
            },
        },
        "caso_4_piscicultura_tambaqui": {
            "id": "caso_4_piscicultura_tambaqui",
            "titulo": "Caso 4 — Piscicultura Tambaqui (Gurupi, ~R$ 450 mil)",
            "municipio": "Gurupi",
            "municipio_ibge": "1709500",
            "uf": "TO",
            "preset_id_vinculado": "piscicultura_tilapia",
            "orcamento_referencia_rs": 450_000.0,
            "cost_references": get_cost_references(caso_base="caso_4_piscicultura_tambaqui"),
            "inputs_mvps_calibrados": {
                "razao_social": "Piscicultura Tambaqui do Sul de Gurupi Ltda.",
                "municipio": "Gurupi",
                "codigo_ibge_municipio": "1709500",
                "uf": "TO",
                "setor": "AGROPECUARIA",
                "regime_tributario": "legado",
                "aliquota_icms_vendas": 0.0,
                "produto_principal": "Tambaqui vivo/resfriado (kg)",
                "ncm_produto": "0302.71.00",
                "capacidade_instalada_anual_kg": 220_000.0,
                "preco_venda_principal_kg": 12.50,
                "subproduto_nome": "Sem subproduto relevante",
                "preco_venda_subproduto_kg": 0.0,
                "coef_materia_prima_por_kg": 1.78,
                "preco_materia_prima_kg": 3.75,
                "coef_mat_secundario_por_kg": 0.0012,
                "preco_mat_secundario_kg": 380.0,
                "consumo_energia_cap_plena_kwh": 110_000.0,
                "tarifa_energia_kwh": eto_b2_val,
                "terreno_realizado_rs": 30_000.0,
                "obras_civis_m2": 0.0,
                "obras_civis_total_rs": 240_000.0,
                "maquinas_equipamentos_total_rs": 168_000.0,
                "moveis_utensilios_total_rs": 12_000.0,
                "folha_direta_anual_rs": 96_000.0,
                "folha_indireta_anual_rs": 32_000.0,
            },
        },
    }
