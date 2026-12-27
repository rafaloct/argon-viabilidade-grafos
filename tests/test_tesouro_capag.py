"""CAPAG: recorte oficial, chave desligada por padrão e ausência sem zero."""

import importlib.util
from datetime import date
from pathlib import Path

import openpyxl
import pytest
from fastapi.testclient import TestClient

from src import tesouro_capag, territorial
from src.api import app

_spec = importlib.util.spec_from_file_location(
    "extract_capag", Path(__file__).parents[1] / "scripts" / "extract_capag.py"
)
extract_capag = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(extract_capag)


def test_desligada_por_padrao(monkeypatch):
    monkeypatch.delenv("CAPAG_ATIVA", raising=False)
    # 200 sem dado: a tela distingue "desligada" de "falhou" sem erro no console.
    assert TestClient(app).get("/territorial/capag").json() == {"ativa": False}


def test_ligada_traz_os_139_com_fonte_e_limite(monkeypatch):
    monkeypatch.setenv("CAPAG_ATIVA", "true")
    r = TestClient(app).get("/territorial/capag")
    assert r.status_code == 200
    d = r.json()
    assert (d["posicao"], d["ano_base"], d["licenca"]) == ("2026-09-01", "2025", "ODbL")
    assert "prévia" in d["limite"] and "sua empresa" in d["limite"]
    # Os códigos do recorte casam com os do nosso cadastro, um por um.
    for codigo, m in d["municipios"].items():
        perfil = territorial.get_municipality_profile(m["municipio"])
        assert perfil and str(perfil["codigo_ibge"]) == codigo, m["municipio"]
    assert len(d["municipios"]) == 139
    # Conferidos à mão na planilha oficial.
    assert d["municipios"]["1721000"]["nota"] == "B+"
    assert d["municipios"]["1718204"]["nota"] == "C"


def test_sem_dado_fica_nulo_e_zero_declarado_fica_zero():
    m = tesouro_capag.consultar()["municipios"]
    assert m["1702158"]["nota"] == "n.e."
    assert m["1702158"]["endividamento"] == {"valor": None, "nota": "n.d."}
    assert m["1721307"]["endividamento"] == {"valor": 0.0, "nota": "A"}


@pytest.mark.parametrize(
    ("nota", "icf", "trecho"),
    [
        ("A+", "Aicf", "atende ao requisito"),
        ("B", "Cicf", "atende ao requisito"),
        ("A", "Dicf", "impede a garantia"),
        ("C", "Bicf", "não atende"),
        ("n.d.", "Bicf", "não calculou"),
        ("n.e.", "Eicf", "não deu nota"),
    ],
)
def test_leitura_segue_a_portaria(nota, icf, trecho):
    assert trecho in tesouro_capag.leitura(nota, icf)


def test_avisa_quando_ja_pode_haver_posicao_nova():
    assert not tesouro_capag.consultar(date(2026, 12, 27))["pode_haver_mais_nova"]
    assert tesouro_capag.consultar(date(2027, 3, 1))["pode_haver_mais_nova"]


def _planilha(caminho, linhas):
    wb = openpyxl.Workbook()
    aba = wb.active
    aba.title = "Prévia da CAPAG"
    aba.append([None, None, "CAPAG Ano Base 2025"])
    aba.append([*extract_capag.COLUNAS, None, "CAPAG"])
    for linha in linhas:
        aba.append(linha)
    wb.save(caminho)


def test_extracao_recusa_planilha_incompleta(tmp_path):
    arq = tmp_path / "x.xlsx"
    base = ["B", 0.1, "A", 0.9, "B", "n.d.", "n.d.", "Bicf", None, "CAPAG Ano Base 2025", None, "D"]
    _planilha(arq, [[1700000 + i, f"M{i}", "TO", *base] for i in range(138)])
    with pytest.raises(SystemExit):
        extract_capag.extrair(arq)
    _planilha(arq, [[1700000 + i, f"M{i}", "TO", *base] for i in range(139)] + [[1, "X", "GO", *base]])
    ano, m = extract_capag.extrair(arq)
    assert ano == "2025" and len(m) == 139
    assert m["1700000"]["nota"] == "B"
    assert m["1700000"]["liquidez_relativa"] == {"valor": None, "nota": "n.d."}


def test_escolhe_a_posicao_mais_nova():
    r = [
        {"name": "Capag Municípios 2026 - 01/06/2026", "url": "https://x.invalid/a.xlsx"},
        {"name": "Capag Municípios 2026 - 01/09/2026", "url": "https://x.invalid/b.xlsx"},
        {"name": "Metadados", "url": "https://x.invalid/m.pdf"},
    ]
    assert extract_capag.recurso_mais_novo({"result": {"resources": r}}) == (
        "https://x.invalid/b.xlsx", "2026-09-01",
    )
