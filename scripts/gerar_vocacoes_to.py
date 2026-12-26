"""Gera src/vocacoes_to.json: vocações dos 139 municípios só com fonte primária.

Regra única: o município recebe a categoria quando o indicador oficial está na
média dos 139 municípios ou acima dela. Energia exige usina renovável em
operação com 1 MW ou mais; turismo, presença no Mapa do Turismo Brasileiro.

Uso: python scripts/gerar_vocacoes_to.py   (rede; xlrd para a planilha do MTur)
"""

from __future__ import annotations

import csv
import io
import json
import unicodedata
from datetime import date
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "src" / "vocacoes_to.json"
CENTROIDES = RAIZ / "src" / "static" / "geo" / "to_centroides.json"
API = "https://servicodados.ibge.gov.br/api/v3/agregados"
SIGA = (
    "https://dadosabertos.aneel.gov.br/dataset/6d90b77c-c5f5-4d81-bdec-7bc619494bb9/"
    "resource/11ec447d-698d-4ab8-977f-b424d5deee6a/download/siga-empreendimentos-geracao.csv"
)
MTUR = (
    "https://dados.turismo.gov.br/pt_BR/dataset/569d8d6f-78df-46e9-88eb-009b4d033ada/"
    "resource/dd05d926-ceaf-4259-87bc-541e159151e7/download/relatorio_mapa_2019_layout_mkt.xls"
)
MIN_USINA_KW = 1000.0

# tag, indicador, unidade, pesquisa, tabela, ano, [(variável, classificação)]
IBGE = [
    ("graos_soja_milho", "Valor da produção de grãos (arroz, feijão, milho, soja e sorgo)", "mil reais",
     "IBGE, Produção Agrícola Municipal", 5457, 2025, [(215, "782[40102,40112,40122,40124,40125]")]),
    ("pecuaria_corte_leite", "Rebanho bovino", "cabeças",
     "IBGE, Pesquisa da Pecuária Municipal", 3939, 2025, [(105, "79[2670]")]),
    ("pecuaria_corte_leite", "Produção de leite", "mil litros",
     "IBGE, Pesquisa da Pecuária Municipal", 74, 2025, [(106, "80[2682]")]),
    ("piscicultura_pesca", "Valor da produção de peixes de criação", "mil reais",
     "IBGE, Pesquisa da Pecuária Municipal", 3940, 2025, [(215, "654[79366]")]),
    ("agroindustria_alimentos", "Empresas de fabricação de alimentos", "empresas",
     "IBGE, Cadastro Central de Empresas", 9418, 2024, [(2585, "12762[116911]")]),
    ("irrigacao_fruticultura", "Valor da produção de frutas", "mil reais",
     "IBGE, Produção Agrícola Municipal", 5457, 2025,
     [(215, "782[40092,40120,40121,40136,40145,40261,40263,40151,40152,40262,40149,45982,83399]")]),
    ("silvicultura_bioeconomia", "Valor da extração vegetal não madeireira e da silvicultura", "mil reais",
     "IBGE, Produção da Extração Vegetal e da Silvicultura", 289, 2025,
     [(145, "193[3402,3411,3416,3420,3423,3438]")]),
    ("logistica_armazenagem", "Empresas de transporte rodoviário de carga e de armazenagem", "empresas",
     "IBGE, Cadastro Central de Empresas", 9418, 2024, [(2585, "12762[117495,117522]")]),
    ("industria_servicos_urbanos", "Valor adicionado da indústria e dos serviços privados", "mil reais",
     "IBGE, Produto Interno Bruto dos Municípios", 5938, 2021, [(517, ""), (6575, "")]),
]


def _num(v: str) -> float:
    try:
        return float(v)
    except ValueError:  # "-", "...", "X": sem valor publicado
        return 0.0


def _chave(nome: str) -> str:
    n = unicodedata.normalize("NFKD", nome.strip().lower())
    return "".join(c for c in n if c.isalnum())


def _ibge(cli: httpx.Client, tabela: int, ano: int, consultas: list) -> dict[int, float]:
    soma: dict[int, float] = {}
    for var, classe in consultas:
        url = f"{API}/{tabela}/periodos/{ano}/variaveis/{var}?localidades=N6[N3[17]]"
        dados = cli.get(url + (f"&classificacao={classe}" if classe else "")).raise_for_status().json()
        for resultado in dados[0]["resultados"]:
            for s in resultado["series"]:
                cod = int(s["localidade"]["id"])
                soma[cod] = soma.get(cod, 0.0) + _num(s["serie"][str(ano)])
    return soma


def main() -> None:
    muns = json.loads(CENTROIDES.read_text(encoding="utf-8"))["municipios"]
    nomes = {int(m["codigo_ibge"]): m["nome"] for m in muns}
    por_nome = {_chave(n): c for c, n in nomes.items()}
    assert len(nomes) == 139
    saida: dict[int, list[dict]] = {c: [] for c in nomes}
    with httpx.Client(timeout=60, follow_redirects=True) as cli:
        for tag, indicador, unidade, pesquisa, tabela, ano, consultas in IBGE:
            valores = _ibge(cli, tabela, ano, consultas)
            if tabela == 289:  # a silvicultura fica em outra tabela da mesma pesquisa
                for c, v in _ibge(cli, 291, ano, [(143, "194[0]")]).items():
                    valores[c] = valores.get(c, 0.0) + v
            media = sum(valores.values()) / 139
            for c, v in valores.items():
                if v >= media:
                    saida[c].append({
                        "tag": tag, "indicador": indicador, "valor": round(v, 2), "unidade": unidade,
                        "media_estadual": round(media, 2), "vezes_media": round(v / media, 1),
                        "fonte": f"{pesquisa}, tabela {tabela}", "ano": ano,
                        "url": f"https://sidra.ibge.gov.br/tabela/{tabela}",
                    })

        usinas: dict[int, float] = {}
        texto = cli.get(SIGA).raise_for_status().content.decode("utf-8-sig")
        base_siga = ""
        for r in csv.DictReader(io.StringIO(texto), delimiter=";"):
            base_siga = r["DatGeracaoConjuntoDados"]
            if r["DscFaseUsina"] != "Operação" or r["DscOrigemCombustivel"] in ("Fóssil", "Nuclear"):
                continue
            kw = float(r["MdaPotenciaFiscalizadaKw"].replace(",", ".") or 0)
            if kw < MIN_USINA_KW:
                continue
            for m in r["DscMuninicpios"].split(","):
                nome, _, uf = m.strip().rpartition(" - ")
                if uf == "TO":
                    c = por_nome[_chave(nome)]
                    usinas[c] = usinas.get(c, 0.0) + kw
        for c, kw in usinas.items():
            saida[c].append({
                "tag": "energia_solar_renovavel",
                "indicador": "Usinas renováveis em operação de 1 MW ou mais no município ou na divisa dele",
                "valor": round(kw / 1000, 1), "unidade": "MW", "media_estadual": None, "vezes_media": None,
                "fonte": "ANEEL, Sistema de Informações de Geração (SIGA)", "ano": int(base_siga[:4]),
                "url": "https://dadosabertos.aneel.gov.br/dataset/siga-sistema-de-informacoes-de-geracao-da-aneel",
            })

        import xlrd

        plan = xlrd.open_workbook(file_contents=cli.get(MTUR).raise_for_status().content).sheet_by_index(0)
        sem_par = []
        for i in range(1, plan.nrows):
            _, uf, regiao, nome, categoria = plan.row_values(i)
            regiao = str(regiao).replace('Jalapao', 'Jalapão')  # a planilha do MTur vem sem o til
            if uf != "TO":
                continue
            c = por_nome.get(_chave(nome))
            if c is None:
                sem_par.append(nome)
                continue
            saida[c].append({
                "tag": "turismo_ecoturismo", "indicador": f"Consta no Mapa do Turismo, região {regiao}",
                "valor": None, "unidade": f"categoria {categoria}", "media_estadual": None, "vezes_media": None,
                "fonte": "Ministério do Turismo, Mapa do Turismo Brasileiro 2019-2021", "ano": 2019,
                "url": "https://dados.turismo.gov.br/dataset/mapa-do-turismo-brasileiro",
            })
        assert not sem_par, sem_par

    # Primeiro o que mais se destaca da média; energia e turismo não têm média.
    for l in saida.values():
        l.sort(key=lambda e: -(e["vezes_media"] or 0))
    SAIDA.write_text(json.dumps({
        "consultado_em": date.today().isoformat(),
        "regra": "O município recebe a categoria quando o indicador oficial está na média dos 139 municípios ou "
                 "acima dela. Energia exige usina renovável em operação com 1 MW ou mais; turismo, presença no "
                 "Mapa do Turismo Brasileiro.",
        "limite": "Mostra atividade registrada em estatística oficial. Não é aptidão, potencial nem indicação de "
                  "investimento. Os anos variam por fonte, e a última edição do Mapa do Turismo em dados abertos "
                  "é a de 2019.",
        "municipios": {str(c): saida[c] for c in sorted(saida)},
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
