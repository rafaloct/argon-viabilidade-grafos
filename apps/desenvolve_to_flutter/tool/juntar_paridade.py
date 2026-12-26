"""Junta as partes gravadas do legado em test/fixtures/paridade_legado.json.gz."""

import gzip
import json
import sys
from pathlib import Path

# Partes grandes que nenhuma das duas telas exibe.
FORA = {
    "/projects/evaluate": [
        "projecao_mensal", "fleuriet_mensal", "checkup_basa", "endividamento_scr", "estrutura_societaria",
    ],
}
# Exibidas em lista completa (texto), sem conta própria: conferidas no E2E.
SEM = {"/projects/export/e-fno/campos"}
CREDITO = [
    "parecer", "resumo", "bloqueadores", "verificacoes_prioritarias",
    "atencao_geral", "perguntas_cliente", "mitigacao_sugerida",
    "complementos_solicitados", "disclaimer",
]

casos = {}
for i in range(4):
    casos.update(json.loads(Path(f"{sys.argv[1]}_{i}.json").read_text()))
for caso in casos.values():
    r = caso["respostas"]
    for rota in SEM:
        r.pop(rota, None)
    for rota, chaves in FORA.items():
        for chave in chaves:
            r[rota].pop(chave, None)
    r["/projects/credit-review"] = {
        k: v for k, v in r["/projects/credit-review"].items() if k in CREDITO
    }
saida = Path(__file__).parent.parent / "test/fixtures/paridade_legado.json.gz"
checklist = json.loads(Path(f"{sys.argv[1]}_checklist.json").read_text())
dados = {"checklist": checklist, "casos": dict(sorted(casos.items()))}
texto = json.dumps(dados, ensure_ascii=False, separators=(",", ":"))
saida.write_bytes(gzip.compress(texto.encode(), mtime=0))
print(saida, saida.stat().st_size, list(casos))
