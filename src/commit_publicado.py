"""Commit que gerou a imagem, para comparar o publicado com o esperado."""

from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

_SHA = re.compile(r"[0-9a-f]{40}")
ARQUIVO = Path(__file__).resolve().parent.parent / "COMMIT"


def ler_git(pasta: Path) -> str:
    """Resolve o HEAD de uma pasta .git sem precisar do programa git."""
    try:
        head = (pasta / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head if _SHA.fullmatch(head) else ""
        ref = head[5:]
        solto = pasta / ref
        if solto.is_file():
            sha = solto.read_text(encoding="utf-8").strip()
            return sha if _SHA.fullmatch(sha) else ""
        for linha in (pasta / "packed-refs").read_text(encoding="utf-8").splitlines():
            sha, _, nome = linha.partition(" ")
            if nome == ref and _SHA.fullmatch(sha):
                return sha
    except (OSError, UnicodeDecodeError):
        pass
    return ""


@lru_cache(maxsize=1)
def atual() -> str | None:
    try:
        sha = ARQUIVO.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return sha if _SHA.fullmatch(sha) else None


if __name__ == "__main__":
    print(ler_git(Path(sys.argv[1])))
