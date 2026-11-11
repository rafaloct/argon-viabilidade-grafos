"""Testes do enquadramento legal: fundos constitucionais, porte e linhas elegíveis."""

import pytest

from src.legal import match_financing_lines


def _match(uf="TO", rob=1_000_000.0, setor="INDUSTRIA", inovacao=False):
    return match_financing_lines(
        uf=uf, setor=setor, possui_inovacao_pdi=inovacao, rob_ano1=rob
    )


def _linhas(result):
    return [l["linha"] for l in result["linhas_elegiveis"]]


def test_to_maps_to_fno_with_alerta():
    res = _match(uf="TO")
    assert res["fundo_constitucional_competente"] == "FNO"
    assert "FNO" in res["alerta_jurisdicao_planilha"]


def test_go_maps_to_fco():
    assert _match(uf="GO")["fundo_constitucional_competente"] == "FCO"


def test_ba_maps_to_fne():
    assert _match(uf="BA")["fundo_constitucional_competente"] == "FNE"


def test_sp_maps_to_bndes_agencia():
    res = _match(uf="SP")
    assert res["fundo_constitucional_competente"] == "BNDES / Agência Estadual"


@pytest.mark.parametrize(
    "rob,expected",
    [
        (81_000, "MEI"),
        (81_001, "Microempresa"),
        (360_000, "Microempresa"),
        (360_001, "Empresa de Pequeno Porte"),
        (4_800_000, "Empresa de Pequeno Porte"),
        (4_800_001, "Médio Porte"),
        (90_000_000, "Médio Porte"),
        (90_000_001, "Grande Empresa"),
    ],
)
def test_porte_thresholds(rob, expected):
    assert expected in _match(rob=rob)["enquadramento_societario_tributario"]


def test_pronampe_only_when_rob_up_to_4_8m():
    assert any("Pronampe" in l for l in _linhas(_match(rob=4_800_000)))
    assert not any("Pronampe" in l for l in _linhas(_match(rob=4_800_001)))


def test_finep_only_with_innovation_or_cti_sector():
    assert any("FINEP" in l for l in _linhas(_match(inovacao=True)))
    assert any("FINEP" in l for l in _linhas(_match(setor="INOVACAO_CTI")))
    assert not any("FINEP" in l for l in _linhas(_match(inovacao=False, setor="INDUSTRIA")))
