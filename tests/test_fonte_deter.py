"""Avisos do DETER por município. Dados sintéticos; nenhuma ida à rede."""

from datetime import date

import httpx
import pytest

from scripts.fontes import deter as D
from src import fontes_oficiais

DE, ATE = date(2026, 11, 1), date(2026, 12, 1)
CAB = "FID,classname,view_date,areamunkm,municipality\n"


def test_soma_so_corte_e_converte_para_hectare():
    linhas = D.ler_csv(CAB + "a.1,DESMATAMENTO_CR,2026-11-02,0.5,GOIATINS\na.2,DESMATAMENTO_CR,2026-11-03,0.25,GOIATINS\n"
                       "a.3,CICATRIZ_DE_QUEIMADA,2026-11-03,9,GOIATINS\n", DE, ATE)
    d = fontes_oficiais.conferir(D.montar(linhas, date(2025, 12, 1), ATE))
    assert [(x["rotulo"], x["valor"], x["unidade"]) for x in d["municipios"]["1709005"]] == [
        ("Avisos em 12 meses", 2, "n"), ("Área somada dos avisos", 75.0, "ha")]
    assert d["base"] == "Imagens de 01/12/2025 a 30/11/2026"


@pytest.mark.parametrize("texto,motivo", [
    ("<html>Portal</html>", "tabela"), ("", "tabela"),
    (CAB + "a,DESMATAMENTO_CR,2026-10-31,1,PALMAS\n", "fora do pedido"),
    (CAB + "a,CLASSE_NOVA,2026-11-02,1,PALMAS\n", "classe desconhecida")])
def test_resposta_ruim_e_erro(texto, motivo):
    with pytest.raises((ValueError, IndexError), match=motivo):
        D.ler_csv(texto, DE, ATE)


def test_resposta_no_limite_e_corte(monkeypatch):
    monkeypatch.setattr(D, "LIMITE", 1)
    with pytest.raises(ValueError, match="cortada"):
        D.ler_csv(CAB + "a,DESMATAMENTO_CR,2026-11-02,1,PALMAS\n", DE, ATE)


def test_doze_meses_completos_sem_buraco():
    m = D.meses(date(2026, 12, 27))
    assert len(m) == 12 and m[0] == (date(2025, 12, 1), date(2026, 1, 1)) and m[-1] == (DE, ATE)
    assert all(a[1] == b[0] for a, b in zip(m, m[1:]))


def test_pedido_nao_traz_mapa_nem_identificacao():
    _, p = D.pedido(*D.CAMADAS[0], DE, ATE)
    assert set(p["propertyName"].split(",")) == {"classname", "view_date", "areamunkm", "municipality"}
    assert "uf='TO'" in p["CQL_FILTER"]


def test_municipio_desconhecido_e_nenhum_aviso_sao_erro():
    with pytest.raises(ValueError, match="desconhecido"):
        D.montar([("BALSAS", 1.0)], DE, ATE)
    with pytest.raises(ValueError, match="nenhum aviso"):
        D.montar([], DE, ATE)


def test_servico_fora_do_ar(monkeypatch, tmp_path):
    def cai(*_):
        raise httpx.ConnectTimeout("fora")

    monkeypatch.setattr(D, "baixar", cai)
    monkeypatch.setattr(fontes_oficiais, "PASTA", tmp_path)
    D.main()   # sem arquivo: grava que não houve leitura, sem número
    d = fontes_oficiais.conferir(__import__("json").loads((tmp_path / "deter.json").read_text("utf-8")))
    assert d["situacao"] == "sem_leitura" and not d["municipios"]
    with pytest.raises(SystemExit, match="anterior fica"):
        D.main()
