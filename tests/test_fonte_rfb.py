"""CNPJ ativos por município. Linhas sintéticas; nenhuma ida à rede."""

import io
import zipfile
from collections import Counter

import pytest

from scripts.fontes import comum, rfb
from src import fontes_oficiais


def linha(situacao="02", uf="TO", municipio="0001", rua="RUA A"):
    c = ["0"] * 30
    c[5], c[13], c[19], c[20] = situacao, rua, uf, municipio
    return ";".join(f'"{x}"' for x in c)


def zipado(texto):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("dados.csv", texto.encode("latin-1"))
    return b.getvalue()


def picado(b, n):
    return [b[i:i + n] for i in range(0, len(b), n)]


TODOS = {f"{i:04d}": nome for i, nome in enumerate(sorted(
    {ibge: nome for nome, ibge in comum.municipios().items()}.values()))}


@pytest.mark.parametrize("tamanho", [1, 7, 100_000])
def test_conta_so_ativo_do_tocantins(tamanho):
    texto = "\n".join([linha(), linha(), linha(situacao="08"), linha(municipio="0002", rua="PRAÇA; B"),
                       linha(uf="GO", rua='X";"TO";"'.replace('"', '""'))]) + "\n"
    assert rfb.contar(rfb.linhas_do_zip(picado(zipado(texto), tamanho))) == {"0001": 2, "0002": 1}


def test_arquivo_cortado_e_erro():
    b = zipado("\n".join(linha(rua=str(i)) for i in range(500)))
    with pytest.raises(ValueError):
        list(rfb.linhas_do_zip([b[:200]]))


def test_coluna_que_mudou_e_erro():
    with pytest.raises(ValueError):
        rfb.contar([(linha() + ';"nova"').encode()])


def test_monta_os_139_municipios():
    d = fontes_oficiais.conferir(rfb.montar(Counter({c: 5 for c in TODOS}), TODOS, "2026-12"))
    assert len(d["municipios"]) == 139 and d["base"] == "Base de dez. 2026"
    assert d["municipios"]["1721000"] == [{"rotulo": "CNPJ ativos", "valor": 5, "unidade": "n"}]


def test_municipio_que_falta_ou_nome_desconhecido_e_erro():
    with pytest.raises(ValueError):
        rfb.montar(Counter({c: 5 for c in list(TODOS)[1:]}), TODOS, "2026-12")
    with pytest.raises(ValueError):
        rfb.montar(Counter({"0000": 1}), {"0000": "CIDADE INVENTADA"}, "2026-12")
