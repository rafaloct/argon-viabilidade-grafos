"""Testes da normalização vocacao_principal -> vocacao_tags (FILA-TAX-02).

Valida:
- Taxonomia fechada com exatamente as 10 tags da Spec §5.1;
- 100% dos 139 municípios com >= 1 tag válida, sem duplicatas, e todas as 10
  tags cobertas na base;
- Campo puramente aditivo: ``vocacao_principal`` e schema anterior intactos;
- Registro parcial IBGE desconhecido (``dados_parciais=True``) mantém
  ``vocacao_tags == []`` sem inventar vocação;
- Filtro ``?vocacao_tag=`` em ``GET /territorial/municipalities`` (combinado
  com ``region``/``search`` e tag desconhecida);
- Propagação no frontend (``src/static_index.html``).
"""

from __future__ import annotations

from pathlib import Path
import re

import pytest
from fastapi.testclient import TestClient

from src import territorial
from src.api import app

EXPECTED_TAGS = {
    "graos_soja_milho",
    "pecuaria_corte_leite",
    "piscicultura_pesca",
    "agroindustria_alimentos",
    "irrigacao_fruticultura",
    "silvicultura_bioeconomia",
    "energia_solar_renovavel",
    "logistica_armazenagem",
    "turismo_ecoturismo",
    "industria_servicos_urbanos",
}

STATIC_INDEX = Path(__file__).resolve().parent.parent / "src" / "static_index.html"


@pytest.fixture(autouse=True)
def _limpa_cache_municipios():
    territorial.reset_municipios_cache()
    yield
    territorial.reset_municipios_cache()


def test_taxonomia_fechada_dez_tags_spec():
    tax = territorial.list_vocacao_taxonomia()
    assert len(tax) == 10
    ids = [item["id"] for item in tax]
    assert len(set(ids)) == 10
    assert set(ids) == EXPECTED_TAGS
    assert territorial.VALID_VOCACAO_TAGS == EXPECTED_TAGS
    for item in tax:
        assert item["label"].strip()
        assert item["descricao"].strip()


def test_100pct_139_municipios_com_ao_menos_uma_tag_valida(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)

    assert len(territorial.MUNICIPALITIES_DATA) == 139
    muns = territorial.get_municipalities()
    assert len(muns) == 139

    cobertas: set[str] = set()
    for m in muns:
        tags = m.get("vocacao_tags")
        assert isinstance(tags, list), f"{m['nome']}: vocacao_tags não é list"
        assert len(tags) >= 1, f"{m['nome']}: sem vocacao_tags ({m.get('vocacao_principal')})"
        assert len(tags) == len(set(tags)), f"{m['nome']}: tags duplicadas {tags}"
        assert set(tags) <= EXPECTED_TAGS, f"{m['nome']}: tags fora da taxonomia {tags}"
        assert isinstance(m.get("vocacao_principal"), str) and m["vocacao_principal"].strip()
        cobertas.update(tags)

    # Todas as 10 tags da taxonomia são usadas na base estadual
    assert cobertas == EXPECTED_TAGS


def test_casos_semanticos_especificos_e_edge_cases():
    # "Melancia" não pode disparar falso positivo de "mel" -> agroindustria_alimentos
    formoso = territorial.get_municipality_profile("Formoso do Araguaia")
    assert formoso is not None
    assert "graos_soja_milho" in formoso["vocacao_tags"]
    assert "irrigacao_fruticultura" in formoso["vocacao_tags"]
    assert "agroindustria_alimentos" not in formoso["vocacao_tags"]

    palmas = territorial.get_municipality_profile("Palmas")
    assert palmas is not None
    assert "Serviços Avançados" in palmas["vocacao_principal"]
    assert "logistica_armazenagem" in palmas["vocacao_tags"]
    assert "industria_servicos_urbanos" in palmas["vocacao_tags"]

    mateiros = territorial.get_municipality_profile("Mateiros")
    assert mateiros is not None
    assert "silvicultura_bioeconomia" in mateiros["vocacao_tags"]
    assert "turismo_ecoturismo" in mateiros["vocacao_tags"]

    pedro_afonso = territorial.get_municipality_profile("Pedro Afonso")
    assert pedro_afonso is not None
    assert {
        "graos_soja_milho",
        "pecuaria_corte_leite",
        "agroindustria_alimentos",
        "energia_solar_renovavel",
    } <= set(pedro_afonso["vocacao_tags"])

    assert territorial.normalize_vocacao_tags(None) == []
    assert territorial.normalize_vocacao_tags("") == []
    assert territorial.normalize_vocacao_tags("não mapeado") == []


def test_registro_ibge_apenas_nao_inventa_vocacao_tags(monkeypatch):
    fake = [{"id": 1721000, "nome": "Palmas"}, {"id": 1700001, "nome": "Município Novo IBGE"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake)

    novo = territorial.get_municipality_profile("Município Novo IBGE")
    assert novo is not None
    assert novo["dados_parciais"] is True
    assert novo["vocacao_principal"] == "não mapeado"
    assert novo["vocacao_tags"] == []


def test_endpoint_territorial_municipalities_filtro_vocacao_tag(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    client = TestClient(app)

    # Sem filtro: schema retrocompativel + campos aditivos
    r_all = client.get("/territorial/municipalities")
    assert r_all.status_code == 200
    d_all = r_all.json()
    assert d_all["total"] == 139
    assert d_all["region_filter"] is None
    assert d_all["search_filter"] is None
    assert d_all["vocacao_tag_filter"] is None
    assert len(d_all["vocacao_taxonomia"]) == 10
    assert all("vocacao_principal" in m and "vocacao_tags" in m for m in d_all["municipalities"])

    # Filtro ?vocacao_tag=piscicultura_pesca
    r_pis = client.get("/territorial/municipalities?vocacao_tag=piscicultura_pesca")
    assert r_pis.status_code == 200
    d_pis = r_pis.json()
    assert d_pis["vocacao_tag_filter"] == "piscicultura_pesca"
    assert d_pis["total"] > 0
    assert d_pis["total"] < 139
    assert all("piscicultura_pesca" in m["vocacao_tags"] for m in d_pis["municipalities"])
    assert any(m["nome"] == "Aguiarnópolis" for m in d_pis["municipalities"])

    # Filtro combinado ?region=Jalapão&vocacao_tag=turismo_ecoturismo
    r_comb = client.get("/territorial/municipalities?region=Jalapão&vocacao_tag=turismo_ecoturismo")
    assert r_comb.status_code == 200
    d_comb = r_comb.json()
    assert d_comb["total"] >= 1
    assert all(
        m["regiao"] == "Jalapão" and "turismo_ecoturismo" in m["vocacao_tags"]
        for m in d_comb["municipalities"]
    )
    assert any(m["nome"] == "Mateiros" for m in d_comb["municipalities"])

    # Tag inexistente retorna 200 com lista vazia (mesmo contrato de region/search)
    r_empty = client.get("/territorial/municipalities?vocacao_tag=tag_inexistente")
    assert r_empty.status_code == 200
    assert r_empty.json()["total"] == 0
    assert r_empty.json()["municipalities"] == []

    # Endpoints individuais preservam vocacao_principal e expõem vocacao_tags
    r_det = client.get("/territorial/municipalities/Palmas")
    assert r_det.status_code == 200
    assert "vocacao_principal" in r_det.json()
    assert "logistica_armazenagem" in r_det.json()["vocacao_tags"]

    r_opp = client.get("/territorial/municipalities/Palmas/opportunities")
    assert r_opp.status_code == 200
    mun_opp = r_opp.json()["municipio"]
    assert "vocacao_principal" in mun_opp
    assert "industria_servicos_urbanos" in mun_opp["vocacao_tags"]


def test_frontend_propaga_filtro_e_labels_vocacao_tags():
    html_text = STATIC_INDEX.read_text(encoding="utf-8")
    assert 'id="munVocacaoTagSelect"' in html_text
    assert "vocacao_tag=${encodeURIComponent(vocTag)}" in html_text
    # As vocações aparecem por extenso na oportunidade e na ficha do município
    assert "_vocacoesTexto(o.vocacao_tags)" in html_text
    assert "_vocacoesTexto(mun.vocacao_tags)" in html_text

    # Todas as 10 tags presentes no select e no mapa VOCACAO_TAG_LABELS
    select_match = re.search(
        r'<select id="munVocacaoTagSelect"[^>]*>(.*?)</select>',
        html_text,
        flags=re.DOTALL,
    )
    assert select_match, "select #munVocacaoTagSelect não encontrado"
    select_body = select_match.group(1)
    for tag in EXPECTED_TAGS:
        assert f'value="{tag}"' in select_body, f"option ausente para {tag}"
        assert f"{tag}:" in html_text, f"label JS ausente em VOCACAO_TAG_LABELS para {tag}"
