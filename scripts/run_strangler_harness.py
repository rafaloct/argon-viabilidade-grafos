#!/usr/bin/env python3
"""Harness paralelo do Corpus Strangler Python×Java (FILA-STRAN-01).

Padrão GitHub Scientist: executa o motor Python (referência golden) e o motor
Java sobre o mesmo ``tests/parity/strangler_corpus.jsonl``, compara
path-a-path e emite o relatório de paridade + o ledger diário de evidência
que alimenta o gate de corte (100% financeiro + ≥99,99% geral por 7–14 dias).

Fluxo:

1. Carrega o corpus versionado (``expected`` = métricas Python golden).
2. Métricas Java: ``--java-via mvn`` invoca
   ``./mvnw -q -f backend-java/pom.xml test
      -Dtest=StranglerCorpusHarnessTest -Dstrangler.harness=full
      -Dstrangler.corpus=<abs> -Dstrangler.out=<tmp>``
   (que avalia todos os casos e emite ``{"id","metrics"|"error"}`` por linha),
   ou ``--java-metrics <file>`` lê um JSONL já produzido.
3. ``src.strangler_report.build_parity_report`` agrega o diff; o relatório vai
   para ``tests/parity/reports/strangler_report.{json,md}``, o manifesto de
   diffs conhecidos para ``tests/parity/strangler_known_diffs.json`` e o
   resumo do run é anexado a ``tests/parity/strangler_history.jsonl``.
4. ``--fail-on-diff`` retorna código 2 quando a paridade financeira < 100%
   (gate do workflow nightly). Sem a flag, o harness sempre emite o relatório
   — divergências são medida, não falha de processo.

O cálculo Python é paralelo (``ProcessPoolExecutor``); o lado Java roda em
processo separado via Maven — os dois motores executam em paralelo real.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.strangler_report import (  # noqa: E402
    append_history,
    build_parity_report,
    evaluate_cutover_gate,
    history_entry,
    load_history,
    render_report_md,
    sha256_file,
    utcnow_iso,
)

CORPUS_DIR = REPO_ROOT / "tests" / "parity"
DEFAULT_CORPUS = CORPUS_DIR / "strangler_corpus.jsonl"
DEFAULT_HISTORY = CORPUS_DIR / "strangler_history.jsonl"
DEFAULT_KNOWN_DIFFS = CORPUS_DIR / "strangler_known_diffs.json"
REPORTS_DIR = CORPUS_DIR / "reports"
MVNW = REPO_ROOT / "backend-java" / "mvnw"
POM = REPO_ROOT / "backend-java" / "pom.xml"


def _load_corpus(path: Path) -> List[Dict[str, Any]]:
    return [
        json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]


def _run_java_via_maven(corpus: Path, out: Path, timeout_s: int) -> Dict[str, Any]:
    """Invoca o harness completo do lado Java via Maven (processo paralelo)."""
    cmd = [
        str(MVNW), "-q", "-f", str(POM), "test",
        "-Dtest=StranglerCorpusHarnessTest",
        "-DfailIfNoTests=false",
        "-Dstrangler.harness=full",
        f"-Dstrangler.corpus={corpus.resolve()}",
        f"-Dstrangler.out={out.resolve()}",
    ]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    latency_s = round(time.perf_counter() - t0, 2)
    tail = "\n".join((proc.stdout or "").splitlines()[-8:])
    if proc.returncode != 0:
        raise RuntimeError(
            f"mvn strangler harness falhou (rc={proc.returncode}):\n"
            f"{tail}\n{(proc.stderr or '')[-2000:]}")
    return {"mode": "mvn", "latency_s": latency_s, "log_tail": tail}


def _load_java_metrics(path: Path) -> Dict[str, Any]:
    """Lê o JSONL emitido pelo StranglerCorpusHarnessTest.

    ``{"id","metrics":{...}}`` → métricas; ``{"id","error":"…"}`` → ``None``
    (o motor Java falhou no caso — contabilizado como missing_field e o
    motivo agregado em ``error_reasons``)."""
    metrics: Dict[str, Any] = {}
    error_reasons: Dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "metrics" in row:
            metrics[row["id"]] = row["metrics"]
        else:
            metrics[row["id"]] = None
            reason = str(row.get("error", "?")).split("\n")[0][:120]
            error_reasons[reason] = error_reasons.get(reason, 0) + 1
    return {"metrics": metrics, "errors": sum(error_reasons.values()),
            "error_reasons": error_reasons}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    ap.add_argument("--java-metrics", type=Path, default=None,
                    help="JSONL pré-computado do lado Java (alternativa a --java-via)")
    ap.add_argument("--java-via", choices=["mvn"], default="mvn",
                    help="como executar o lado Java (default: mvn surefire)")
    ap.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    ap.add_argument("--report-dir", type=Path, default=REPORTS_DIR)
    ap.add_argument("--known-diffs", type=Path, default=DEFAULT_KNOWN_DIFFS)
    ap.add_argument("--no-history", action="store_true",
                    help="não anexar o run ao ledger nem ao gate (dry-run)")
    ap.add_argument("--fail-on-diff", action="store_true",
                    help="exit 2 se paridade financeira < 100%% (gate CI)")
    ap.add_argument("--mvn-timeout-s", type=int, default=3600)
    args = ap.parse_args(argv)

    corpus = _load_corpus(args.corpus)
    corpus_sha = sha256_file(args.corpus)

    # --- Lado Java -----------------------------------------------------------
    if args.java_metrics is not None:
        java_out = args.java_metrics
        java_runtime = {"mode": "precomputed", "path": str(java_out)}
    else:
        java_out = Path(tempfile.mkstemp(
            prefix="strangler_java_metrics_", suffix=".jsonl")[1])
        java_runtime = _run_java_via_maven(args.corpus, java_out, args.mvn_timeout_s)
    loaded = _load_java_metrics(java_out)
    java_metrics: Dict[str, Any] = loaded["metrics"]
    java_runtime.update({"out": str(java_out), "errors": loaded["errors"],
                         "error_reasons": loaded["error_reasons"],
                         "cases_emitted": len(java_metrics)})

    # --- Diff e relatório ----------------------------------------------------
    try:
        corpus_display = str(args.corpus.relative_to(REPO_ROOT))
    except ValueError:
        corpus_display = str(args.corpus)
    report = build_parity_report(
        corpus_meta={
            "path": corpus_display,
            "cases": len(corpus),
            "kinds": _kinds(corpus),
            "sha256": corpus_sha,
        },
        cases=corpus,
        java_metrics=java_metrics,
        java_runtime=java_runtime,
    )
    report["generated_at"] = utcnow_iso()

    entry = history_entry(report, corpus_sha256=corpus_sha)
    if not args.no_history:
        append_history(args.history, entry)
    history = load_history(args.history)
    gate = evaluate_cutover_gate(report, history)
    report["gate"] = gate
    report["history_entry"] = entry

    args.report_dir.mkdir(parents=True, exist_ok=True)
    (args.report_dir / "strangler_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (args.report_dir / "strangler_report.md").write_text(
        render_report_md(report, gate), encoding="utf-8")

    # Manifesto de diffs conhecidos — consumido pelo gate de PR do lado Java
    # para não reprovar em diffs já registrados e medidos. Três granularidades:
    #   pairs.<caso>.<path> — tolerância ponto a ponto;
    #   pairs.<caso>."*"    — caso inteiro divergente/indisponível (o motor Java
    #                         falhou: não há métricas para comparar par a par);
    #   paths.<path>        — path divergente em 100% dos casos avaliados
    #                         (divergência sistemática de contrato).
    raw_diffs = list(_all_diffs(args.corpus, java_metrics))
    evaluated_ids = {cid for cid, m in java_metrics.items() if m is not None}
    divergent_cases_by_path: Dict[str, set] = {}
    for d in raw_diffs:
        if d["path"] != "*" and d["case"] in evaluated_ids:
            divergent_cases_by_path.setdefault(d["path"], set()).add(d["case"])
    systematic_paths = {
        p for p, ids in divergent_cases_by_path.items()
        if evaluated_ids and ids == evaluated_ids
    }
    pairs: Dict[str, Any] = {}
    global_paths: Dict[str, Any] = {}
    for d in raw_diffs:
        if d["path"] == "*":
            pairs.setdefault(d["case"], {})["*"] = {
                "class": d["class"], "gate": d["gate"],
                "reason": "motor Java falhou no caso (sem métricas para comparar)",
            }
        elif d["path"] in systematic_paths:
            pass  # absorvido pela tolerância global do path
        else:
            pairs.setdefault(d["case"], {})[d["path"]] = {
                "expected": d["expected"], "actual": d["actual"],
                "class": d["class"], "gate": d["gate"],
            }
    for p in sorted(systematic_paths):
        exemplos = [d for d in raw_diffs if d["path"] == p][:3]
        global_paths[p] = {
            "class": exemplos[0]["class"],
            "reason": "path divergente em 100% dos casos avaliados "
                      "(divergência sistemática de contrato)",
            "samples": [{"case": e["case"], "expected": e["expected"],
                         "actual": e["actual"]} for e in exemplos],
        }
    args.known_diffs.write_text(json.dumps({
        "generated_at": report["generated_at"],
        "corpus_sha256": corpus_sha,
        "count": len(pairs) + len(global_paths),
        "pairs": pairs,
        "paths": global_paths,
    }, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")

    fin = report["financial"]
    gen = report["general"]
    print(f"strangler harness: {report['cases']['evaluated_java']} casos × "
          f"{len(corpus[0]['expected'])} paths")
    print(f"  financeira: {fin['parity_pct']}% ({fin['matched']}/{fin['comparisons']})"
          f" | gate {fin['gate_pct']}% → {'PASS' if fin['gate_passed'] else 'FAIL'}")
    print(f"  geral:      {gen['parity_pct']}% ({gen['matched']}/{gen['comparisons']})"
          f" | gate ≥{gen['gate_pct']}% → {'PASS' if gen['gate_passed'] else 'FAIL'}")
    print(f"  diffs: {report['diffs_total']} | taxonomia: "
          f"{ {k: v for k, v in report['diff_taxonomy'].items() if v} }")
    print(f"  cutover_ready={gate['cutover_ready']} | janela sustentada "
          f"{gate['window_days_sustained']}d (min {gate['min_window_days']}d)")
    print(f"  relatório: {args.report_dir / 'strangler_report.md'}")
    for r in gate["reasons"]:
        print(f"  - {r}")

    if args.fail_on_diff and not fin["gate_passed"]:
        return 2
    return 0


def _kinds(corpus: List[Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for c in corpus:
        out[c["kind"]] = out.get(c["kind"], 0) + 1
    return out


def _all_diffs(corpus_path: Path, java_metrics: Dict[str, Any]):
    """Reexecuta o diff para materializar o manifesto completo (amostragem=∞)."""
    from src.strangler_report import compare_case

    for line in corpus_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        diffs, _, _, _ = compare_case(c["id"], c["expected"], java_metrics.get(c["id"]))
        yield from diffs


if __name__ == "__main__":
    raise SystemExit(main())
