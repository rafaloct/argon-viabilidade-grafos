"""Testes de FILA-FOM-05: expansão de fomento, FAPTO vs FAPT-TO, roteamento e BCB MDCR/SICOR."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import fomento_sources as fom
from src import opportunities, opportunities_feed, territorial
from src.api import app

ROOT = Path(__file__).resolve().parent.parent
STATIC_INDEX = ROOT / "src" / "static_index.html"


@pytest.fixture(autouse=True)
def _reset_caches(monkeypatch):
    fom.reset_fomento_collect_cache()
    fom.reset_bcb_sicor_cache()
    opportunities_feed.reset_oportunidades_cache()
    monkeypatch.setattr(opportunities_feed, "fetch_transferegov", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_transferegov_programas", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_emendas_portal_transparencia", lambda **k: None)
    monkeypatch.setattr(opportunities_feed, "fetch_doe_to", lambda **k: None)
    yield
    fom.reset_fomento_collect_cache()
    fom.reset_bcb_sicor_cache()
    opportunities_feed.reset_oportunidades_cache()


def test_fapto_separado_de_fapt_to():
    comp = fom.get_fapto_vs_fapt_to()
    assert comp["distintas"] is True
    assert comp["fapto"]["id"] == "FOM-FAPTO-01"
    assert comp["fapto"]["entidade_distinta"] == "fapto_fundacao_apoio"
    assert "fapto.org.br" in comp["fapto"]["url_oficial"]

    assert comp["fapt_to"]["id"] == "FOM-FAPT-TO-01"
    assert comp["fapt_to"]["entidade_distinta"] == "fapt_to_estadual"
    assert "to.gov.br/fapt" in comp["fapt_to"]["url_oficial"]
    assert comp["fapt_to"]["dotacao_confirmada_rs"] is None
    assert "PEND-FAPT-TO-2026" in comp["fapt_to"]["pendencias_verificacao"]

    ids = {o["id"] for o in opportunities.OPPORTUNITIES_DATABASE}
    assert "OPP-TRIP-010" in ids
    assert "OPP-FAPT-TO-011" in ids


def test_tabela_versionada_e_nao_confirmados_nao_viram_numero_fixo():
    progs = fom.list_fomento_programs()
    codigos = {p["codigo"] for p in progs}
    assert {
        "FNO_AGRICULTURA_FAMILIAR_2026",
        "FAPTO_APOIO_UNIVERSITARIO",
        "FAPT_TO_FAP_ESTADUAL",
        "PLANO_SAFRA_2026_2027_PRONAF",
        "PLANO_SAFRA_2026_2027_PRONAMP",
        "PLANO_SAFRA_2026_2027_PROIRRIGA_EMPRESARIAL",
        "FINEP_INOVACRED",
        "FINEP_CENTELHA_TECNOVA",
        "BNDES_FINAME",
        "CEF_FINISA",
        "SUDAM_FDA",
        "SUDAM_INCENTIVO_IRPJ",
        "SISTEMA_S_SENAR_TO",
        "SISTEMA_S_SENAI_TO",
        "SISTEMA_S_SENAC_TO",
    } <= codigos

    by_id = {p["id"]: p for p in progs}
    # Confirmados em fontes HTTP 200:
    assert by_id["FOM-FNO-AF-2026"]["dotacao_confirmada_rs"] == 2_100_000_000.0
    assert by_id["FOM-SAFRA-PRONAF-2627"]["dotacao_confirmada_rs"] == 85_200_000_000.0
    assert by_id["FOM-SAFRA-PRONAMP-2627"]["dotacao_confirmada_rs"] == 72_600_000_000.0
    assert by_id["FOM-SAFRA-PROIRRIGA-2627"]["dotacao_confirmada_rs"] == 140_200_000_000.0
    assert by_id["FOM-FINEP-INOVACRED"]["teto_operacao_rs"] == 30_000_000.0
    assert by_id["FOM-SUDAM-IRPJ"]["condicoes_confirmadas"]["reducao_fixa_irpj_pct"] == 75.0
    assert by_id["FOM-SUDAM-IRPJ"]["condicoes_confirmadas"]["reinvestimento_irpj_pct"] == 30.0

    # Itens [NÃO CONFIRMADO] na Spec §5.2/§7 NÃO viram número fixo de dotação:
    for unconfirmed_id in (
        "FOM-FAPT-TO-01",
        "FOM-SUDAM-FDA",
        "FOM-BNDES-FINAME",
        "FOM-CEF-FINISA",
        "FOM-FINEP-NAOREEMB",
        "FOM-SISTEMAS-SENAR",
        "FOM-SISTEMAS-SENAI",
        "FOM-SISTEMAS-SENAC",
    ):
        assert by_id[unconfirmed_id]["dotacao_confirmada_rs"] is None

    # Sistema S explicitamente marcado como não financeiro e não-referência de preço
    for ss_id in ("FOM-SISTEMAS-SENAR", "FOM-SISTEMAS-SENAI", "FOM-SISTEMAS-SENAC"):
        assert by_id[ss_id]["tipo_fomento"] == "capacitacao_nao_financeira"
        assert by_id[ss_id]["condicoes_confirmadas"]["uso_como_preco_mercado"] is False

    # Pendências formalmente registradas sem fixação de número
    pend_ids = {p["id"] for p in fom.list_pendencias_verificacao()}
    assert {
        "PEND-FNO-2026",
        "PEND-SUDAM-FDA-2026",
        "PEND-FAPT-TO-2026",
        "PEND-SICS-LEIS-TO",
        "PEND-CEF-FINISA",
        "PEND-BNDES-FINEM-2026",
        "PEND-SISTEMA-S-2026",
        "PEND-SAFRA-PRONAF-SUBLINHAS",
    } <= pend_ids
    assert all(p["numero_fixo_aplicado"] is False for p in fom.list_pendencias_verificacao())


def test_todas_vocacao_tags_validas_e_roteamento():
    for prog in fom.list_fomento_programs():
        tags = prog["vocacao_tags"]
        assert tags, f"{prog['id']} sem vocacao_tags"
        assert set(tags) <= territorial.VALID_VOCACAO_TAGS

    for opp in opportunities.OPPORTUNITIES_DATABASE:
        assert set(opp.get("vocacao_tags") or []) <= territorial.VALID_VOCACAO_TAGS

    pisc = fom.route_fomento_by_vocacao(["piscicultura_pesca"])
    pisc_codigos = {p["codigo"] for p in pisc}
    assert "PLANO_SAFRA_2026_2027_PRONAF" in pisc_codigos
    assert "SISTEMA_S_SENAR_TO" in pisc_codigos
    assert "SISTEMA_S_SENAC_TO" not in pisc_codigos

    tur = fom.route_fomento_by_vocacao(["turismo_ecoturismo"])
    tur_codigos = {p["codigo"] for p in tur}
    assert "CEF_FINISA" in tur_codigos
    assert "SISTEMA_S_SENAC_TO" in tur_codigos

    routed_formoso = opportunities.get_fomento_routed_for_municipality("Formoso do Araguaia")
    assert "irrigacao_fruticultura" in routed_formoso["vocacao_tags"]
    assert any(
        r["codigo"] == "PLANO_SAFRA_2026_2027_PROIRRIGA_EMPRESARIAL"
        for r in routed_formoso["linhas_financeiras"]
    )


def test_coletores_fallback_gov_br_e_cache(monkeypatch):
    chamadas: list[str] = []

    def fake_probe(url: str, **kwargs):
        chamadas.append(url)
        if "bancoamazonia.com.br" in url or "to.gov.br/fapt" in url:
            return {"ok": False, "http_status": 503, "final_url": url, "titulo_pagina": None, "erro": "HTTP 503"}
        return {"ok": True, "http_status": 200, "final_url": url, "titulo_pagina": "Portal Oficial gov.br", "erro": None}

    monkeypatch.setattr(fom, "_probe_url", fake_probe)

    res1 = fom.collect_fomento_sources()
    assert res1["modo"] == "live+snapshot"
    assert res1["fontes"]["fno_basa"]["status"] == "ok_fallback_gov_br"
    assert res1["fontes"]["fno_basa"]["fallback_usado"] is True
    assert "gov.br" in res1["fontes"]["fno_basa"]["url_utilizada"]
    assert res1["fontes"]["fapt_to"]["status"] == "ok_fallback_gov_br"
    assert res1["fontes"]["fapto"]["status"] == "ok"
    n_chamadas_1 = len(chamadas)

    # Segunda chamada vem do cache 24h sem novas requisições
    res2 = fom.collect_fomento_sources()
    assert res2 is res1
    assert len(chamadas) == n_chamadas_1

    # Em falha total após cache saudável, preserva cache anterior como stale
    monkeypatch.setattr(
        fom,
        "_probe_url",
        lambda url, **k: {"ok": False, "http_status": None, "final_url": url, "titulo_pagina": None, "erro": "timeout"},
    )
    res_stale = fom.collect_fomento_sources(force_refresh=True)
    assert res_stale["stale_cache"] is True
    assert res_stale["fontes_disponiveis"] > 0


def test_bcb_sicor_odata_agregacao_cache_e_fallback(monkeypatch):
    def fake_odata(url: str, **kwargs):
        if "CusteioMunicipioProduto" in url:
            return (
                {
                    "value": [
                        {
                            "Municipio": "PALMAS",
                            "codIbge": "1721000",
                            "AnoEmissao": "2025",
                            "nomeProduto": '"BOVINOS"',
                            "cdPrograma": "0050",
                            "VlCusteio": 150000.50,
                            "AreaCusteio": 42.0,
                        },
                        {
                            "Municipio": "PALMAS",
                            "codIbge": "1721000",
                            "AnoEmissao": "2025",
                            "nomeProduto": '"SOJA"',
                            "cdPrograma": "0065",
                            "VlCusteio": 250000.00,
                            "AreaCusteio": 110.5,
                        },
                    ]
                },
                None,
            )
        return (
            {
                "value": [
                    {
                        "Municipio": "PALMAS",
                        "AnoEmissao": "2025",
                        "nomeProduto": '"MÁQUINAS E EQUIPAMENTOS"',
                        "cdPrograma": "0065",
                        "VlInvest": 320000.00,
                        "AreaInvest": 0.0,
                    }
                ]
            },
            None,
        )

    monkeypatch.setattr(fom, "_odata_get_json", fake_odata)
    res = fom.get_credito_rural_municipio("Palmas", ano=2025)
    assert res["disponivel"] is True
    assert res["codigo_ibge"] == "1721000"
    assert res["total_custeio_rs"] == 400000.50
    assert res["total_investimento_rs"] == 320000.00
    assert res["total_credito_rural_rs"] == 720000.50
    assert res["area_financiada_ha"] == 152.5
    assert res["qtd_registros_custeio"] == 2
    assert res["qtd_registros_investimento"] == 1
    assert res["principais_produtos"][0]["produto"] == "MÁQUINAS E EQUIPAMENTOS"

    # Se BCB cair depois, preserva dado em cache como stale
    monkeypatch.setattr(fom, "_odata_get_json", lambda *a, **k: (None, "timeout"))
    res_stale = fom.get_credito_rural_municipio("1721000", ano=2025, force_refresh=True)
    assert res_stale["disponivel"] is True
    assert res_stale["stale_cache"] is True
    assert res_stale["total_credito_rural_rs"] == 720000.50

    # Município sem cache prévio em falha NÃO fabrica R$ 0,00
    res_fail = fom.get_credito_rural_municipio("Gurupi", ano=2025)
    assert res_fail["disponivel"] is False
    assert res_fail["total_credito_rural_rs"] is None


def test_endpoints_fomento_vocacao_e_bcb_sicor(monkeypatch):
    client = TestClient(app)

    r_fom = client.get("/territorial/fomento?vocacao_tag=irrigacao_fruticultura")
    assert r_fom.status_code == 200
    d_fom = r_fom.json()
    assert d_fom["versao_tabela"] == fom.FOMENTO_TABLE_VERSION
    assert d_fom["fapto_vs_fapt_to"]["distintas"] is True
    assert d_fom["total"] >= 3
    assert any(p["codigo"] == "PLANO_SAFRA_2026_2027_PROIRRIGA_EMPRESARIAL" for p in d_fom["programas"])
    assert len(d_fom["pendencias_verificacao"]) >= 8

    r_opp = client.get("/territorial/opportunities?vocacao_tag=turismo_ecoturismo")
    assert r_opp.status_code == 200
    d_opp = r_opp.json()
    assert d_opp["vocacao_tag_filter"] == "turismo_ecoturismo"
    assert d_opp["total"] >= 2
    assert all("turismo_ecoturismo" in (o.get("vocacao_tags") or []) for o in d_opp["opportunities"])

    r_mun = client.get("/territorial/municipalities/Formoso do Araguaia/opportunities")
    assert r_mun.status_code == 200
    d_mun = r_mun.json()
    assert "irrigacao_fruticultura" in d_mun["vocacao_tags"]
    assert d_mun["fomento_roteado"]["total_roteados"] >= 1
    assert len(d_mun["oportunidades"]) == d_mun["total_oportunidades"]

    # Endpoint BCB MDCR/SICOR fail-open quando rede indisponível -> HTTP 200 honesto
    monkeypatch.setattr(fom, "_odata_get_json", lambda *a, **k: (None, "offline"))
    r_bcb_fail = client.get("/territorial/municipalities/Palmas/credito-rural?ano=2025")
    assert r_bcb_fail.status_code == 200
    assert r_bcb_fail.json()["disponivel"] is False
    assert r_bcb_fail.json()["total_credito_rural_rs"] is None

    # Município inexistente -> 404
    assert client.get("/territorial/municipalities/NaoExiste999/credito-rural").status_code == 404


def test_static_index_fomento_ui_e_js_valido():
    html = STATIC_INDEX.read_text(encoding="utf-8")
    assert 'id="oppVocacaoTagSelect"' in html
    assert "Plano Safra" in html
    assert "CEF FINISA" in html
    assert "FAPT-TO" in html
    assert "drawerBcbSicorBox" in html
    assert "/credito-rural" in html

    node_bin = shutil.which("node")
    if not node_bin:
        return
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.DOTALL)
    combined = "\n;\n".join(scripts)
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tmp:
        tmp.write(combined)
        tmp_path = Path(tmp.name)
    try:
        res = subprocess.run([node_bin, "--check", str(tmp_path)], capture_output=True, text=True)
        assert res.returncode == 0, f"Erro JS em static_index.html: {res.stderr}"
    finally:
        tmp_path.unlink(missing_ok=True)
