"""Testes da camada de ingestão de bases oficiais de custos (DATA-1).

Spec: docs/vault/28_BASES_DADOS_CUSTOS_OFICIAIS.md
Cobre:
1. Schema versionado `cost_reference` (fonte, orgao, tabela, municipio_ibge,
   periodo, valor, url, fetched_at, hash) e integridade SHA-256.
2. Regras do catálogo:
   - Gross-up ICMS/PIS-COFINS nas tarifas homologadas ANEEL Energisa TO;
   - Deflator IPCA (SIDRA 1737) para atualização de séries nominais;
   - Bloqueio estrito de fontes privadas na lista de alerta (FGV/IBRE, FIPE,
     CEPEA/FEALQ, CNA/SENAR, IMEA, DIEESE, ABPA/ABIEC/ABIOVE/ABSOLAR/Peixe BR,
     Greener, Scot, Agrolink, Solfácil).
3. Coletores Fase 1:
   - API SIDRA v3 (PAM 5457, PPM 3939, PPM 3940, Abate 1092, IPCA 1737, IPP 6903);
   - ANEEL CKAN DataStore tarifas Energisa TO (A4, B2-rural/aquicultura, B3);
   - CONAB preços agropecuários (API + fallback CSV).
4. Coletores Fase 2:
   - PNCP / Compras.gov.br para equipamentos;
   - SINAPI-TO composições e insumos (Palmas/TO).
5. Alimentação e calibração dos 4 casos-base (Frigorífico/charque Palmas,
   Beneficiamento de grãos Porto Nacional, Usina solar GD Araguaína,
   Piscicultura tambaqui Gurupi) com avaliação válida no motor DAG.
6. Migration `supabase/migrations/011_cost_reference.sql` e endpoints FastAPI
   (`GET /costs/references`, `GET /costs/base-cases`, `POST /costs/ingest`).
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src import cost_reference


client = TestClient(app)

REQUIRED_COST_REFERENCE_COLUMNS = {
    "fonte",
    "orgao",
    "tabela",
    "municipio_ibge",
    "periodo",
    "valor",
    "url",
    "fetched_at",
    "hash",
}


class _FakeHttpResponse:
    def __init__(self, payload=None, text: str = "", status: int = 200):
        self._payload = payload
        self.text = text
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("HTTP error", request=None, response=None)

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


# ---------------------------------------------------------------------------
# 1. Schema e integridade da tabela versionada cost_reference
# ---------------------------------------------------------------------------


def test_cost_reference_snapshot_has_required_columns_and_valid_hashes():
    records = cost_reference.get_cost_references()
    assert len(records) >= 20
    seen_hashes = set()
    for rec in records:
        missing = REQUIRED_COST_REFERENCE_COLUMNS - set(rec.keys())
        assert not missing, f"Registro {rec.get('id')} sem colunas obrigatórias: {missing}"
        assert isinstance(rec["valor"], (int, float)) and rec["valor"] > 0
        assert isinstance(rec["url"], str) and rec["url"].startswith("https://")
        assert isinstance(rec["fetched_at"], str) and "T" in rec["fetched_at"]
        expected_hash = cost_reference.compute_cost_reference_hash(rec)
        assert len(rec["hash"]) == 64
        assert rec["hash"] == expected_hash, f"Hash divergente em {rec.get('id')}"
        assert rec["hash"] not in seen_hashes, f"Hash duplicado em {rec.get('id')}"
        seen_hashes.add(rec["hash"])


def test_cost_reference_covers_all_phase1_and_phase2_tables():
    records = cost_reference.get_cost_references()
    tabelas = {r["tabela"] for r in records}
    expected_tables = {
        "PAM_5457",
        "PPM_3939",
        "PPM_3940",
        "ABATE_1092",
        "IPCA_1737",
        "IPP_6903",
        "TARIFAS_ETO_A4",
        "TARIFAS_ETO_B2_RURAL",
        "TARIFAS_ETO_B3",
        "CONAB_PRECOS_AGRO",
        "PNCP_EQUIPAMENTOS",
        "COMPRAS_GOV_CATMAT",
        "SINAPI_TO_COMPOSICOES",
    }
    missing = expected_tables - tabelas
    assert not missing, f"Tabelas oficiais ausentes do snapshot: {missing}"


# ---------------------------------------------------------------------------
# 2. Regras do Catálogo: Bloqueio de fontes privadas, Gross-up ANEEL e IPCA
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"fonte": "FGV_IBRE", "orgao": "FGV/IBRE", "tabela": "IGP-M"},
        {"fonte": "INCC", "orgao": "FGV", "tabela": "INCC_DI"},
        {"fonte": "FIPE", "orgao": "Fundação Instituto de Pesquisas Econômicas", "tabela": "IPC"},
        {"fonte": "CEPEA", "orgao": "CEPEA/ESALQ (FEALQ)", "tabela": "BOI_CEPEA"},
        {"fonte": "CNA_SENAR", "orgao": "CNA / SENAR", "tabela": "CUSTOS"},
        {"fonte": "IMEA", "orgao": "IMEA-MT", "tabela": "COTACOES"},
        {"fonte": "DIEESE", "orgao": "DIEESE", "tabela": "CESTA"},
        {"fonte": "PEIXE_BR", "orgao": "Associação Peixe BR", "tabela": "ANUARIO"},
        {"fonte": "ABPA", "orgao": "ABPA", "tabela": "CUSTO_RACAO"},
        {"fonte": "ABIEC", "orgao": "ABIEC", "tabela": "CARNE"},
        {"fonte": "ABIOVE", "orgao": "ABIOVE", "tabela": "SOJA"},
        {"fonte": "ABSOLAR", "orgao": "ABSOLAR", "tabela": "SOLAR_GD"},
        {"fonte": "GREENER", "orgao": "Greener Consultoria", "tabela": "ESTUDO_GD"},
        {"fonte": "EPE_PDGD_GREENER", "orgao": "EPE / Greener", "tabela": "INVESTIMENTOS_PDGD"},
        {"fonte": "SCOT", "orgao": "Scot Consultoria", "tabela": "BOI_GORDO"},
        {"fonte": "AGROLINK", "orgao": "Portal Agrolink", "tabela": "LEITE", "url": "https://www.agrolink.com.br/cotacoes"},
        {"fonte": "SOLFACIL", "orgao": "Radar Solfácil", "tabela": "SOLAR"},
    ],
)
def test_blocked_private_sources_rejected(bad_kwargs):
    with pytest.raises(cost_reference.BlockedPrivateSourceError):
        cost_reference.build_cost_reference_record(
            fonte=bad_kwargs["fonte"],
            orgao=bad_kwargs["orgao"],
            tabela=bad_kwargs["tabela"],
            municipio_ibge="1721000",
            periodo="2025-12",
            valor=100.0,
            url=bad_kwargs.get("url", "https://exemplo.org/dado"),
        )


def test_snapshot_contains_zero_blocked_sources():
    for rec in cost_reference.get_cost_references():
        cost_reference.validate_official_source(
            fonte=rec["fonte"],
            orgao=rec["orgao"],
            tabela=rec["tabela"],
            url=rec["url"],
            indicador=rec.get("indicador", ""),
        )


def test_gross_up_tarifa_aneel_calculo_por_dentro():
    # Exemplo Energisa TO: TE = R$ 0,28/kWh + TUSD = R$ 0,32/kWh = R$ 0,60/kWh líquido
    # Com ICMS-TO 20% + PIS/COFINS 5,33% (total 25,33%):
    # Tarifa bruta = 0,60 / (1 - 0,2533) = 0,803536 R$/kWh
    res = cost_reference.gross_up_tarifa_aneel(
        te_kwh=0.28,
        tusd_kwh=0.32,
        aliquota_icms=0.20,
        aliquota_pis_cofins=0.0533,
    )
    assert res["tarifa_liquida_kwh"] == pytest.approx(0.60, rel=1e-6)
    assert res["aliquota_total"] == pytest.approx(0.2533, rel=1e-6)
    assert res["tarifa_bruta_kwh"] == pytest.approx(0.60 / (1.0 - 0.2533), rel=1e-5)
    assert res["tarifa_bruta_kwh"] > res["tarifa_liquida_kwh"]


def test_gross_up_tarifa_aneel_rejeita_aliquota_invalida():
    with pytest.raises(ValueError):
        cost_reference.gross_up_tarifa_aneel(0.30, 0.30, aliquota_icms=0.80, aliquota_pis_cofins=0.25)
    with pytest.raises(ValueError):
        cost_reference.gross_up_tarifa_aneel(-0.10, 0.30)


def test_deflator_ipca_atualiza_serie_nominal():
    # Atualiza valor nominal de 2021-12 (ex.: equipamento UBP Embrapa/PNCP) para 2025-12
    res = cost_reference.deflacionar_por_ipca(
        valor_nominal=100_000.0,
        periodo_origem="2021-12",
        periodo_destino="2025-12",
    )
    assert res["periodo_origem"] == "2021-12"
    assert res["periodo_destino"] == "2025-12"
    assert res["indice_destino"] > res["indice_origem"]
    assert res["fator_deflator"] == pytest.approx(res["indice_destino"] / res["indice_origem"], rel=1e-6)
    assert res["valor_deflacionado"] == pytest.approx(100_000.0 * res["fator_deflator"], rel=1e-4)
    assert res["valor_deflacionado"] > 120_000.0


def test_deflator_ipca_mesmo_periodo_identidade():
    res = cost_reference.deflacionar_por_ipca(250.0, "2025-12", "2025-12")
    assert res["fator_deflator"] == pytest.approx(1.0)
    assert res["valor_deflacionado"] == pytest.approx(250.0)


# ---------------------------------------------------------------------------
# 3. Coletores Fase 1 (SIDRA v3, ANEEL CKAN, CONAB CSV/API)
# ---------------------------------------------------------------------------


def test_coletor_sidra_pam_5457_calcula_preco_implicito(monkeypatch):
    # Simula retorno da API SIDRA v3 para PAM 5457 (Porto Nacional 1718204 - Soja)
    # v214 = Quantidade produzida (toneladas) = 200.000 t
    # v215 = Valor da produção (mil Reais) = 420.000 mil R$ (= R$ 420.000.000)
    # Preço implícito esperado = 420.000 * 1000 / 200.000 = R$ 2.100,00 / t (= R$ 2,10 / kg)
    fake_sidra_rows = [
        {"D1C": "Nível", "V": "Valor"},  # linha de cabeçalho SIDRA
        {
            "D1C": "1718204",
            "D1N": "Porto Nacional - TO",
            "D2C": "2024",
            "D3C": "214",
            "D3N": "Quantidade produzida",
            "D4C": "40124",
            "D4N": "Soja (em grão)",
            "V": "200000",
        },
        {
            "D1C": "1718204",
            "D1N": "Porto Nacional - TO",
            "D2C": "2024",
            "D3C": "215",
            "D3N": "Valor da produção",
            "D4C": "40124",
            "D4N": "Soja (em grão)",
            "V": "420000",
        },
    ]
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_sidra_rows),
    )
    recs = cost_reference.fetch_sidra_pam_5457(municipio_ibge="1718204", produto_code="40124")
    assert len(recs) >= 1
    rec = recs[0]
    assert rec["fonte"] == "SIDRA"
    assert rec["orgao"] == "IBGE"
    assert rec["tabela"] == "PAM_5457"
    assert rec["municipio_ibge"] == "1718204"
    assert rec["periodo"] == "2024"
    assert rec["valor"] == pytest.approx(2100.00, rel=1e-4)  # R$/t
    assert rec["metadata"]["preco_implicito_kg"] == pytest.approx(2.10, rel=1e-4)


def test_coletor_sidra_ppm_3939_rebanho_municipal(monkeypatch):
    fake_rows = [
        {"D1C": "Nível", "V": "Valor"},
        {
            "D1C": "1721000",
            "D1N": "Palmas - TO",
            "D2C": "2024",
            "D3C": "105",
            "D4C": "2670",
            "D4N": "Bovino",
            "V": "78500",
        },
    ]
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_rows),
    )
    recs = cost_reference.fetch_sidra_ppm_3939(municipio_ibge="1721000")
    assert len(recs) == 1
    assert recs[0]["tabela"] == "PPM_3939"
    assert recs[0]["municipio_ibge"] == "1721000"
    assert recs[0]["valor"] == 78500.0


def test_coletor_sidra_ppm_3940_aquicultura_preco_implicito(monkeypatch):
    # v4146 = Produção da aquicultura (kg) = 500.000 kg
    # v4147 = Valor da produção (mil Reais) = 6.250 mil R$
    # Preço implícito esperado = 6.250 * 1000 / 500.000 = R$ 12,50 / kg
    fake_rows = [
        {"D1C": "Nível", "V": "Valor"},
        {
            "D1C": "1709500",
            "D1N": "Gurupi - TO",
            "D2C": "2024",
            "D3C": "4146",
            "D4C": "39401",
            "D4N": "Tambaqui",
            "V": "500000",
        },
        {
            "D1C": "1709500",
            "D1N": "Gurupi - TO",
            "D2C": "2024",
            "D3C": "4147",
            "D4C": "39401",
            "D4N": "Tambaqui",
            "V": "6250",
        },
    ]
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_rows),
    )
    recs = cost_reference.fetch_sidra_ppm_3940(municipio_ibge="1709500")
    assert len(recs) == 1
    assert recs[0]["tabela"] == "PPM_3940"
    assert recs[0]["municipio_ibge"] == "1709500"
    assert recs[0]["valor"] == pytest.approx(12.50, rel=1e-4)


def test_coletor_sidra_abate_1092_rendimento_carcaca(monkeypatch):
    # v284 = Animais abatidos (cabeças) = 300.000
    # v285 = Peso total das carcaças (kg) = 79.500.000 kg
    # Rendimento médio = 265,0 kg/cabeça (17,67 @/cabeça)
    fake_rows = [
        {"D1C": "Nível", "V": "Valor"},
        {"D1C": "17", "D2C": "202503", "D3C": "284", "V": "300000"},
        {"D1C": "17", "D2C": "202503", "D3C": "285", "V": "79500000"},
    ]
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_rows),
    )
    recs = cost_reference.fetch_sidra_abate_1092(uf_ibge="17")
    assert len(recs) == 1
    assert recs[0]["tabela"] == "ABATE_1092"
    assert recs[0]["valor"] == pytest.approx(265.0, rel=1e-4)
    assert recs[0]["metadata"]["arrobas_por_cabeca"] == pytest.approx(265.0 / 15.0, rel=1e-4)


def test_coletor_sidra_ipca_1737_e_ipp_6903(monkeypatch):
    fake_ipca = [
        {"D1C": "Nível", "V": "Valor"},
        {"D1C": "1", "D2C": "202512", "D3C": "2266", "V": "7185.42"},
    ]
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_ipca),
    )
    ipca_recs = cost_reference.fetch_sidra_ipca_1737()
    assert len(ipca_recs) == 1
    assert ipca_recs[0]["tabela"] == "IPCA_1737"
    assert ipca_recs[0]["valor"] == pytest.approx(7185.42)

    fake_ipp = [
        {"D1C": "Nível", "V": "Valor"},
        {"D1C": "1", "D2C": "202512", "D3C": "10008", "V": "248.91"},
    ]
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_ipp),
    )
    ipp_recs = cost_reference.fetch_sidra_ipp_6903()
    assert len(ipp_recs) == 1
    assert ipp_recs[0]["tabela"] == "IPP_6903"
    assert ipp_recs[0]["valor"] == pytest.approx(248.91)


def test_coletor_aneel_ckan_tarifas_eto_aplica_gross_up(monkeypatch):
    # ANEEL CKAN DataStore informa VlrTE e VlrTUSD em R$/MWh com vírgula decimal
    fake_ckan = {
        "success": True,
        "result": {
            "records": [
                {
                    "SigAgente": "ETO",
                    "DscSubGrupo": "B3",
                    "DscModalidadeTarifaria": "Convencional",
                    "DscSubClasse": "Comercial/Industrial",
                    "DatInicioVigencia": "2025-07-04",
                    "VlrTE": "295,40",
                    "VlrTUSD": "484,60",
                },
                {
                    "SigAgente": "ETO",
                    "DscSubGrupo": "B2",
                    "DscModalidadeTarifaria": "Convencional",
                    "DscSubClasse": "Rural Aquicultura",
                    "DatInicioVigencia": "2025-07-04",
                    "VlrTE": "210,00",
                    "VlrTUSD": "340,00",
                },
                {
                    "SigAgente": "ETO",
                    "DscSubGrupo": "A4",
                    "DscModalidadeTarifaria": "Horária Verde",
                    "DscSubClasse": "Industrial",
                    "DatInicioVigencia": "2025-07-04",
                    "VlrTE": "260,00",
                    "VlrTUSD": "190,00",
                },
            ]
        },
    }
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_ckan),
    )
    recs = cost_reference.fetch_aneel_tarifas_eto()
    assert len(recs) == 3
    by_table = {r["tabela"]: r for r in recs}
    assert {"TARIFAS_ETO_B3", "TARIFAS_ETO_B2_RURAL", "TARIFAS_ETO_A4"} == set(by_table.keys())
    # B3: TE+TUSD = (295,40 + 484,60)/1000 = 0,78 R$/kWh líquido -> c/ gross-up > 0,78
    b3 = by_table["TARIFAS_ETO_B3"]
    assert b3["metadata"]["tarifa_liquida_kwh"] == pytest.approx(0.78, rel=1e-5)
    assert b3["valor"] > 0.78
    assert b3["valor"] == pytest.approx(b3["metadata"]["tarifa_bruta_kwh"], rel=1e-5)


def test_coletor_conab_fallback_csv():
    csv_sample = (
        "produto;uf;municipio_ibge;periodo;unidade;valor;url\n"
        "Soja em grao (saca 60kg);TO;1718204;2025-12;R$/saca_60kg;126.50;https://portaldeinformacoes.conab.gov.br/precos\n"
        "Milho em grao (saca 60kg);TO;1718204;2025-12;R$/saca_60kg;58.20;https://portaldeinformacoes.conab.gov.br/precos\n"
    )
    recs = cost_reference.fetch_conab_precos(csv_text=csv_sample)
    assert len(recs) == 2
    assert recs[0]["fonte"] == "CONAB"
    assert recs[0]["tabela"] == "CONAB_PRECOS_AGRO"
    assert recs[0]["municipio_ibge"] == "1718204"
    assert recs[0]["valor"] == pytest.approx(126.50)


# ---------------------------------------------------------------------------
# 4. Coletores Fase 2 (PNCP/Compras.gov + SINAPI-TO)
# ---------------------------------------------------------------------------


def test_coletor_pncp_compras_equipamentos_com_deflator(monkeypatch):
    fake_compras = {
        "resultado": [
            {
                "codigoItemCatalogo": "464480",
                "descricaoItem": "Câmara frigorífica modular para charque/carne",
                "dataResultado": "2023-12-15",
                "precoUnitario": 68000.0,
                "siglaUf": "TO",
                "codigoMunicipioIbge": "1721000",
            }
        ]
    }
    monkeypatch.setattr(
        cost_reference.httpx,
        "get",
        lambda url, **kw: _FakeHttpResponse(payload=fake_compras),
    )
    recs = cost_reference.fetch_pncp_compras_equipamentos(
        catmat="464480",
        periodo_destino="2025-12",
    )
    assert len(recs) == 1
    rec = recs[0]
    assert rec["fase"] == "fase_2"
    assert rec["valor"] > 68000.0  # deflacionado por IPCA 2023-12 -> 2025-12
    assert rec["metadata"]["valor_nominal_original"] == 68000.0


def test_coletor_sinapi_to_composicoes():
    recs = cost_reference.fetch_sinapi_to_composicoes()
    assert len(recs) >= 4
    for r in recs:
        assert r["fonte"] == "SINAPI_TO"
        assert r["orgao"] == "CAIXA / IBGE"
        assert r["tabela"] == "SINAPI_TO_COMPOSICOES"
        assert r["municipio_ibge"] == "1721000"
        assert r["fase"] == "fase_2"


# ---------------------------------------------------------------------------
# 5. Alimentação dos 4 Casos-Base (docs/vault/28)
# ---------------------------------------------------------------------------


def test_quatro_casos_base_calibrados_e_avaliaveis_no_motor():
    casos = cost_reference.get_calibrated_base_cases()
    assert len(casos) == 4
    expected_ids = {
        "caso_1_frigorifico_charque": "1721000",   # Palmas
        "caso_2_beneficiamento_graos": "1718204",  # Porto Nacional
        "caso_3_usina_solar_gd": "1702109",        # Araguaína
        "caso_4_piscicultura_tambaqui": "1709500", # Gurupi
    }
    assert set(casos.keys()) == set(expected_ids.keys())

    for cid, ibge in expected_ids.items():
        c = casos[cid]
        assert c["municipio_ibge"] == ibge
        assert len(c["cost_references"]) >= 4, f"{cid} deve ter múltiplas referências oficiais"
        fases = {r["fase"] for r in c["cost_references"]}
        assert "fase_1" in fases and "fase_2" in fases, f"{cid} deve cobrir Fase 1 e Fase 2"

        # Garante que os inputs calibrados rodam no motor DAG com Usos == Fontes
        inp = MinimumViableProjectInputs(**c["inputs_mvps_calibrados"])
        res = FinancialViabilityDAG(inp).evaluate()
        uf = res["usos_e_fontes"]
        assert uf["usos_total_rs"] == pytest.approx(uf["fontes_total_rs"], abs=0.01)


# ---------------------------------------------------------------------------
# 6. Migration 011 e Endpoints FastAPI
# ---------------------------------------------------------------------------


def test_migration_011_cost_reference_exists_and_valid():
    mig = Path(__file__).resolve().parents[1] / "supabase" / "migrations" / "011_cost_reference.sql"
    assert mig.exists(), "Migration 011_cost_reference.sql ausente"
    sql = mig.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS viabilidade_graph.cost_reference" in sql
    for col in REQUIRED_COST_REFERENCE_COLUMNS:
        assert col in sql, f"Coluna {col} ausente na migration 011"
    assert "ENABLE ROW LEVEL SECURITY" in sql


def test_api_get_costs_references_and_filters():
    resp = client.get("/costs/references")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 20
    assert len(body["references"]) == body["total"]

    resp_f1 = client.get("/costs/references?fase=fase_1")
    assert resp_f1.status_code == 200
    assert all(r["fase"] == "fase_1" for r in resp_f1.json()["references"])

    resp_c1 = client.get("/costs/references?caso_base=caso_1_frigorifico_charque")
    assert resp_c1.status_code == 200
    assert len(resp_c1.json()["references"]) >= 4


def test_api_get_costs_base_cases():
    resp = client.get("/costs/base-cases")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 4
    assert "caso_1_frigorifico_charque" in body["cases"]
    assert "caso_2_beneficiamento_graos" in body["cases"]
    assert "caso_3_usina_solar_gd" in body["cases"]
    assert "caso_4_piscicultura_tambaqui" in body["cases"]


def test_api_post_costs_ingest_blocks_private_sources_and_accepts_official():
    # Fonte privada na lista de alerta -> 422
    bad_payload = {
        "custom_records": [
            {
                "fonte": "GREENER",
                "orgao": "Greener Consultoria",
                "tabela": "ESTUDO_GD_2025",
                "municipio_ibge": "1702109",
                "periodo": "2025-06",
                "valor": 2.80,
                "url": "https://www.greener.com.br/estudo-gd",
            }
        ]
    }
    resp_bad = client.post("/costs/ingest", json=bad_payload)
    assert resp_bad.status_code == 422
    assert "bloqueada" in resp_bad.text.lower() or "privada" in resp_bad.text.lower()

    # Fonte oficial -> 200 com hash calculado
    ok_payload = {
        "custom_records": [
            {
                "fonte": "SIDRA",
                "orgao": "IBGE",
                "tabela": "PAM_5457",
                "municipio_ibge": "1718204",
                "periodo": "2024",
                "valor": 2150.0,
                "url": "https://apisidra.ibge.gov.br/values/t/5457/n6/1718204/v/214,215/p/2024/c782/40124",
                "caso_base": "caso_2_beneficiamento_graos",
                "fase": "fase_1",
                "indicador": "Soja em grão — preço implícito PAM Porto Nacional",
                "unidade": "R$/t",
            }
        ]
    }
    resp_ok = client.post("/costs/ingest", json=ok_payload)
    assert resp_ok.status_code == 200
    data = resp_ok.json()
    assert data["ingested_count"] == 1
    assert len(data["records"][0]["hash"]) == 64


def _codigos_ibge_oficiais() -> dict:
    """Código e nome da malha oficial do IBGE que o mapa usa."""
    malha = Path(__file__).resolve().parents[1] / "src" / "static" / "geo" / "to_centroides.json"
    municipios = json.loads(malha.read_text(encoding="utf-8"))["municipios"]
    return {str(m["codigo_ibge"]): m["nome"] for m in municipios}


def test_todo_codigo_de_municipio_existe_no_ibge():
    """1718207 não existe no IBGE; Porto Nacional é 1718204."""
    oficiais = _codigos_ibge_oficiais()
    assert len(oficiais) == 139
    assert oficiais["1718204"] == "Porto Nacional"
    registros = cost_reference.COST_REFERENCE_SNAPSHOT + cost_reference.parse_conab_csv(
        cost_reference.CONAB_FALLBACK_CSV
    )
    usados = {r["municipio_ibge"] for r in registros if r["municipio_ibge"] != "BR"}
    usados |= {r["metadata"]["municipio_alvo"] for r in registros if "municipio_alvo" in r["metadata"]}
    assert usados <= set(oficiais), usados - set(oficiais)
    for caso in cost_reference.get_calibrated_base_cases().values():
        assert oficiais[caso["municipio_ibge"]] == caso["municipio"]


def test_ficha_de_porto_nacional_encontra_conab_e_pncp():
    """A ficha cruza o código do município com o da referência."""
    cliente = TestClient(app)
    municipio = cliente.get("/territorial/municipalities/Porto Nacional").json()
    assert str(municipio["codigo_ibge"]) == "1718204"
    refs = cliente.get("/costs/references").json()["references"]
    fontes = {r["fonte"] for r in refs if r["municipio_ibge"] == str(municipio["codigo_ibge"])}
    assert {"CONAB", "PNCP"} <= fontes
