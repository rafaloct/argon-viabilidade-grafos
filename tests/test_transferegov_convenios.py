"""Convênios do Transferegov: sem rede, sem dado pessoal, falha dita e não escondida."""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from src import transferegov_convenios as tc
from src.api import app

ROTA = "/territorial/municipalities/Palmas/convenios"


def proposta(n, **m):
    return {
        "id_proposta": n,
        "nr_proposta": f"{n}/2026",
        "ano_prop": 2026,
        "nm_proponente": "MUNICIPIO SINTETICO",
        "natureza_juridica": tc.PREFEITURA,
        "desc_orgao_sup": "MINISTERIO SINTETICO",
        "modalidade": "CONVENIO",
        "sit_proposta_grupo": "Aprovadas",
        "sit_proposta": "Proposta/Plano de Trabalho Aprovados",
        "objeto_proposta": "OBRA\n SINTETICA",
        "vl_repasse_prop": "100.0",
        "vl_contrapartida_prop": "1.0",
        "dia_fim_vigencia_proposta": "2027-01-31",
        "email_proponente": "pessoa@exemplo.invalid",
        "telefone_proponente": "000000",
        "cd_conta": "999",
        **m,
    }


def instrumento(**m):
    return {
        "nr_convenio": "900001",
        "sit_convenio_grupo": "em Execução",
        "sit_convenio": "Em execução",
        "ind_assinado": "SIM",
        "vl_repasse_conv": "90.00",
        "vl_contrapartida_conv": "2.00",
        "vl_desembolsado_conv": None,
        "dia_fim_vigenc_conv": "2028-01-31",
        "nm_resp_ex_proponente": "Pessoa Sintetica",
        **m,
    }


class Fonte:
    """Imita `_pedir` e conta as chamadas."""

    def __init__(self, paginas, instrumentos=None, base="2026-12-26T11:23:51"):
        self.paginas, self.instrumentos, self.base = paginas, instrumentos or {}, base
        self.chamadas = []

    def __call__(self, rota, **p):
        self.chamadas.append(rota)
        if rota == "data-atualizacao":
            return self.base and {"data_ultima_atualizacao": self.base}
        if rota == "propostas":
            assert p["natureza_juridica"] == tc.PREFEITURA
            dados = self.paginas[p["pagina"] - 1]
            return None if dados is None else {"data": dados, "total_pages": len(self.paginas)}
        return self.instrumentos.get(p["id_proposta"], {"data": []})


@pytest.fixture(autouse=True)
def limpo(monkeypatch, tmp_path):
    monkeypatch.setenv("TRANSFEREGOV_CONVENIOS_PASTA", str(tmp_path))
    monkeypatch.setattr(tc, "_marcador", {"valor": None, "em": 0.0, "falhou": False})
    monkeypatch.setattr(tc, "_falhou_em", {})
    monkeypatch.setattr(tc, "_em_curso", {})
    monkeypatch.setattr(tc, "_hoje", lambda: date(2026, 12, 27))

    def sem_rede(*a, **k):
        raise AssertionError("teste não pode ir à rede")

    monkeypatch.setattr(tc.httpx, "get", sem_rede)


def usar(monkeypatch, fonte):
    monkeypatch.setattr(tc, "_pedir", fonte)
    return fonte


def test_desligado_por_padrao(monkeypatch):
    monkeypatch.delenv("TRANSFEREGOV_CONVENIOS_ATIVO", raising=False)
    assert TestClient(app).get(ROTA).json() == {"ativo": False}


def test_rota_traz_fonte_licenca_base_e_nenhum_dado_pessoal(monkeypatch):
    monkeypatch.setenv("TRANSFEREGOV_CONVENIOS_ATIVO", "true")
    usar(monkeypatch, Fonte([[proposta(1)]], {1: {"data": [instrumento()]}}))
    c = TestClient(app)
    r = c.get(ROTA)
    d = r.json()
    assert (d["situacao"], d["licenca"], d["base"]) == ("pronta", "ODbL", "2026-12-26T11:23:51")
    x = d["itens"][0]
    assert (x["situacao"], x["repasse_rs"], x["pago_rs"]) == ("andamento", 90.0, None)
    assert x["objeto"] == "OBRA SINTETICA"
    for proibido in ("Pessoa Sintetica", "exemplo.invalid", "000000", "999"):
        assert proibido not in r.text
    assert c.get("/territorial/municipalities/Inexistente/convenios").status_code == 404


@pytest.mark.parametrize(
    ("grupo", "inst", "esperado"),
    [
        ("Em Análise pelo Órgão Concedente", None, "analise"),
        ("Em Complementação pelo Estado/Município", None, "analise"),
        ("Rejeitadas", None, "recusado"),
        ("Aprovadas", None, "aprovado"),
        ("Aprovadas", {"ind_assinado": "NÃO"}, "aprovado"),
        ("Aprovadas", {}, "andamento"),
        ("Aprovadas", {"sit_convenio_grupo": "em Prestação de Contas"}, "contas"),
        ("Aprovadas", {"sit_convenio_grupo": "Aguardando Prestação de Contas"}, "contas"),
        ("Aprovadas", {"sit_convenio_grupo": "Finalizado"}, "encerrado"),
    ],
)
def test_situacao(grupo, inst, esperado):
    i = None if inst is None else instrumento(**inst)
    assert tc.normalizar(proposta(1, sit_proposta_grupo=grupo), i)["situacao"] == esperado


def test_janela_guarda_recentes_e_antigos_ainda_vigentes(monkeypatch):
    velho = {"ano_prop": 2019}
    usar(monkeypatch, Fonte([
        [proposta(1), proposta(2, ano_prop=2023), proposta(3, **velho)],
        [
            proposta(4, **velho, dia_fim_vigencia_proposta="2020-01-01"),
            proposta(5, **velho, sit_proposta_grupo="Rejeitadas"),
            proposta(1),  # repetida entre páginas
        ],
    ]))
    d = tc.coletar("1721000")
    assert sorted(x["proposta"] for x in d["itens"]) == ["1/2026", "2/2026", "3/2026"]
    assert d["desde"] == 2023


def test_convenio_sem_resposta_fica_contado(monkeypatch):
    usar(monkeypatch, Fonte([[proposta(1), proposta(2)]], {1: None}))
    d = tc.coletar("1721000")
    assert d["sem_resposta"] == 1
    assert {x["proposta"]: x["convenio_respondeu"] for x in d["itens"]} == {
        "1/2026": False, "2/2026": True,
    }


def test_pagina_que_falta_nao_vira_lista_menor(monkeypatch):
    usar(monkeypatch, Fonte([[proposta(1)], None]))
    with pytest.raises(tc.FonteFora):
        tc.coletar("1721000")


def test_so_volta_a_fonte_quando_a_base_muda(monkeypatch):
    f = usar(monkeypatch, Fonte([[]]))
    assert tc.consultar("1721000")["itens"] == []
    f.chamadas.clear()
    assert tc.consultar("1721000")["situacao"] == "pronta"
    assert f.chamadas == []
    # Base nova: entrega a cópia na hora e atualiza por trás.
    f.base = "2026-12-27T11:00:00"
    tc._marcador["em"] = 0.0
    tc.marcador()
    d = tc.consultar("1721000")
    assert d["base"] == "2026-12-26T11:23:51" and not d["copia_antiga"]
    if evento := tc._em_curso.get("1721000"):
        assert evento.wait(5)
    assert tc.consultar("1721000")["base"] == "2026-12-27T11:00:00"


def test_fonte_fora_avisa_e_nao_insiste(monkeypatch):
    f = usar(monkeypatch, Fonte([None]))
    d = tc.consultar("1721000")
    assert d["situacao"] == "indisponivel" and "itens" not in d
    antes = f.chamadas.count("propostas")
    tc.consultar("1721000")
    assert f.chamadas.count("propostas") == antes


def test_leitura_demorada_responde_buscando(monkeypatch):
    import threading

    solta = threading.Event()
    f = Fonte([[]])

    def lenta(rota, **p):
        assert solta.wait(5)
        return f(rota, **p)

    monkeypatch.setattr(tc, "_marcador", {"valor": "x", "em": tc.time.time(), "falhou": False})
    usar(monkeypatch, lenta)
    assert tc.consultar("1721000", espera_s=0.05)["situacao"] == "buscando"
    evento = tc._em_curso["1721000"]
    solta.set()
    assert evento.wait(5)
    assert tc.consultar("1721000")["situacao"] == "pronta"


def test_copia_velha_com_fonte_fora_fica_marcada(monkeypatch, tmp_path):
    f = usar(monkeypatch, Fonte([[]]))
    tc.consultar("1721000")
    arq = tmp_path / "1721000.json"
    d = json.loads(arq.read_text())
    arq.write_text(json.dumps({**d, "lido_em": "2026-01-01T00:00:00+00:00"}))
    assert not tc.consultar("1721000")["copia_antiga"]  # velha, mas a base é a mesma
    f.base = None
    tc._marcador["em"] = 0.0
    tc.marcador()
    assert tc.consultar("1721000")["copia_antiga"]  # nem a data da base respondeu
    f.base, f.paginas = "2026-12-27T11:00:00", [None]
    tc._marcador["em"] = 0.0
    tc.marcador()
    assert tc.consultar("1721000")["copia_antiga"]


def test_com_copia_a_ficha_nao_espera_a_data_da_base(monkeypatch):
    import threading

    f = usar(monkeypatch, Fonte([[]]))
    tc.consultar("1721000")
    tc._marcador["em"] = 0.0
    solta, chegou = threading.Event(), threading.Event()

    def lenta(rota, **p):
        chegou.set()
        assert solta.wait(5)
        return f(rota, **p)

    usar(monkeypatch, lenta)
    assert tc.consultar("1721000")["situacao"] == "pronta"  # respondeu com a fonte presa
    assert chegou.wait(5)
    solta.set()
    with tc._trava_marcador:
        pass


def test_pedir_tenta_de_novo_e_devolve_nulo(monkeypatch):
    vezes = []

    def fora(*a, **k):
        vezes.append(1)
        raise tc.httpx.ReadTimeout("sintético")

    monkeypatch.setattr(tc.httpx, "get", fora)
    monkeypatch.setattr(tc, "_PAUSA_S", 0)
    assert tc._pedir("propostas") is None
    assert len(vezes) == 2
