"""Testes do snapshot offline dos 139 municípios do IBGE (Milestone M84).

Cobre a camada de fallback intermediária:
- sem rede E sem cache: a base usa o snapshot oficial de nomes (139/139);
- registros vindos só do snapshot são honestos (dados_parciais, cobertura
  "ibge_snapshot", sem tipologia/vocação inventadas);
- o fetch live do IBGE tem precedência absoluta sobre o snapshot;
- sem duplicação por variação de nome.
"""

import pytest

from src import territorial


@pytest.fixture(autouse=True)
def _limpa_cache_municipios():
    territorial.reset_municipios_cache()
    yield
    territorial.reset_municipios_cache()


def test_snapshot_cobre_139_sem_rede(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)

    base = territorial.get_municipalities()
    assert len(base) == territorial.TOTAL_MUNICIPIOS_TO  # 139

    cov = territorial.get_municipalities_coverage()
    assert cov["mapeados_ricos"] == len(territorial.MUNICIPALITIES_DATA)  # 119
    assert cov["total_ibge"] == 139
    assert cov["total_base"] == 139
    assert cov["fonte"] == "snapshot_ibge+base_enriquecida"


def test_snapshot_registro_parcial_honesto(monkeypatch):
    # M97: os 139 municípios já são registros ricos; o caminho parcial segue
    # honesto para nomes futuros do IBGE que ainda não tenham registro.
    monkeypatch.setattr(
        territorial, "IBGE_COMPLEMENTO_SNAPSHOT", ["Município Futuro Teste"]
    )
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)

    g = territorial.get_municipality_profile("Município Futuro Teste")
    assert g is not None
    assert g["dados_parciais"] is True
    assert g["cobertura"] == "ibge_snapshot"
    # nunca inventar tipologia/vocação/prioridade
    assert g["tipologia_pndr"] is None
    assert g["vocacao_principal"] == "não mapeado"
    assert g["prioritario_fno"] is None
    assert g["incentivos_estaduais"] == []


def test_live_ibge_tem_precedencia_sobre_snapshot(monkeypatch):
    # M97: Goiatins virou registro rico; uso um nome inexistente para exercitar
    # o ramo "município que só existe no IBGE" (dados parciais honestos).
    fake = [{"id": 1721000, "nome": "Palmas"}, {"id": 1709005, "nome": "Município Novo IBGE"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake)

    g = territorial.get_municipality_profile("Município Novo IBGE")
    assert g["cobertura"] == "ibge_apenas"
    assert g["codigo_ibge"] == 1709005
    assert territorial.get_municipalities_coverage()["fonte"] == "ibge+base_enriquecida"


def test_snapshot_sem_duplicar_nomes(monkeypatch):
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)

    keys = [
        territorial._chave_nome(m["nome"]) for m in territorial.get_municipalities()
    ]
    assert len(keys) == len(set(keys)) == 139


def test_snapshot_lista_contem_apenas_faltantes():
    # M97: os 20 municípios que faltavam foram promovidos a registro completo
    # com fontes oficiais — o snapshot fica vazio e só volta a ter nomes se o
    # IBGE criar/renomear municípios no futuro.
    embutidos = {territorial._chave_nome(m["nome"]) for m in territorial.MUNICIPALITIES_DATA}
    for nome in territorial.IBGE_COMPLEMENTO_SNAPSHOT:
        assert territorial._chave_nome(nome) not in embutidos
    assert len(territorial.IBGE_COMPLEMENTO_SNAPSHOT) == 0


def test_falha_fetch_com_cache_anterior_preserva_base(monkeypatch):
    fake = [{"id": 1, "nome": "Palmas"}, {"id": 2, "nome": "Município Novo"}]
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: fake)
    primeira = territorial.get_municipalities()

    territorial._municipios_cache["expires_at"] = 0.0
    monkeypatch.setattr(territorial, "fetch_municipios_ibge", lambda **k: None)
    segunda = territorial.get_municipalities()
    assert segunda == primeira


def test_vinte_municipios_refinados_seplan_to():
    """Garante que os 20 municípios antes no snapshot têm vocação refinada via SEPLAN-TO/IBGE."""
    vinte = {
        "Aliança do Tocantins": "Silvicultura",
        "Aragominas": "Pecuária Bovina",
        "Araguacema": "Praia da Gaivota",
        "Araguaçu": "Capital do Gado Branco",
        "Arapoema": "Agroindústria",
        "Barra do Ouro": "Pecuária Bovina",
        "Campos Lindos": "MATOPIBA",
        "Dois Irmãos do Tocantins": "Grande Rebanho",
        "Goiatins": "Extrativismo Sustentável",
        "Itapiratins": "Rio Tocantins",
        "Lagoa da Confusão": "Agricultura Irrigada",
        "Monte Santo do Tocantins": "Mineração Pontual",
        "Muricilândia": "Rio Murici",
        "Novo Jardim": "Pecuária Bovina",
        "Palmeirópolis": "Divisa GO",
        "Pindorama do Tocantins": "Jalapão",
        "Rio dos Bois": "BR-153",
        "Santa Fé do Araguaia": "Silvicultura",
        "São Bento do Tocantins": "Bico do Papagaio",
        "Tabocão": "BR-153",
    }
    assert len(territorial.MUNICIPALITIES_DATA) == 139
    prioritarios = sum(1 for m in territorial.MUNICIPALITIES_DATA if m["prioritario_fno"])
    assert prioritarios == 74

    for nome, ancora in vinte.items():
        prof = territorial.get_municipality_profile(nome)
        assert prof is not None, f"Município ausente: {nome}"
        assert prof["dados_parciais"] is False
        assert ancora in prof["vocacao_principal"], f"{nome}: esperado '{ancora}' em '{prof['vocacao_principal']}'"
