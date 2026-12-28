"""Número digitado na tela da equipe: a mesma leitura do aplicativo (18.000 é dezoito mil)."""

import json
import re

import pytest

from test_login_equipe import HTML, _funcao, _roda_js

FUNCOES = "\n".join(_funcao(f) for f in ("lerNumero", "numeroNoCampo", "_comoFoiLido"))
MILHARES = re.search(r"^    const _MILHARES = .*;$", HTML, re.M).group(0)


def _roda(expressao):
    return _roda_js(f"{MILHARES}\n{FUNCOES}\nconsole.log(JSON.stringify({expressao}));")


@pytest.mark.parametrize("texto,valor", [
    ("18.000", 18000), ("2.000.000", 2000000), ("18.000,50", 18000.5), ("1.540", 1540), ("1,540", 1.54), ("2,20", 2.2),
    ("2.20", 2.2), ("0.050", 0.05), ("18000", 18000), (" 1 000 ", 1000), ("-3,5", -3.5), ("0", 0), ("78623.5", 78623.5),
    ("", None), ("8x", None), ("1,2,3", None), ("abc", None), ("Infinity", None), ("1e5", None)])
def test_leitura(texto, valor):
    assert _roda(f"[lerNumero({json.dumps(texto)})]") == [valor]   # NaN vira null no JSON


@pytest.mark.parametrize("n", [1.125, 78623.5, 2.42, 134221.86, 18000, 0.05, 1.54, 2000000, 0.1 + 0.2])
def test_numero_do_sistema_volta_igual_do_campo(n):
    """1.125 escrito com ponto seria relido como 1125."""
    assert _roda(f"lerNumero(numeroNoCampo({n!r}))") == n


@pytest.mark.parametrize("texto,trecho", [
    ("1.540", "Lido como 1540, sem casas decimais. Se for decimal, use vírgula: 1,540."),
    ("2.20", "Lido como 2,2."), ("2,20", ""), ("2.000.000", ""), ("18000", ""), ("abc.d", "")])
def test_aviso_desfaz_a_duvida(texto, trecho):
    assert _roda(f"_comoFoiLido({json.dumps(texto)})") == trecho


def test_todo_campo_de_numero_usa_a_leitura_nova():
    assert 'type="number"' not in HTML
    campos = re.findall(r"<input[^>]*data-numero[^>]*>", HTML)
    assert len(campos) == 34 and all('inputmode="decimal"' in c for c in campos)
    # O valor inicial de cada campo é lido como foi escrito, com vírgula.
    assert not [c for c in campos if re.search(r'value="[^"]*\.', c)]
    # parseFloat leria 18.000 como 18: só sobra onde não há digitação de número.
    assert len(re.findall(r"parseFloat\(", HTML)) == 4


def test_texto_que_nao_e_numero_para_o_calculo():
    corpo = _funcao("evaluateProject")
    assert corpo.index("_recusaNumeroIlegivel()") < corpo.index("getSimulatorInputs()")
    assert "_recusaNumeroIlegivel()" in _funcao("trilhaFinish")
