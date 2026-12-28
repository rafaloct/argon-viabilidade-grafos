"""Estações da ANA. Dados sintéticos; nenhuma ida à rede."""

import pytest

from scripts.fontes import hidroweb
from src import fontes_oficiais


def est(codigo, **extra):
    return {"codigoestacao": codigo, "UF_Estacao": "TO", "Municipio_Nome": "PALMAS", "Operando": "1",
            "Tipo_Estacao": "Pluviometrica", "Tipo_Estacao_Telemetrica": "0", **extra}


def test_conta_so_as_que_operam():
    d = fontes_oficiais.conferir(hidroweb.montar([
        est("1"), est("2", Tipo_Estacao="Fluviometrica", Tipo_Estacao_Telemetrica="1"), est("3", Operando="0"),
        est("4", Municipio_Nome="GURUPI", Operando="0")]))
    assert {x["rotulo"]: x["valor"] for x in d["municipios"]["1721000"]} == {
        "Estações em operação": 2, "Medem chuva": 1, "Medem rio": 1, "Enviam dado à distância": 1}
    assert list(d["municipios"]) == ["1721000"]   # só estação parada: a ficha diz que não há


@pytest.mark.parametrize("ruim", [
    [], [est("1"), est("1")], [est("1", UF_Estacao="GO")], [est("1", Municipio_Nome="CIDADE INVENTADA")],
    [est("1", Operando=None)], [est("1", Tipo_Estacao="Outra")],
])
def test_resposta_ruim_e_erro(ruim):
    with pytest.raises(ValueError):
        hidroweb.montar(ruim)


def test_sem_credencial_avisa_e_nao_vai_a_rede(monkeypatch):
    monkeypatch.delenv("ANA_HIDROWEB_IDENTIFICADOR", raising=False)
    monkeypatch.delenv("ANA_HIDROWEB_SENHA", raising=False)
    monkeypatch.setattr(hidroweb, "_pedir", lambda *a, **k: pytest.fail("foi à rede"))
    with pytest.raises(SystemExit, match="Sem a credencial"):
        hidroweb.main()


def test_credencial_recusada_nao_aparece_no_aviso(monkeypatch):
    monkeypatch.setenv("ANA_HIDROWEB_IDENTIFICADOR", "ident-sintetico")
    monkeypatch.setenv("ANA_HIDROWEB_SENHA", "senha-sintetica")
    monkeypatch.setattr(hidroweb, "_pedir", lambda *a, **k: {"items": {}})
    with pytest.raises(SystemExit) as e:
        hidroweb.main()
    assert "sintetic" not in str(e.value)
