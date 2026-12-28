"""CNPJ ativos por município, contados na base mensal aberta da Receita Federal.

A Receita publica a base inteira do CNPJ em dez arquivos de estabelecimentos, que somam alguns
gigabytes. Este leitor passa por eles sem gravar nada em disco e guarda só a contagem de cada
município do Tocantins. Nome, endereço, telefone, e-mail e número do CNPJ não são guardados.

Colunas usadas, pela ordem do layout da Receita: 6 (situação; 02 é ativa), 20 (UF) e 21 (município,
em código próprio da Receita, traduzido pelo arquivo Municipios.zip). Conferido em 27/12/2026.

Rodar (leva cerca de 1 hora; o maior arquivo tem 2,3 GB): ``python -m scripts.fontes.rfb``. Sem o mês, usa o mais novo
publicado; para escolher: ``python -m scripts.fontes.rfb 2026-12``.
"""

from __future__ import annotations

import csv
import io
import struct
import sys
import time
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import httpx

from scripts.fontes import comum

# Pasta pública da Receita; o "usuário" é o código do link publicado por ela, não uma credencial.
PASTA = "https://arquivos.receitafederal.gov.br/public.php/webdav/{mes}/{arquivo}"
LINK = "YggdBLfdninEJX9"
MESES = ("jan. fev. mar. abr. mai. jun. jul. ago. set. out. nov. dez.").split()
ATIVA = "02"


def baixar(url: str) -> Iterator[bytes]:
    """Os bytes do arquivo, retomando de onde parou quando a conexão cai."""
    pos = falhas = 0
    total = None
    with httpx.Client(auth=(LINK, ""), timeout=60) as cliente:
        while total is None or pos < total:
            try:
                with cliente.stream("GET", url, headers={"Range": f"bytes={pos}-"}) as r:
                    r.raise_for_status()
                    if r.status_code != 206:
                        raise ValueError("a Receita não aceitou retomar o arquivo")
                    total = int(r.headers["content-range"].rpartition("/")[2])
                    for bloco in r.iter_bytes(1 << 20):
                        pos += len(bloco)
                        falhas = 0
                        yield bloco
            except httpx.HTTPError:
                falhas += 1
                if falhas > 8:
                    raise
                time.sleep(3)


def linhas_do_zip(blocos: Iterable[bytes]) -> Iterator[bytes]:
    """As linhas do único arquivo do zip, abertas enquanto chegam."""
    inicio, resto, d = b"", b"", None
    for b in blocos:
        if d is None:
            inicio += b
            if len(inicio) < 30:
                continue
            nome, extra = struct.unpack("<HH", inicio[26:30])
            if len(inicio) < 30 + nome + extra:
                continue
            b, d = inicio[30 + nome + extra:], zlib.decompressobj(-15)
        if d.eof:
            continue
        *prontas, resto = (resto + d.decompress(b)).split(b"\n")
        yield from prontas
    if d is None or not d.eof:
        raise ValueError("arquivo cortado")
    if resto:
        yield resto


def contar(linhas: Iterable[bytes]) -> Counter:
    ativos: Counter = Counter()
    for bruta in linhas:
        if b';"TO";"' not in bruta:   # filtro barato; a conferência é na coluna
            continue
        c = next(csv.reader([bruta.decode("latin-1")], delimiter=";"))
        if len(c) != 30:
            raise ValueError(f"o arquivo mudou de colunas: {len(c)}")
        if c[19] == "TO" and c[5] == ATIVA:
            ativos[c[20]] += 1
    return ativos


def nomes(zip_municipios: bytes) -> dict[str, str]:
    with zipfile.ZipFile(io.BytesIO(zip_municipios)) as z:
        texto = z.read(z.namelist()[0]).decode("latin-1")
    return dict(csv.reader(io.StringIO(texto), delimiter=";"))


def montar(ativos: Counter, por_codigo: dict[str, str], mes: str) -> dict:
    tabela = comum.municipios()
    municipios = {}
    for cod, n in ativos.items():
        ibge = comum.codigo(por_codigo[cod], tabela)
        if ibge in municipios:
            raise ValueError(f"município repetido: {por_codigo[cod]}")
        municipios[ibge] = [comum.linha("CNPJ ativos", n, "n")]
    if set(municipios) != set(tabela.values()):
        raise ValueError(f"vieram {len(municipios)} municípios, e o estado tem {len(set(tabela.values()))}")
    ano, m = mes.split("-")
    return {
        "id": "rfb", "nome": "Receita Federal", "titulo": "Empresas no município",
        "pagina": f"https://arquivos.receitafederal.gov.br/index.php/s/{LINK}",
        "licenca": "não informada junto dos arquivos; crédito Receita Federal",
        "definicao": "CNPJ em situação ativa com endereço no município. Conta filial, MEI, associação, "
                     "igreja e órgão público.",
        "limite": "Ativo no cadastro não quer dizer funcionando: muita empresa para sem dar baixa.",
        "vazio": "Sem CNPJ ativo deste município na base.",
        "situacao": "lida", "motivo": "", "intermediario": "", "base": f"Base de {MESES[int(m) - 1]} {ano}",
        "lido_em": comum.agora(), "validade_dias": 60, "municipios": municipios,
    }


def mes_mais_novo(hoje: date | None = None) -> str:
    """O último mês com base publicada, procurando até quatro meses atrás."""
    hoje = hoje or date.today()
    with httpx.Client(auth=(LINK, ""), timeout=60) as cliente:
        for atras in range(4):
            m = hoje.year * 12 + hoje.month - 1 - atras
            mes = f"{m // 12}-{m % 12 + 1:02d}"
            r = cliente.head(PASTA.format(mes=mes, arquivo="Estabelecimentos9.zip"))
            if r.status_code == 200:
                return mes
            if r.status_code != 404:
                r.raise_for_status()
    raise ValueError("nenhuma base da Receita nos últimos quatro meses")


def main() -> None:
    mes = sys.argv[1] if sys.argv[1:] else mes_mais_novo()

    def url(arquivo: str) -> str:
        return PASTA.format(mes=mes, arquivo=arquivo)

    por_codigo = nomes(b"".join(baixar(url("Municipios.zip"))))
    with ThreadPoolExecutor(5) as grupo:
        partes = grupo.map(lambda i: contar(linhas_do_zip(baixar(url(f"Estabelecimentos{i}.zip")))), range(10))
        ativos = sum(partes, Counter())
    print(comum.gravar(montar(ativos, por_codigo, mes)))


if __name__ == "__main__":
    main()
