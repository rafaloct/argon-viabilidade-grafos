#!/usr/bin/env python3
"""ETL TRIB-4 / fatia F1 do plano RTC (docs/vault/26_PLANO_RTC.md, §7-F1).

Extrai as tabelas oficiais da Calculadora de Tributos — Regime Regular da
Receita Federal (CBS/IBS/IS, LC 214/2025) como **snapshot versionado** em
``src/rtc_data/*.json``, para consumo offline pelo motor de viabilidade
(fatia F2 — ``src/rtc_tables.py``). Zero dependência de rede em runtime:
este script é ferramenta de desenvolvimento (ETL), re-executável a cada
release do repositório pinado.

Cadeia de verificação (Portaria Cotec nº 342/2026, DOU 13/11/2026, Seção 1,
Edição Extra B — art. 2º, §1º):

1. **SHA-1 do commit Git** (gate rígido): o clone é fixado no commit
   ``150cccbe414d4a5edea703e4f7a424af5aa222c7`` registrado no DOU. Como o
   hash do commit encadeia tree→blobs (§2º: "estrutura de diretórios,
   conteúdo dos arquivos e mensagens de commit"), ele autentica todo o
   conteúdo-fonte extraído. Divergência aborta o ETL.
2. **SHA-512 do pacote zip** (opcional, ``--zip``): o hash
   ``bdd0c850…f32143`` refere-se ao pacote ``calculadora-rtc-regime-
   regular-1.6.1.zip`` distribuído pela RFB na Plataforma CBS — não é o
   zip gerado pelo GitHub (``/archive/<sha>.zip`` tem hash diferente por
   empacotamento distinto). Quando o pacote oficial é informado, o script
   confere o SHA-512 contra o DOU; quando ausente, registra
   ``sha512_zip_conferido: null`` no ``_meta`` (honesto — não finge).

Construção do banco: em vez de ``mvnw flyway:migrate`` (requer Maven), o
script **reexecuta fielmente** os scripts ``flyway/sql`` num SQLite em
memória, na mesma ordem do Flyway (``beforeMigrate`` → baseline ``B*`` →
``V0002..V0059`` → ``afterMigrate``). Regras que reproduzem a semântica do
Flyway neste repositório (``flyway.mixed=true``):

- scripts que contêm ``PRAGMA defer_foreign_keys`` rodam dentro de uma
  transação ``BEGIN…COMMIT`` (FKs adiadas até o commit — é para isso que o
  pragma existe); falha → ``ROLLBACK`` e abort.
- os demais rodam em autocommit, pois vários contêm ``PRAGMA
  foreign_keys``/``journal_mode`` que são no-op dentro de transação (o
  próprio B0001 declara FKs inconsistentes de propósito e desliga a
  checagem; ``afterMigrate`` recria tabelas com FK off).

Ao final, ``PRAGMA foreign_key_check`` deve retornar zero violações —
integridade referencial do snapshot. Qualquer erro de script aborta.

Uso:
    python3 scripts/extract_rtc_tables.py [--out src/rtc_data] \
        [--workdir /tmp/rtc-rfb] [--keep-workdir] [--zip pacote-oficial.zip]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

# --- Fonte e verificação (Portaria Cotec nº 342/2026, art. 2º, §1º, I) ----
REPO_URL = "https://github.com/ReceitaFederal/calculadora-rtc-regime-regular"
COMMIT_PIN = "150cccbe414d4a5edea703e4f7a424af5aa222c7"
SHA512_ZIP_DOU = (
    "bdd0c8501b59718cca5c52778fc7607aa262b746dff6815eef9b4d2271b86d9e45"
    "feb04e8add7efcda1fd3f3d3dbf4201023f67fce73c470c29e757be4f32143"
)
PACOTE_ZIP = "calculadora-rtc-regime-regular-1.6.1.zip"
PORTARIA = "Portaria Cotec nº 342/2026 — DOU 13/11/2026, Seção 1, Edição Extra B"
VERSAO_PRODUTO = "1.6.1"

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "src" / "rtc_data"

# Tabelas internas do SQLite que não são dados do snapshot.
_TABELAS_IGNORAR = {"sqlite_sequence", "sqlite_stat1", "flyway_schema_history"}


class EtlError(RuntimeError):
    """Falha fatal do ETL (verificação, migração ou exportação)."""


def _run(cmd: List[str], cwd: Optional[Path] = None) -> str:
    proc = subprocess.run(
        cmd, cwd=str(cwd) if cwd else None, capture_output=True, text=True
    )
    if proc.returncode != 0:
        raise EtlError(
            f"comando falhou ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr.strip()}"
        )
    return proc.stdout.strip()


def clone_pinned(workdir: Path) -> Path:
    """Clona o repositório RFB e fixa o commit registrado na Portaria.

    Gate rígido: ``git rev-parse HEAD`` após o checkout deve igualar o
    SHA-1 do DOU — é ele que autentica todo o conteúdo (commit→tree→blob).
    """
    repo_dir = workdir / "calculadora-rtc-regime-regular"
    if (repo_dir / ".git").is_dir():
        print(f"[clone] reutilizando checkout em {repo_dir}")
    else:
        print(f"[clone] {REPO_URL} → {repo_dir}")
        _run(["git", "clone", "--quiet", REPO_URL, str(repo_dir)])
    _run(["git", "checkout", "--quiet", COMMIT_PIN], cwd=repo_dir)
    head = _run(["git", "rev-parse", "HEAD"], cwd=repo_dir)
    if head != COMMIT_PIN:
        raise EtlError(
            f"SHA-1 do commit diverge do DOU: HEAD={head} != {COMMIT_PIN} "
            f"({PORTARIA}) — abortando."
        )
    # Working tree limpo garante que o conteúdo extraído é o do commit.
    sujo = _run(["git", "status", "--porcelain"], cwd=repo_dir)
    if sujo:
        raise EtlError(f"working tree sujo após checkout — abortando:\n{sujo}")
    print(f"[verify] SHA-1 commit conferido vs DOU: {head}")
    return repo_dir


def verify_zip(zip_path: Path) -> Dict[str, Any]:
    """Confere o SHA-512 do pacote oficial (Plataforma CBS) contra o DOU.

    Divergência é falha fatal: um pacote oficial com hash diferente do
    registrado na Portaria não pode alimentar o snapshot.
    """
    h = hashlib.sha512()
    with zip_path.open("rb") as fh:
        for bloco in iter(lambda: fh.read(1 << 20), b""):
            h.update(bloco)
    observado = h.hexdigest()
    if observado != SHA512_ZIP_DOU:
        raise EtlError(
            f"SHA-512 do zip diverge do DOU:\n  observado: {observado}\n"
            f"  DOU:       {SHA512_ZIP_DOU}\n  ({PACOTE_ZIP}, {PORTARIA})"
        )
    print(f"[verify] SHA-512 do pacote '{zip_path.name}' conferido vs DOU")
    return {
        "arquivo": zip_path.name,
        "sha512_observado": observado,
        "conferido": True,
    }


def _ordenar_scripts(criacao: Path, manutencao: Path) -> List[Path]:
    """Ordem Flyway: callback beforeMigrate → baseline B* → V* crescente →
    callback afterMigrate. Versões ordenadas numericamente (V0002…V0059)."""
    scripts: List[Path] = []
    before = criacao / "beforeMigrate.sql"
    if before.is_file():
        scripts.append(before)
    baseline = sorted(
        criacao.glob("B*.sql"), key=lambda p: int(re.match(r"B(\d+)", p.name).group(1))
    )
    scripts += baseline
    scripts += sorted(
        manutencao.glob("V*.sql"),
        key=lambda p: int(re.match(r"V(\d+)", p.name).group(1)),
    )
    after = criacao / "afterMigrate.sql"
    if after.is_file():
        scripts.append(after)
    if not baseline:
        raise EtlError(f"baseline B*.sql não encontrada em {criacao}")
    return scripts


def build_sqlite(repo_dir: Path) -> sqlite3.Connection:
    """Reexecuta os scripts flyway/sql num SQLite em memória (ver docstring
    do módulo para a semântica Flyway reproduzida)."""
    flyway_sql = repo_dir / "flyway" / "sql"
    criacao, manutencao = flyway_sql / "criacao", flyway_sql / "manutencao"
    if not criacao.is_dir() or not manutencao.is_dir():
        raise EtlError(f"layout flyway/sql inesperado em {flyway_sql}")

    scripts = _ordenar_scripts(criacao, manutencao)
    con = sqlite3.connect(":memory:")
    con.isolation_level = None  # autocommit — igual ao Flyway para scripts não-transacionais
    falhas: List[str] = []
    for script in scripts:
        sql = script.read_text(encoding="utf-8")
        try:
            if "defer_foreign_keys" in sql:
                try:
                    con.executescript("BEGIN;\n" + sql + "\nCOMMIT;")
                except Exception:
                    con.execute("ROLLBACK")
                    raise
            else:
                con.executescript(sql)
        except Exception as exc:  # noqa: BLE001 — reportar todas antes de abortar
            falhas.append(f"{script.name}: {exc}")
    if falhas:
        raise EtlError(
            f"{len(falhas)} script(s) de migração falharam:\n" + "\n".join(falhas)
        )

    violacoes = con.execute("PRAGMA foreign_key_check").fetchall()
    if violacoes:
        raise EtlError(
            f"foreign_key_check reportou {len(violacoes)} violação(ões) — "
            f"snapshot não íntegro: {violacoes[:5]}"
        )
    print(f"[sqlite] {len(scripts)} scripts aplicados; foreign_key_check ok")
    return con


def _tabelas(con: sqlite3.Connection) -> List[str]:
    rows = con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows if r[0] not in _TABELAS_IGNORAR]


def _linhas_ordenadas(con: sqlite3.Connection, tabela: str) -> List[Dict[str, Any]]:
    info = con.execute(f"PRAGMA table_info({tabela})").fetchall()
    colunas = [c[1] for c in info]
    pk = [c[1] for c in sorted(info, key=lambda c: (c[5] or 9999)) if c[5]]
    order = f" ORDER BY {', '.join(pk)}" if pk else ""
    out: List[Dict[str, Any]] = []
    for row in con.execute(f"SELECT * FROM {tabela}{order}"):
        reg: Dict[str, Any] = {}
        for col, val in zip(colunas, row):
            if isinstance(val, (bytes, bytearray, memoryview)):
                raise EtlError(f"coluna BLOB não suportada: {tabela}.{col}")
            reg[col] = val
        out.append(reg)
    return out


def _versao_base_dado(con: sqlite3.Connection) -> Optional[str]:
    try:
        row = con.execute(
            "SELECT VRBD_VERSAO_BASE_DADO FROM VERSAO_BASE_DADO ORDER BY VRBD_ID DESC LIMIT 1"
        ).fetchone()
    except sqlite3.Error:
        return None
    return row[0] if row else None


def build_meta(
    tabela: Optional[str],
    total_linhas: Optional[int],
    versao_base: Optional[str],
    zip_check: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Bloco ``_meta`` exigido pela fatia F1, gravado em cada JSON."""
    verificacao: Dict[str, Any] = {
        "commit_sha1_esperado_dou": COMMIT_PIN,
        "commit_sha1_conferido": True,
        "sha512_zip_esperado_dou": SHA512_ZIP_DOU,
        "sha512_zip_conferido": bool(zip_check and zip_check["conferido"]) if zip_check else None,
        "metodo_extracao": (
            "git clone pinado + replay SQLite dos scripts flyway/sql "
            "(criacao/beforeMigrate → B0001 → V0002..V0059 → afterMigrate; "
            "transação por migração quando defer_foreign_keys) + "
            "PRAGMA foreign_key_check"
        ),
    }
    if zip_check:
        verificacao["zip_arquivo"] = zip_check["arquivo"]
    else:
        verificacao["nota_zip"] = (
            f"SHA-512 refere-se ao pacote {PACOTE_ZIP} distribuído na "
            "Plataforma CBS (não ao zip gerado pelo GitHub /archive). "
            "Reexecutar com --zip <pacote-oficial> para conferência "
            "binária completa. O conteúdo-fonte já está autenticado pelo "
            "SHA-1 do commit (Portaria art. 2º, §2º)."
        )
    meta: Dict[str, Any] = {
        "fonte": (
            "Receita Federal do Brasil — Calculadora de Tributos "
            "(Regime Regular), tabelas oficiais servidas em /dados-abertos "
            "(CST/cClassTrib, NCM/NBS, alíquotas de referência União/UF/"
            "município, fundamentações legais)"
        ),
        "repo": REPO_URL,
        "commit": COMMIT_PIN,
        "versao_produto": VERSAO_PRODUTO,
        "versao_base_dado": versao_base,
        "sha512_zip": SHA512_ZIP_DOU,
        "portaria": PORTARIA,
        "licenca": "MIT",
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "verificacao": verificacao,
    }
    if tabela:
        meta["tabela"] = tabela
        meta["linhas"] = total_linhas
    return meta


def export_snapshot(
    con: sqlite3.Connection, out_dir: Path, zip_check: Optional[Dict[str, Any]]
) -> Dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    versao_base = _versao_base_dado(con)
    tabelas = _tabelas(con)
    contagens: Dict[str, int] = {}
    for tabela in tabelas:
        info = con.execute(f"PRAGMA table_info({tabela})").fetchall()
        colunas = [c[1] for c in info]
        linhas = _linhas_ordenadas(con, tabela)
        payload = {
            "_meta": build_meta(tabela, len(linhas), versao_base, zip_check),
            "colunas": colunas,
            "dados": linhas,
        }
        destino = out_dir / f"{tabela.lower()}.json"
        destino.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        contagens[tabela] = len(linhas)

    manifesto = {
        "_meta": build_meta(None, None, versao_base, zip_check),
        "tabelas": dict(sorted(contagens.items())),
        "total_tabelas": len(contagens),
        "total_linhas": sum(contagens.values()),
    }
    manifesto["_meta"]["descricao"] = (
        "Manifesto do snapshot TRIB-4/F1 — um JSON por tabela do schema "
        "SQLite da Calculadora RTC Regime Regular."
    )
    (out_dir / "manifest.json").write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return contagens


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT, help="diretório de saída dos JSONs")
    ap.add_argument("--workdir", type=Path, default=None, help="diretório de trabalho do clone (default: tempdir)")
    ap.add_argument("--keep-workdir", action="store_true", help="não apagar o workdir ao final")
    ap.add_argument("--zip", type=Path, default=None, help=f"pacote oficial {PACOTE_ZIP} p/ conferir SHA-512 do DOU")
    args = ap.parse_args(argv)

    zip_check = verify_zip(args.zip) if args.zip else None

    if args.workdir:
        workdir = args.workdir
        workdir.mkdir(parents=True, exist_ok=True)
        repo_dir = clone_pinned(workdir)
        con = build_sqlite(repo_dir)
        contagens = export_snapshot(con, args.out, zip_check)
    else:
        with tempfile.TemporaryDirectory(prefix="rtc-rfb-") as tmp:
            repo_dir = clone_pinned(Path(tmp))
            con = build_sqlite(repo_dir)
            contagens = export_snapshot(con, args.out, zip_check)

    total = sum(contagens.values())
    print(f"[export] {len(contagens)} tabelas → {args.out} ({total} linhas)")
    for tabela, n in sorted(contagens.items()):
        print(f"  {tabela:45s} {n:>6d}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except EtlError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        sys.exit(1)
