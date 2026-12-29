#!/usr/bin/env python3
"""Regenera ``rules/fno/manifest.json`` com o SHA-256 de cada arquivo de regra
e de cada ato oficial arquivado (FILA-RULES-01).

O manifest é a âncora de integridade do ruleset: ``src/rules_fno.py`` recusa
(fail-closed) qualquer arquivo não listado ou com hash divergente. Rodar após
editar/criar arquivos em ``rules/fno/`` e commitar o manifest resultante.

Uso::

    python scripts/build_rules_manifest.py [rules_dir]

Sem argumento, usa ``rules/fno`` relativo à raiz do repositório.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

RULES_DIR_DEFAULT = Path(__file__).resolve().parent.parent / "rules" / "fno"
MANIFEST_NAME = "manifest.json"
SCHEMA_MANIFEST = "desenvolveto.rules-manifest/v1"
RULESET = "fno"
VERSAO = "2026.12.28-rules02"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_manifest(rules_dir: Path) -> dict:
    arquivos = {}
    for path in sorted(rules_dir.glob("*.json")):
        if path.name == MANIFEST_NAME:
            continue
        arquivos[path.name] = sha256_file(path)
    atos = {}
    atos_dir = rules_dir / "atos"
    if atos_dir.is_dir():
        for path in sorted(atos_dir.iterdir()):
            if path.is_file():
                atos[f"atos/{path.name}"] = sha256_file(path)
    return {
        "schema": SCHEMA_MANIFEST,
        "ruleset": RULESET,
        "versao": VERSAO,
        "emitido_em": date.today().isoformat(),
        "arquivos": arquivos,
        "atos": atos,
    }


def main() -> int:
    rules_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else RULES_DIR_DEFAULT
    if not rules_dir.is_dir():
        print(f"rules_dir inexistente: {rules_dir}", file=sys.stderr)
        return 2
    manifest = build_manifest(rules_dir)
    out = rules_dir / MANIFEST_NAME
    out.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=False) + "\n",
        encoding="utf-8",
    )
    print(f"manifest -> {out} ({len(manifest['arquivos'])} regras, {len(manifest['atos'])} atos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
