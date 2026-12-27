"""Refaz os números de distribuição municipal do artigo a partir da base guardada."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

D = Path(__file__).parent / "dados"
base = json.loads((D / "oportunidades-2026-12-26.json").read_text("utf-8"))
regioes = json.loads((D / "regioes.json").read_text("utf-8"))

valor, qtd, emendas = defaultdict(float), Counter(), []
for o in base["opportunities"]:
    d = o.get("detalhes") or {}
    destino = o["municipios_elegiveis"]
    if not (d.get("parlamentar") or d.get("autor")) or len(destino) != 1:
        continue
    if "IMPED" in o["status"].upper():
        continue
    valor[destino[0]] += o["valor_global"]
    qtd[destino[0]] += 1
    emendas.append(o["valor_global"])

total = sum(emendas)
ordem = sorted(valor.values(), reverse=True)
print(f"registros {len(base['opportunities'])}; emendas {len(emendas)}; municípios {len(valor)}")
print(f"total {total:.2f}; mediana municipal {median(ordem):.2f}; mediana da emenda {median(emendas):.2f}")
print(f"cinco maiores {sum(ordem[:5]) / total:.1%}; dez maiores {sum(ordem[:10]) / total:.1%}")
for r in sorted(set(regioes.values())):
    nomes = [n for n, x in regioes.items() if x == r]
    print(r, len(nomes), sum(n in valor for n in nomes), sum(qtd[n] for n in nomes),
          round(sum(valor[n] for n in nomes if n in valor), 2))
