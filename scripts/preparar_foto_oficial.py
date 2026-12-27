"""Confere e prepara foto oficial de parlamentar: tira metadados e registra a origem.

    python scripts/preparar_foto_oficial.py                     confere todas (sem rede)
    python scripts/preparar_foto_oficial.py nova.jpg --id 123 --nome "Nome" --data AAAA-MM-DD

A foto é baixada à mão da página oficial da Câmara. O script não baixa, não procura
rosto e não adivinha quem é: o nome e o número vêm do cadastro da Câmara.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from src.foto_metadados import FotoInvalida, limpar, metadados  # noqa: E402

PASTA = RAIZ / "apps/desenvolve_to_flutter/assets/parlamentares"
REGISTRO = RAIZ / "docs/fotos-oficiais.json"
CAMPOS = ("id", "nome", "pagina", "arquivo_original", "coletado_em", "sha256_original", "sha256_publicado",
          "metadados_retirados")


def _sha(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def problemas(registro: dict, pasta: Path) -> list[str]:
    achados = []
    por_id = {f["id"]: f for f in registro["fotos"]}
    if len(por_id) != len(registro["fotos"]):
        achados.append("registro com número repetido")
    achados += [f"{c}: vazio no registro geral" for c in ("fonte", "autor", "credito", "licenca", "termos")
                if not registro.get(c)]
    arquivos = {p.name for p in pasta.iterdir()}
    achados += [f"{n}: arquivo sem registro" for n in sorted(arquivos - {f"{i}.jpg" for i in por_id})]
    for i, foto in por_id.items():
        achados += [f"{i}: falta {c}" for c in CAMPOS if c not in foto or foto[c] in ("", None)]
        if f"{i}.jpg" not in arquivos:
            achados.append(f"{i}: registro sem arquivo")
            continue
        dados = (pasta / f"{i}.jpg").read_bytes()
        if _sha(dados) != foto.get("sha256_publicado"):
            achados.append(f"{i}: arquivo diferente do registrado")
        try:
            achados += [f"{i}: tem {m}" for m in metadados(dados)]
        except FotoInvalida as exc:
            achados.append(f"{i}: {exc}")
    return achados


def incluir(registro: dict, pasta: Path, original: bytes, *, id_camara: int, nome: str, data: str) -> dict:
    limpa = limpar(original)
    foto = {
        "id": id_camara, "nome": nome,
        "pagina": f"https://www.camara.leg.br/deputados/{id_camara}",
        "arquivo_original": f"https://www.camara.leg.br/internet/deputado/bandep/{id_camara}.jpg",
        "coletado_em": date.fromisoformat(data).isoformat(),
        "sha256_original": _sha(original), "sha256_publicado": _sha(limpa),
        "metadados_retirados": metadados(original),
    }
    (pasta / f"{id_camara}.jpg").write_bytes(limpa)
    outras = [f for f in registro["fotos"] if f["id"] != id_camara]
    registro["fotos"] = sorted([*outras, foto], key=lambda f: f["id"])
    return foto


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("arquivo", nargs="?", type=Path)
    p.add_argument("--id", type=int)
    p.add_argument("--nome")
    p.add_argument("--data", help="dia em que a foto foi baixada")
    a = p.parse_args()
    registro = json.loads(REGISTRO.read_text(encoding="utf-8"))
    if a.arquivo:
        if not (a.id and a.nome and a.data):
            p.error("informe --id, --nome e --data")
        foto = incluir(registro, PASTA, a.arquivo.read_bytes(), id_camara=a.id, nome=a.nome, data=a.data)
        REGISTRO.write_text(json.dumps(registro, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("Retirado:", ", ".join(foto["metadados_retirados"]) or "nada a retirar")
        print("Falta incluir o nome e o sha256 publicado em parlamentares.dart e em static_index.html.")
    achados = problemas(registro, PASTA)
    print("\n".join(achados) or f"{len(registro['fotos'])} fotos em ordem.")
    return 1 if achados else 0


if __name__ == "__main__":
    sys.exit(main())
