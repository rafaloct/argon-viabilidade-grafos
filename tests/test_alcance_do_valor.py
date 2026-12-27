"""Valor de linha nacional ou regional nunca sai como se fosse do Tocantins."""

import pytest

from src import opportunities


@pytest.fixture
def base(monkeypatch):
    def so_cadastro(snapshot):
        return [{**o, "cobertura": "snapshot"} for o in snapshot]

    monkeypatch.setattr(opportunities.opportunities_feed, "get_opportunities", so_cadastro)
    return {o["id"]: o for o in opportunities.list_opportunities()}


def test_fno_familiar_e_da_regiao_norte(base):
    a = base["OPP-FNO-AF-024"]["valor_alcance"]
    assert a["confirmado"] and a["abrangencia"] == "Região Norte" and "Tocantins" in a["aviso"]


@pytest.mark.parametrize("ident", ["OPP-SAFRA-PRONAF-012", "OPP-SAFRA-PRONAMP-013", "OPP-SAFRA-PROIRRIGA-014"])
def test_plano_safra_e_do_pais(base, ident):
    assert base[ident]["valor_alcance"]["abrangencia"] == "Brasil"


@pytest.mark.parametrize("ident", ["OPP-BASA-008", "OPP-BASA-009"])
def test_fno_sem_fonte_fica_sem_confirmacao(base, ident):
    a = base[ident]["valor_alcance"]
    assert a["confirmado"] is False and a["abrangencia"] is None


def test_nenhum_titulo_promete_dotacao_do_tocantins(base):
    assert not [o["titulo"] for o in base.values() if "Dotação Tocantins" in o["titulo"]]


def test_todo_valor_do_cadastro_diz_o_alcance(base):
    assert all("valor_alcance" in o for o in base.values() if o.get("valor_global"))


def test_leitura_automatica_e_item_sem_valor_ficam_como_vieram():
    assert opportunities.alcance_do_valor({"cobertura": "live", "valor_global": 10}) is None
    assert opportunities.alcance_do_valor({"cobertura": "snapshot", "valor_global": None}) is None
