"""Um JSON por município, com o que a ficha mostra das fontes gravadas no projeto. 139 arquivos e um índice.

    python -m scripts.municipios_json PASTA            # gera e mede
    python -m scripts.municipios_json PASTA --enviar   # também manda para o bucket (variáveis ARQUIVOS_R2_*)

O endereço leva a versão, que é o hash do conteúdo: ``municipios/<versao>/<ibge>.json``. Versão publicada nunca muda,
e por isso pode valer um ano. ``municipios/atual.json`` aponta a versão em uso e é o último a ser enviado.
**Nenhuma tela lê estes arquivos ainda**, e o bucket é privado: usar é decisão separada.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from src import fontes_oficiais, r2, territorial

UM_ANO = "public, max-age=31536000, immutable"


def _json(x: Any) -> bytes:
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def montar() -> tuple[str, dict[str, bytes]]:
    """(versão, arquivos). Só dado público do projeto: sem rede, sem banco, sem hora de geração dentro."""
    fontes = [d for p in sorted(fontes_oficiais.PASTA.glob("*.json")) if (d := fontes_oficiais._ler(p))]
    corpos = {}
    for m in territorial.load_to_centroides()["municipios"]:
        ibge = str(m["codigo_ibge"])
        perfil = territorial.get_municipality_profile(m["nome"])
        corpos[ibge] = {
            "codigo_ibge": int(ibge), "nome": m["nome"], "perfil": perfil,
            "fontes": {d["id"]: {**{c: d.get(c) or "" for c in ("nome", "titulo", "situacao", "base", "lido_em", "pagina", "limite")},
                                 "linhas": d["municipios"].get(ibge, [])} for d in fontes},
        }
    versao = hashlib.sha256(_json(corpos)).hexdigest()[:16]
    arquivos = {f"municipios/{versao}/{i}.json": _json({"versao": versao, **c}) for i, c in sorted(corpos.items())}
    if len(arquivos) != 139:
        raise SystemExit(f"esperava 139 municípios, vieram {len(arquivos)}")
    arquivos["municipios/atual.json"] = _json({
        "versao": versao, "arquivos": {Path(k).stem: hashlib.sha256(v).hexdigest() for k, v in arquivos.items()}})
    return versao, arquivos


def enviar(bucket: r2.R2, arquivos: dict[str, bytes]) -> int:
    """Manda o que falta. O índice vai por último: ninguém é apontado para versão pela metade."""
    atual = "municipios/atual.json"
    versao = json.loads(arquivos[atual])["versao"]
    la = {k for k, _ in bucket.lista(f"municipios/{versao}/")}
    novos = [k for k in arquivos if k != atual and k not in la]
    for k in novos:
        bucket.grava(k, arquivos[k], "application/json", {"tipo": "municipio", "sha256": hashlib.sha256(arquivos[k]).hexdigest()})
    bucket.grava(atual, arquivos[atual], "application/json", {"tipo": "indice"})
    return len(novos)


def main(argv: list[str]) -> None:
    pasta = Path(argv[0])
    versao, arquivos = montar()
    for k, v in arquivos.items():
        (pasta / k).parent.mkdir(parents=True, exist_ok=True)
        (pasta / k).write_bytes(v)
    tam = [len(v) for k, v in arquivos.items() if not k.endswith("atual.json")]
    gz = [len(gzip.compress(v, mtime=0)) for k, v in arquivos.items() if not k.endswith("atual.json")]
    print(f"versão {versao}: {len(tam)} arquivos, {sum(tam)/1024:.0f} KB no total ({sum(gz)/1024:.0f} KB comprimidos); "
          f"média {sum(tam)/len(tam)/1024:.1f} KB ({sum(gz)/len(gz)/1024:.1f} KB), maior {max(tam)/1024:.1f} KB")
    if "--enviar" in argv:
        bucket = r2.do_ambiente()
        if bucket is None:
            raise SystemExit("faltam as variáveis ARQUIVOS_R2_* neste ambiente")
        print(f"enviados: {enviar(bucket, arquivos)}")


if __name__ == "__main__":
    main(sys.argv[1:])
