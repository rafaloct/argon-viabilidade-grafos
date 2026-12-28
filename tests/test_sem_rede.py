"""A suíte não depende de site nenhum: a rede externa fica cortada."""
import os
import time

import httpx
import pytest

from src import documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

pytestmark = pytest.mark.skipif(os.environ.get("TESTES_COM_REDE") == "1", reason="rede liberada de propósito")


def test_pedido_para_fora_falha_na_hora():
    with pytest.raises(httpx.ConnectError, match="rede externa bloqueada"):
        httpx.get("https://api-publica.transferegov.gestao.gov.br/")


def test_documento_sai_sem_rede_e_sem_espera():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    inicio = time.monotonic()
    assert documents.render_pdf(result, inp, definitivo=True).startswith(b"%PDF")
    assert time.monotonic() - inicio < 15
