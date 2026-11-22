"""Testes do parser monetário pt-BR único (AUD-MET-03/04 — FIX-MET-03)."""
import pytest

from src import credit_review, endividamento_scr, numparse


@pytest.mark.parametrize("raw,esperado", [
    ("1.500.000", 1_500_000.0),
    ("R$ 250.000", 250_000.0),
    ("R$ 1.000", 1_000.0),
    ("250.000", 250_000.0),
    ("1.234,56", 1_234.56),
    ("1234.56", 1_234.56),
    ("0.500", 0.5),
    ("12,5", 12.5),
    ("1,234.56", 1_234.56),
])
def test_parse_number_formatos_inequivocos(raw, esperado):
    assert numparse.parse_number(raw) == esperado


def test_parse_number_us_thousands():
    assert numparse.parse_number("1,200", us_thousands=True) == 1_200.0
    assert numparse.parse_number("1,200") == 1.2


@pytest.mark.parametrize("raw", ["1.2.3", "abc", "", "nan", "inf", "1,2,3"])
def test_parse_number_rejeita_invalidos(raw):
    with pytest.raises(ValueError):
        numparse.parse_number(raw)


def test_parse_number_dot_thousands_false_trata_ponto_como_decimal():
    assert numparse.parse_number("1.500", dot_thousands=False) == 1.5


def test_to_float_erro_preenche_errors_e_devolve_default():
    errors = []
    assert numparse.to_float("abc", 7.0, errors=errors, campo="valor") == 7.0
    assert len(errors) == 1 and "valor" in errors[0]


@pytest.mark.parametrize("raw", [None, "", True])
def test_to_float_vazio_ou_bool_devolve_default_sem_erro(raw):
    errors = []
    assert numparse.to_float(raw, 3.0, errors=errors) == 3.0
    assert errors == []


def test_scr_string_nao_parseavel_gera_alerta_e_achado_prioritario():
    scr = endividamento_scr.avaliar_endividamento_scr([{
        "banco": "Banco do Brasil",
        "saldo_devedor_rs": "abc",
        "valor_contratado_rs": "2.000.000",
    }])
    assert scr["alertas_parse"], "esperava alertas_parse com campo não parseável"
    assert any("saldo_devedor_rs" in a for a in scr["alertas_parse"])
    assert scr["dividas"][0]["avisos_parse"]

    itens = credit_review._build_verificacoes(
        {}, {}, {}, {}, {}, {}, endiv_scr=scr,
    )
    assert any("não interpretável" in i["item"] for i in itens)
