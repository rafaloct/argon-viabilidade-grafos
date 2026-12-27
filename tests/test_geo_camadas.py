"""Blocos do mapa: formato, recorte, cache, cabeçalhos e dado antigo. Sem rede."""

import copy

import pytest
from fastapi.testclient import TestClient

from src import geo_camadas as G
from src.api import app

cliente = TestClient(app)


@pytest.fixture(autouse=True)
def ligado(monkeypatch):
    monkeypatch.setenv("GEO_CAMADAS_ATIVO", "true")
    monkeypatch.setattr(G, "cache", G.Cache(G.CACHE_BYTES))


# Leitor mínimo do formato, escrito à parte do gravador.
def _campos(b):
    i, saida = 0, []

    def varint():
        nonlocal i
        n = d = 0
        while True:
            n |= (b[i] & 127) << d
            d += 7
            i += 1
            if b[i - 1] < 128:
                return n
    while i < len(b):
        t = varint()
        if t & 7 == 0:
            saida.append((t >> 3, varint()))
        else:
            tam = varint()
            saida.append((t >> 3, b[i:i + tam]))
            i += tam
    return saida


def _varints(b):
    return [v for _, v in _campos(b"".join(b"\x08" + bytes(p) for p in _partes(b)))]


def _partes(b):
    p = []
    for x in b:
        p.append(x)
        if x < 128:
            yield p
            p = []


def ler(corpo):
    (n, camada), = _campos(corpo)
    assert n == 3
    c = _campos(camada)
    chaves = [v.decode() for k, v in c if k == 3]
    valores = [(lambda k, v: v.decode() if k == 1 else (v >> 1) ^ -(v & 1))(*_campos(v)[0]) for k, v in c if k == 4]
    saida = {}
    for k, f in c:
        if k != 2:
            continue
        d = dict(_campos(f))
        m = _varints(d[2])
        aneis, cx, cy, g = [], 0, 0, iter(_varints(d[4]))
        for cmd in g:
            if cmd & 7 == 7:
                continue
            if cmd & 7 == 1:
                aneis.append([])
            for _ in range(cmd >> 3):
                a, b = next(g), next(g)
                cx, cy = cx + ((a >> 1) ^ -(a & 1)), cy + ((b >> 1) ^ -(b & 1))
                aneis[-1].append((cx, cy))
        saida[d[1]] = ({chaves[m[i]]: valores[m[i + 1]] for i in range(0, len(m), 2)}, aneis)
    assert dict(c)[15] == 2 and dict(c)[5] == G.EXTENSAO
    return saida


def area(anel):
    return sum(anel[i - 1][0] * p[1] - p[0] * anel[i - 1][1] for i, p in enumerate(anel)) / 2


def camada(poligono, **extra):
    gj = {"features": [{"type": "Feature", "properties": {"id": 7, "nome": "X", "cpf": "não pode sair"},
                        "geometry": {"type": "Polygon", "coordinates": poligono}}]}
    base = dict(id="teste", nome="T", credito="c", licenca="l", pagina="https://x", campos=("nome",), chave="id",
                ler=lambda: G.Leitura(gj, "2026-12-27T00:00:00+00:00"), zoom=(0, 12))
    return G.Camada(**{**base, **extra})


def usar(monkeypatch, c):
    monkeypatch.setitem(G.CAMADAS, c.id, c)
    return c


def quadrado(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def test_desligado_nao_mostra_nada(monkeypatch):
    monkeypatch.delenv("GEO_CAMADAS_ATIVO")
    assert cliente.get("/territorial/geo/camadas").json() == {"ativa": False}
    assert cliente.get("/territorial/geo/municipios/6/23/33.mvt").status_code == 404


def test_bloco_do_estado_tem_os_139_municipios():
    r = cliente.get("/territorial/geo/municipios/4/5/8.mvt")
    assert r.status_code == 200 and r.headers["content-type"] == G.TIPO
    lidos = ler(r.content)
    assert len(lidos) == 139 and lidos[1721000][0] == {"codigo_ibge": 1721000, "nome": "Palmas"}
    assert all(area(a[0]) > 0 for _, a in lidos.values())
    assert len(r.content) < 60_000


def test_furo_gira_ao_contrario_e_so_sai_campo_permitido(monkeypatch):
    usar(monkeypatch, camada([quadrado(-40, -40, 40, 40), quadrado(-10, -10, 10, 10)]))
    corpo, _ = G.bloco("teste", 0, 0, 0)
    props, (fora, furo) = ler(corpo)[7]
    assert props == {"nome": "X"} and b"cpf" not in corpo
    assert area(fora) > 0 > area(furo)


def test_recorte_fica_dentro_da_folga_e_blocos_vizinhos_se_encostam(monkeypatch):
    usar(monkeypatch, camada([quadrado(-40, -40, 40, 40)]))
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
        _, (anel,) = ler(G.bloco("teste", 1, x, y)[0])[7]
        assert all(-G.FOLGA <= v <= G.EXTENSAO + G.FOLGA for p in anel for v in p)
        assert max(p[0] for p in anel) == G.EXTENSAO + G.FOLGA if x == 0 else min(p[0] for p in anel) == -G.FOLGA


def test_fora_da_area_do_zoom_e_da_grade():
    assert cliente.get("/territorial/geo/municipios/6/0/0.mvt").status_code == 204
    for ruim in ("13/1/1", "3/1/1", "5/32/0", "5/-1/0"):
        assert cliente.get(f"/territorial/geo/municipios/{ruim}.mvt").status_code == 404
    assert cliente.get("/territorial/geo/outra/5/1/1.mvt").status_code == 404


def test_endereco_com_versao_vale_um_ano_e_etag_poupa_o_envio():
    modelo = cliente.get("/territorial/geo/camadas").json()["camadas"][0]["blocos"]
    url = modelo.format(z=6, x=23, y=33)
    r = cliente.get(url)
    assert "immutable" in r.headers["cache-control"]
    sem_versao = cliente.get(url.split("?")[0]).headers["cache-control"]
    assert "max-age=3600" in sem_versao and "stale-if-error" in sem_versao
    r2 = cliente.get(url, headers={"If-None-Match": f'W/{r.headers["etag"]}'})
    assert r2.status_code == 304 and not r2.content


def test_cache_nao_repete_trabalho_e_respeita_o_limite():
    c = G.Cache(1000)
    assert [c.obter(("a",), lambda: b"x" * 300) for _ in range(3)] and (c.gerados, c.acertos) == (1, 2)
    c.obter(("b",), lambda: b"y" * 300)
    c.obter(("a",), lambda: b"nunca")
    c.obter(("c",), lambda: b"z" * 300)
    assert c.usado <= 1000 and ("b",) not in c._itens  # sai o menos usado


def test_falha_na_fonte_mantem_a_copia_com_aviso_e_mudanca_troca_a_versao(monkeypatch):
    gj = {"features": [{"properties": {"id": 7, "nome": "X"}, "geometry": {"type": "Polygon", "coordinates": [quadrado(-40, -40, 40, 40)]}}]}
    estado = {"gj": gj, "falha": False}
    agora = [1000.0]
    monkeypatch.setattr(G.time, "time", lambda: agora[0])

    def fonte():
        if estado["falha"]:
            raise OSError("https://x?token=segredo")
        return G.Leitura(estado["gj"], "2026-12-27T00:00:00+00:00")

    c = usar(monkeypatch, camada([], ler=fonte, validade_s=60, espera_s=600))
    corpo, cab = G.bloco("teste", 0, 0, 0)
    assert cab["X-Camada-Situacao"] == "pronta"
    estado["falha"] = True
    agora[0] += 61
    velho, cab2 = G.bloco("teste", 0, 0, 0, c.pronta().versao)
    assert velho == corpo and cab2["X-Camada-Situacao"] == "desatualizada" and cab2["Cache-Control"] == "public, max-age=300"
    assert [x["situacao"] for x in G.catalogo()["camadas"] if x["id"] == "teste"] == ["desatualizada"]
    estado["falha"], estado["gj"] = False, copy.deepcopy(gj)
    estado["gj"]["features"][0]["properties"]["nome"] = "Novo"
    agora[0] += 100
    assert G.bloco("teste", 0, 0, 0)[0] == corpo  # ainda na espera depois da falha
    agora[0] += 600
    novo, cab3 = G.bloco("teste", 0, 0, 0)
    assert ler(novo)[7][0] == {"nome": "Novo"} and cab3["ETag"] != cab["ETag"] and cab3["X-Camada-Situacao"] == "pronta"


def test_sem_nenhuma_leitura_boa_diz_que_esta_indisponivel(monkeypatch):
    def quebrada():
        raise OSError

    usar(monkeypatch, camada([], ler=quebrada))
    r = cliente.get("/territorial/geo/teste/0/0/0.mvt")
    assert r.status_code == 503 and r.headers["retry-after"] == "300" and r.headers["cache-control"] == "no-store"
    assert [x["situacao"] for x in G.catalogo()["camadas"]] == ["pronta", "indisponivel"]


def test_copia_que_ja_vem_vencida_avisa_e_bloco_gigante_e_recusado(monkeypatch):
    usar(monkeypatch, camada([], ler=lambda: G.Leitura(
        {"features": [{"properties": {"id": 1}, "geometry": {"type": "Polygon", "coordinates": [quadrado(-9, -9, 9, 9)]}}]},
        "2026-01-01", antiga=True)))
    assert G.bloco("teste", 0, 0, 0)[1]["X-Camada-Situacao"] == "desatualizada"
    monkeypatch.setattr(G, "BLOCO_MAX_BYTES", 10)
    assert cliente.get("/territorial/geo/teste/0/0/0.mvt").status_code == 413
