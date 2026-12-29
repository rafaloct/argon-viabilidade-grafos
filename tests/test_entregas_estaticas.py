"""139 JSONs e PMTiles: completos, com versão que sai do conteúdo e sem envio pela metade."""

import json

import pytest

from scripts import municipios_json, pmtiles_camadas


class _Balde:
    def __init__(self, cai_em=None):
        self.ordem, self.cai_em = [], cai_em

    def lista(self, prefixo):
        return [(k, 1) for k in self.ordem if k.startswith(prefixo)]

    def grava(self, chave, corpo, tipo, metadados=None, se_etag=None):
        if len(self.ordem) == self.cai_em:
            raise RuntimeError("caiu")
        self.ordem.append(chave)


def test_um_arquivo_por_municipio_com_a_versao_do_conteudo():
    versao, a = municipios_json.montar()
    assert len(a) == 140 and municipios_json.montar()[0] == versao
    p = json.loads(a[f"municipios/{versao}/1721000.json"])
    assert p["nome"] == "Palmas" and p["versao"] == versao and p["fontes"]["ibama"]["linhas"]
    assert max(map(len, a.values())) < 20_000


def test_indice_vai_por_ultimo_e_o_que_ja_subiu_nao_sobe_de_novo():
    versao, a = municipios_json.montar()
    b = _Balde(cai_em=50)
    with pytest.raises(RuntimeError):
        municipios_json.enviar(b, a)
    assert "municipios/atual.json" not in b.ordem
    b.cai_em = None
    assert municipios_json.enviar(b, a) == 89 and b.ordem[-1] == "municipios/atual.json"
    assert municipios_json.enviar(b, a) == 0


def test_pmtiles_tem_os_mesmos_blocos_do_servidor(tmp_path):
    leitor = pytest.importorskip("pmtiles.reader")
    import gzip
    f = pmtiles_camadas.gerar("municipios", tmp_path)
    with f.open("rb") as arq:
        r = leitor.Reader(leitor.MmapSource(arq))
        todos = list(pmtiles_camadas.blocos("municipios"))
        assert r.header()["max_zoom"] == 9 and len(todos) > 50
        assert all(gzip.decompress(r.get(z, x, y)) == corpo for z, x, y, corpo in todos)
