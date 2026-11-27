"""Avaliador paralelo do Corpus Strangler (FILA-STRAN-01).

``compute_case_metrics`` é o worker pickável usado tanto pelo gerador
(``scripts/generate_strangler_corpus.py``) quanto pelo harness
(``scripts/run_strangler_harness.py``) via ``ProcessPoolExecutor``: valida o
domínio MVPS, roda o motor Python e devolve ``{path: valor}`` no formato
canônico de :func:`src.strangler_report.extract_strangler_metrics`.

Devolve ``None`` quando o caso é fora de domínio (``validate()`` rejeita) ou
quando uma métrica não pode ser extraída (não-finito/tipo não comparável) —
o chamador decide entre descartar (geração) ou registrar falha (harness).
"""

from __future__ import annotations

import dataclasses
from typing import Any, Dict, Optional

from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.strangler_report import extract_strangler_metrics

MVPS_FIELDS = {f.name for f in dataclasses.fields(MinimumViableProjectInputs)}


def compute_case_metrics(inputs: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Roda o motor Python sobre ``inputs`` e extrai as métricas do contrato.

    ``inputs`` é restrito aos campos MVPS e fixa o modo corrigido
    (``corrigir_bugs_planilha_legada=True``) — a paridade nominal dos motores.
    """
    clean = {k: v for k, v in inputs.items() if k in MVPS_FIELDS}
    clean["corrigir_bugs_planilha_legada"] = True
    try:
        mvps = MinimumViableProjectInputs(**clean)
        mvps.validate()
        result = FinancialViabilityDAG(mvps).evaluate()
        return extract_strangler_metrics(result)
    except Exception:
        return None
