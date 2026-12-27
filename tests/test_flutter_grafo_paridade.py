"""Paridade antigo × Flutter do grafo de rastreio (fatia 1 do Cytoscape).

Falha se o motor antigo (`src/engine.py`) mudar blocos, regras ou estrutura do
grafo sem regenerar a tabela Dart e o fixture do app Flutter:
    python apps/desenvolve_to_flutter/tool/gerar_grafo_paridade.py
"""

import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GERADOR = RAIZ / "apps" / "desenvolve_to_flutter" / "tool" / "gerar_grafo_paridade.py"


def test_tabela_dart_e_fixture_em_dia_com_motor_antigo():
    proc = subprocess.run(
        [sys.executable, str(GERADOR), "--check"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
