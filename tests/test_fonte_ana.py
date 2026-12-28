"""Área irrigada da ANA. Dados sintéticos; nenhuma ida à rede."""

import httpx
import pytest

from scripts.fontes import ana
from src import fontes_oficiais


def item(**extra):
    return {"attributes": {"muncd": 1721000, "nmmun": "Palmas", "totirrha": 120.04, "pivoha": 0, **extra}}


def test_areas_e_zero_informado():
    d = fontes_oficiais.conferir(ana.montar({"features": [item()]}))
    assert [(x["rotulo"], x["valor"]) for x in d["municipios"]["1721000"]] == [
        ("Área irrigada", 120.0), ("Por pivô central", 0.0)]


def test_campo_vazio_nao_vira_zero():
    d = ana.montar({"features": [item(pivoha=None)]})
    assert [x["rotulo"] for x in d["municipios"]["1721000"]] == ["Área irrigada"]


@pytest.mark.parametrize("ruim", [
    {"features": []}, {"features": [item()], "exceededTransferLimit": True}, {"features": [item(muncd=1700251)]},
    {"features": [item(nmmun="Cidade Inventada")]}, {"features": [item(), item()]},
])
def test_resposta_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        ana.montar(ruim)


def test_ana_fora_do_ar(tmp_path, monkeypatch):
    monkeypatch.setattr(fontes_oficiais, "PASTA", tmp_path)

    def cai(*a, **k):
        raise httpx.ReadTimeout("sintético")

    monkeypatch.setattr(ana.comum, "pedir", cai)
    ana.main()
    assert '"sem_leitura"' in (tmp_path / "ana.json").read_text(encoding="utf-8")
    with pytest.raises(SystemExit):   # já há arquivo: a queda não o apaga
        ana.main()
