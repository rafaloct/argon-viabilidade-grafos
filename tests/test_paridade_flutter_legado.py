"""A gravação usada nos testes do app Flutter tem de ser a resposta do motor atual.

`apps/desenvolve_to_flutter/test/paridade_legado_test.dart` compara as telas com
uma gravação do `/legado`. Se o motor mudar e a gravação ficar velha, aquele
teste seguiria verde sem provar nada; este falha e manda regravar.
"""

import gzip
import json
import math
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

FIXTURE = (
    Path(__file__).parent.parent
    / "apps/desenvolve_to_flutter/test/fixtures/paridade_legado.json.gz"
)
CASOS = json.loads(gzip.decompress(FIXTURE.read_bytes()))["casos"]
SECOES = [
    "indicadores_viabilidade",
    "usos_e_fontes",
    "dre_detalhada",
    "fluxo_caixa_detalhado",
    "cronograma_divida",
    "cronograma_mensal_divida",
    "solvencia_bancaria",
    "capital_giro_detalhado",
    "analise_estresse",
    "analise_regime_tributario",
]


def iguais(a, b, onde=""):
    if isinstance(a, dict) and isinstance(b, dict):
        assert a.keys() == b.keys(), onde
        for k in a:
            iguais(a[k], b[k], f"{onde}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        assert len(a) == len(b), onde
        for i, (x, y) in enumerate(zip(a, b)):
            iguais(x, y, f"{onde}[{i}]")
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        assert math.isclose(a, b, rel_tol=1e-9, abs_tol=0.005), f"{onde}: {a} != {b}"
    else:
        assert a == b, onde


@pytest.mark.parametrize("nome", CASOS)
def test_gravacao_do_legado_e_a_resposta_do_motor_atual(nome):
    caso = CASOS[nome]
    cliente = TestClient(app)

    def pedir(rota, **extras):
        r = cliente.post(rota, json={"inputs": caso["payload"], **extras})
        assert r.status_code == 200, r.text
        return r.json()

    gravado = caso["respostas"]
    atual = pedir("/projects/evaluate")
    for secao in SECOES:
        iguais(gravado["/projects/evaluate"][secao], atual[secao], secao)
    iguais(gravado["/projects/sensitivity"], pedir("/projects/sensitivity"))
    iguais(
        gravado["/projects/monte-carlo"],
        pedir("/projects/monte-carlo", iterations=2048, seed=42),
    )
