"""F03 — a aba de solvência não pode afirmar folga de caixa em projeto que não paga a dívida."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

HTML = Path(__file__).resolve().parent.parent / "src" / "static_index.html"


def _leitura(solv):
    if not shutil.which("node"):
        pytest.skip("node ausente")
    fonte = re.search(r"    function leituraSolvencia\(solv\) \{.*?\n    \}\n", HTML.read_text(encoding="utf-8"), re.S)
    codigo = f"{fonte.group(0)}\nconsole.log(JSON.stringify(leituraSolvencia({json.dumps(solv)})))"
    saida = subprocess.run(["node", "-e", codigo], capture_output=True, text=True, timeout=30, check=True)
    return json.loads(saida.stdout)


def _solvencia(fator_preco):
    entrada = MinimumViableProjectInputs()
    entrada.preco_venda_principal_kg *= fator_preco
    return FinancialViabilityDAG(entrada).evaluate()["solvencia_bancaria"]


def test_projeto_inviavel_nao_diz_que_ha_folga():
    solv = _solvencia(0.8)
    assert solv["media_icsd"] == -3.04 and solv["politica"]["aprovado"] is False
    leitura = _leitura(solv)
    assert leitura["cobre"] is False
    assert "não paga o serviço da dívida" in leitura["frase"] and "com folga" not in leitura["frase"]


def test_projeto_aprovado_mantem_a_frase():
    leitura = _leitura(_solvencia(1.0))
    assert leitura["cobre"] is True and "suporta com folga" in leitura["frase"]


@pytest.mark.parametrize("politica,trecho", [
    ({"aprovado": False, "dscr_minimo_observado": 1.1}, "sem a folga exigida"),
    ({"aprovado": False, "dscr_minimo_observado": 0.99}, "não paga"),
    ({"aprovado": False, "dscr_minimo_observado": None}, "Não há dado suficiente"),
    ({"aprovado": "true"}, "Não há dado suficiente"),
    (None, "Não há dado suficiente"),
])
def test_na_duvida_nao_afirma_folga(politica, trecho):
    leitura = _leitura({"politica": politica})
    assert leitura["cobre"] is False and trecho in leitura["frase"]


def test_frase_de_folga_so_existe_na_leitura_condicional():
    assert HTML.read_text(encoding="utf-8").count("suporta com folga") == 1
