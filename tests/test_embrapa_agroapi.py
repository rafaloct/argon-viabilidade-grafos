"""Embrapa AgroAPI: tudo simulado, com credencial fictícia. Nenhuma chamada real."""

import logging
import threading
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, api_agro
from src import embrapa_agroapi as agro

ID, SEGREDO, TOKEN = "id-ficticio", "segredo-ficticio-xyz", "token-ficticio-abc"
PALMAS = 1721000


def _janela(risco, ini, fim, ciclo="GRUPO I", solo="AD3", safra=(2026, 2027)):
    return {"municipio": "PALMAS", "uf": "TO", "cultura": "SOJA", "ciclo": ciclo, "solo": solo,
            "mesIni": ini[0], "diaIni": ini[1], "mesFim": fim[0], "diaFim": fim[1],
            "safraIni": safra[0], "safraFim": safra[1], "risco": risco, "portaria": "Port. fictícia"}


class Embrapa:
    """Imita a Embrapa e guarda o que recebeu. ``erros`` são servidos antes das respostas boas."""

    def __init__(self):
        self.pedidos, self.erros, self.tokens = [], [], 0
        self.rodadas = ["2026-12-25", "2026-12-26"]
        self.zarc = [_janela(20, (11, 1), (12, 10)), _janela(30, (10, 21), (1, 10))]

    def caminhos(self, trecho=""):
        return [p.url.path for p in self.pedidos if trecho in p.url.path]

    def __call__(self, req):
        self.pedidos.append(req)
        caminho = req.url.path
        if caminho == "/token":
            self.tokens += 1
            return httpx.Response(200, json={"access_token": f"{TOKEN}-{self.tokens}", "expires_in": 3600})
        if self.erros:
            erro = self.erros.pop(0)
            if isinstance(erro, Exception):
                raise erro
            return erro if isinstance(erro, httpx.Response) else httpx.Response(erro, text=f"detalhe {SEGREDO}")
        if caminho == "/agritec/v2/culturas":
            return httpx.Response(200, json={"data": [
                {"id": 60, "nome": "SOJA SEQUEIRO", "safra": "1ª", "cultivo": "SEQUEIRO", "hasZoneamento": True},
                {"id": 61, "nome": "SEM ZARC", "hasZoneamento": False}]})
        if caminho == "/agritec/v2/zoneamento":
            return httpx.Response(200, json={"data": self.zarc})
        if caminho == "/climapi/v1/ncep-gfs/apcpsfc":
            return httpx.Response(200, json=self.rodadas)
        return httpx.Response(200, json=[{"horas": 6, "valor": 7.97}, {"horas": 12, "valor": 7.75}])


@pytest.fixture()
def relogio(monkeypatch):
    agora = [1_798_286_400.0]   # 26/12/2026 12:00 UTC
    monkeypatch.setattr(agro, "_agora", lambda: agora[0])
    return agora


@pytest.fixture()
def embrapa(monkeypatch, tmp_path, relogio):
    falsa = Embrapa()
    for nome, valor in {"ATIVA": "true", "DESENVOLVE_CLIENT_ID": ID, "DESENVOLVE_CLIENT_SECRET": SEGREDO,
                        "ESTADO_PATH": str(tmp_path / "agro.sqlite3")}.items():
        monkeypatch.setenv(f"EMBRAPA_AGROAPI_{nome}", valor)
    for nome in ("ORCAMENTO", "TETO_DIARIO", "CICLO"):
        monkeypatch.delenv(f"EMBRAPA_AGROAPI_{nome}", raising=False)
    monkeypatch.setattr(agro, "_em_volume", lambda _p: True)
    monkeypatch.setattr(agro, "_transporte", httpx.MockTransport(falsa))
    agro._token.clear()
    api_agro._pedidos.clear()
    yield falsa
    agro._token.clear()
    api_agro._pedidos.clear()


def _motivo(consulta, *args):
    with pytest.raises(agro.AgroIndisponivel) as exc:
        consulta(*args)
    return exc.value.motivo


# --- Ligar e desligar --------------------------------------------------------

@pytest.mark.parametrize("nome,valor,motivo", [
    ("ATIVA", "", "desligada"), ("ATIVA", "talvez", "desligada"),
    ("DESENVOLVE_CLIENT_SECRET", "", "sem_credenciais"), ("ESTADO_PATH", "", "sem_arquivo_de_estado"),
])
def test_sem_configuracao_completa_nao_sai_nada(embrapa, monkeypatch, nome, valor, motivo):
    monkeypatch.setenv(f"EMBRAPA_AGROAPI_{nome}", valor)
    assert _motivo(agro.zarc, "Palmas", 60) == motivo
    assert agro.situacao()["motivo"] == motivo
    assert embrapa.pedidos == []


def test_estado_fora_de_volume_bloqueia(embrapa, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("EMBRAPA_AGROAPI_ATIVA", "true")
    monkeypatch.setenv("EMBRAPA_AGROAPI_DESENVOLVE_CLIENT_ID", ID)
    monkeypatch.setenv("EMBRAPA_AGROAPI_DESENVOLVE_CLIENT_SECRET", SEGREDO)
    monkeypatch.setenv("EMBRAPA_AGROAPI_ESTADO_PATH", "/app/estado/agro.sqlite3")
    monkeypatch.setattr(agro.os.path, "ismount", lambda p: str(p) == "/")
    assert agro.motivo_desligada() == "estado_fora_de_volume_persistente"
    monkeypatch.setattr(agro.os.path, "ismount", lambda p: str(p) in ("/", "/app/estado"))
    assert agro.motivo_desligada() is None


# --- Cache -------------------------------------------------------------------

def test_mesma_pergunta_gasta_uma_vez_e_sobrevive_a_reinicio(embrapa):
    agro.zarc("Palmas", 60)
    assert embrapa.caminhos() == ["/token", "/agritec/v2/culturas", "/agritec/v2/zoneamento"]
    agro._token.clear()   # processo novo: sem token na memória, com o arquivo de estado
    for nome in ("palmas", " PALMAS ", str(PALMAS)):
        assert agro.zarc(nome, 60, date(2026, 11, 5))["codigo_ibge"] == PALMAS
    assert len(embrapa.pedidos) == 3
    consulta = embrapa.pedidos[2].url.params
    assert dict(consulta) == {"idCultura": "60", "codigoIBGE": str(PALMAS), "risco": "todos"}


def test_zarc_renova_apos_trinta_dias(embrapa, relogio):
    agro.zarc("Palmas", 60)
    relogio[0] += 29 * agro.DIA
    agro.zarc("Palmas", 60)
    assert len(embrapa.caminhos("zoneamento")) == 1
    relogio[0] += 2 * agro.DIA
    assert agro.zarc("Palmas", 60)["desatualizado"] is False
    assert len(embrapa.caminhos("zoneamento")) == 2


def test_falha_usa_resposta_antiga_marcada_e_so_ate_o_limite(embrapa, relogio):
    primeira = agro.zarc("Palmas", 60)
    relogio[0] += 31 * agro.DIA
    embrapa.erros = [503]
    antiga = agro.zarc("Palmas", 60)
    assert antiga["desatualizado"] is True
    assert (antiga["janelas"], antiga["consultado_em"]) == (primeira["janelas"], primeira["consultado_em"])
    relogio[0] += 150 * agro.DIA
    embrapa.erros = [httpx.ConnectTimeout("x")] * 2
    assert _motivo(agro.zarc, "Palmas", 60) == "falha_na_embrapa"


def test_vazio_fica_guardado_so_um_dia(embrapa, relogio):
    agro.culturas()
    embrapa.erros = [404]
    assert agro.zarc("Palmas", 60)["janelas"] == []
    agro.zarc("Palmas", 60)
    assert len(embrapa.caminhos("zoneamento")) == 1
    relogio[0] += agro.DIA + 1
    assert agro.zarc("Palmas", 60)["janelas"]


def test_pedidos_iguais_simultaneos_viram_um(embrapa):
    agro.culturas()
    fios = [threading.Thread(target=agro.zarc, args=("Palmas", 60)) for _ in range(8)]
    [f.start() for f in fios]
    [f.join() for f in fios]
    assert len(embrapa.caminhos("zoneamento")) == 1


# --- Orçamento ---------------------------------------------------------------

def test_orcamento_nunca_e_ultrapassado_por_laco(embrapa, monkeypatch, relogio):
    monkeypatch.setenv("EMBRAPA_AGROAPI_ORCAMENTO", "10")
    municipios = [m["nome"] for m in agro.territorial.load_to_centroides()["municipios"]]
    motivos = set()
    for nome in municipios:
        try:
            agro.zarc(nome, 60)
        except agro.AgroIndisponivel as exc:
            motivos.add(exc.motivo)
    assert len(embrapa.pedidos) == 10 and motivos == {"orcamento_esgotado"}
    # O plano gratuito não renova: virar o mês não libera nada.
    relogio[0] += 40 * agro.DIA
    assert _motivo(agro.clima, "Palmas") == "orcamento_esgotado"
    assert len(embrapa.pedidos) == 10
    assert agro.situacao()["restantes"] == 0


def test_teto_diario_segura_e_libera_no_dia_seguinte(embrapa, monkeypatch, relogio):
    monkeypatch.setenv("EMBRAPA_AGROAPI_TETO_DIARIO", "3")
    agro.zarc("Palmas", 60)
    assert _motivo(agro.zarc, "Gurupi", 60) == "teto_diario"
    monkeypatch.setenv("EMBRAPA_AGROAPI_CICLO", "outro")
    assert _motivo(agro.zarc, "Gurupi", 60) == "teto_diario"
    relogio[0] += agro.DIA
    assert agro.zarc("Gurupi", 60)["janelas"]


@pytest.mark.parametrize("valor,esperado", [("", 900), ("5000", 1000), ("-1", 0), ("mil", 0), ("200", 200)])
def test_configuracao_nao_passa_da_quota(monkeypatch, valor, esperado):
    monkeypatch.setenv("EMBRAPA_AGROAPI_ORCAMENTO", valor)
    assert agro.orcamento() == esperado


def test_reserva_e_exata_com_varias_threads(embrapa, monkeypatch):
    monkeypatch.setenv("EMBRAPA_AGROAPI_ORCAMENTO", "15")
    certos = []

    def gastar():
        try:
            agro._reservar("agritec")
            certos.append(1)
        except agro.AgroIndisponivel:
            pass

    fios = [threading.Thread(target=gastar) for _ in range(40)]
    [f.start() for f in fios]
    [f.join() for f in fios]
    assert len(certos) == 15 == agro.situacao()["usadas"]


def test_chamada_que_falha_tambem_conta(embrapa):
    embrapa.erros = [500]
    assert _motivo(agro.culturas) == "falha_na_embrapa"
    assert agro.situacao()["por_api"] == {"agritec": 1, "token": 1}


def test_estado_corrompido_bloqueia(embrapa, tmp_path):
    (tmp_path / "agro.sqlite3").write_text("isto não é um banco " * 100)
    assert _motivo(agro.culturas) == "estado_inacessivel"
    assert embrapa.pedidos == []


# --- Disjuntor ---------------------------------------------------------------

def test_tres_falhas_abrem_pausa_que_dobra_e_fecha_no_sucesso(embrapa, relogio):
    agro.culturas()
    embrapa.erros = [500] * 4
    for _ in range(3):
        assert _motivo(agro.zarc, "Palmas", 60) == "falha_na_embrapa"
    antes = len(embrapa.pedidos)
    for _ in range(50):
        assert _motivo(agro.zarc, "Palmas", 60) == "em_pausa"
    assert len(embrapa.pedidos) == antes and agro.situacao()["em_pausa"] == ["agritec"]
    relogio[0] += 16 * 60
    assert _motivo(agro.zarc, "Palmas", 60) == "falha_na_embrapa"
    relogio[0] += 16 * 60
    assert _motivo(agro.zarc, "Palmas", 60) == "em_pausa"
    relogio[0] += 15 * 60
    assert agro.zarc("Palmas", 60)["janelas"] and agro.situacao()["em_pausa"] == []


def test_429_pausa_na_hora(embrapa, relogio):
    agro.culturas()
    embrapa.erros = [429]
    assert _motivo(agro.zarc, "Palmas", 60) == "falha_na_embrapa"
    relogio[0] += 59 * 60
    assert _motivo(agro.zarc, "Palmas", 60) == "em_pausa"


@pytest.mark.parametrize("corpo", [b"<html>", b"[]", b'{"data": [{"ciclo": "x"}]}', b"null"])
def test_resposta_inesperada_e_falha_e_nao_vai_ao_cache(embrapa, corpo):
    agro.culturas()
    embrapa.erros = [httpx.Response(200, content=corpo)]
    assert _motivo(agro.zarc, "Palmas", 60) == "falha_na_embrapa"
    assert agro.zarc("Palmas", 60)["janelas"]


# --- Token -------------------------------------------------------------------

def test_token_e_reaproveitado_e_renovado_antes_de_vencer(embrapa, relogio):
    agro.zarc("Palmas", 60)
    agro.zarc("Gurupi", 60)
    assert embrapa.tokens == 1
    relogio[0] += 3541
    agro.zarc("Araguaína", 60)
    assert embrapa.tokens == 2
    assert embrapa.pedidos[-1].headers["authorization"] == f"Bearer {TOKEN}-2"
    assert embrapa.pedidos[0].headers["authorization"].startswith("Basic ")
    assert embrapa.pedidos[0].content == b"grant_type=client_credentials"


def test_token_recusado_renova_uma_unica_vez(embrapa):
    agro.culturas()
    embrapa.erros = [401]
    assert agro.zarc("Palmas", 60)["janelas"] and embrapa.tokens == 2
    embrapa.erros = [401, 401]
    antes = len(embrapa.pedidos)
    assert _motivo(agro.zarc, "Gurupi", 60) == "falha_na_embrapa"
    assert len(embrapa.pedidos) - antes == 3   # consulta, token novo, consulta


def test_segredo_e_token_nao_vazam(embrapa, caplog, tmp_path):
    caplog.set_level(logging.DEBUG)
    agro.zarc("Palmas", 60)
    embrapa.erros = [500, httpx.ConnectError(f"falha {SEGREDO}")]
    textos = []
    for nome in ("Gurupi", "Araguaína"):
        with pytest.raises(agro.AgroIndisponivel) as exc:
            agro.zarc(nome, 60)
        textos.append(repr(exc.value))
    tudo = (caplog.text + "".join(textos) + str(agro.situacao())).encode() + (tmp_path / "agro.sqlite3").read_bytes()
    for proibido in (ID, SEGREDO, TOKEN):
        assert proibido.encode() not in tudo


# --- Conteúdo ----------------------------------------------------------------

@pytest.mark.parametrize("plantio,risco", [
    (date(2026, 11, 5), 20),    # nas duas janelas: vale o menor risco
    (date(2026, 12, 25), 30),
    (date(2027, 1, 10), 30),    # a janela vira o ano
    (date(2027, 1, 11), None), (date(2026, 9, 1), None),
])
def test_risco_na_data(embrapa, plantio, risco):
    assert agro.zarc("Palmas", 60, plantio)["plantio"]["riscos"] == [
        {"ciclo": "GRUPO I", "solo": "AD3", "menor_risco_pct": risco}]


@pytest.mark.parametrize("plantio", [date(2025, 11, 5), date(2026, 1, 5), date(2027, 11, 5)])
def test_data_de_outra_safra_nao_e_avaliada(embrapa, plantio):
    r = agro.zarc("Palmas", 60, plantio)["plantio"]
    assert r["riscos"] == [] and r["sem_dado_para_a_safra"] is True


def test_entrada_invalida_nao_gasta(embrapa):
    agro.culturas()
    antes = len(embrapa.pedidos)
    for municipio, cultura in (("São Paulo", 60), ("", 60), ("3550308", 60), ("Palmas", 61), ("Palmas", 999)):
        with pytest.raises(agro.AgroEntradaInvalida):
            agro.zarc(municipio, cultura)
    assert len(embrapa.pedidos) == antes


def test_clima_usa_rodada_mais_recente_e_divide_cache(embrapa, relogio):
    r = agro.clima("Palmas")
    assert r["rodada"] == "2026-12-26" and len(r["series"]) == 3
    assert r["ponto"]["longitude"] * 4 % 1 == 0 and r["ponto"]["latitude"] * 4 % 1 == 0
    assert len(embrapa.pedidos) == 5   # token, rodadas e três variáveis
    agro.clima("Palmas")
    assert len(embrapa.pedidos) == 5
    agro.clima("Gurupi")
    assert len(embrapa.pedidos) == 8   # a lista de rodadas é a mesma para todos
    relogio[0] += 13 * agro.HORA
    agro.clima("Palmas")
    assert len(embrapa.pedidos) == 10  # token e lista; a rodada não mudou


def test_clima_antigo_vale_ate_48h(embrapa, relogio):
    agro.clima("Palmas")
    relogio[0] += 20 * agro.HORA
    embrapa.erros = [500]
    assert agro.clima("Palmas")["desatualizado"] is True
    relogio[0] += 29 * agro.HORA
    embrapa.erros = [500]
    assert _motivo(agro.clima, "Palmas") == "falha_na_embrapa"


# --- Só o que está guardado ---------------------------------------------------

def _custo(consulta, *args):
    with pytest.raises(agro.AgroGastariaQuota) as exc:
        consulta(*args, somente_cache=True)
    return exc.value.custo


def test_somente_cache_nunca_sai_e_diz_o_custo_exato(embrapa, relogio):
    assert _custo(agro.culturas) == 2            # token + culturas
    assert _custo(agro.zarc, "Palmas", 60) == 3  # token + culturas + zoneamento
    assert embrapa.pedidos == [] and agro.situacao()["usadas"] == 0
    agro.culturas()
    assert _custo(agro.zarc, "Palmas", 60) == 1  # token ainda na memória
    agro._token.clear()
    custo = _custo(agro.zarc, "Palmas", 60)
    antes = len(embrapa.pedidos)
    agro.zarc("Palmas", 60)
    assert len(embrapa.pedidos) - antes == custo == 2


def test_somente_cache_devolve_o_guardado_e_marca_o_antigo(embrapa, relogio):
    agro.zarc("Palmas", 60)
    gastos = len(embrapa.pedidos)
    atual = agro.zarc("Palmas", 60, date(2026, 11, 5), somente_cache=True)
    assert atual["desatualizado"] is False and "custo_atualizar" not in atual and atual["plantio"]["riscos"]
    relogio[0] += 31 * agro.DIA
    antigo = agro.zarc("Palmas", 60, somente_cache=True)
    assert antigo["desatualizado"] is True and antigo["custo_atualizar"] == 2
    relogio[0] += 150 * agro.DIA
    assert _custo(agro.zarc, "Palmas", 60) == 3   # velho demais; a lista de culturas também venceu
    assert len(embrapa.pedidos) == gastos


def test_somente_cache_funciona_com_o_limite_esgotado(embrapa, monkeypatch):
    agro.zarc("Palmas", 60)
    monkeypatch.setenv("EMBRAPA_AGROAPI_ORCAMENTO", "3")
    assert agro.situacao()["restantes"] == 0
    assert agro.zarc("Palmas", 60, somente_cache=True)["janelas"]


def test_situacao_diz_quando_foi_a_ultima_resposta(embrapa):
    assert agro.situacao()["ultima_resposta_em"] is None
    agro.culturas()
    assert agro.situacao()["ultima_resposta_em"] == "2026-12-26T12:00:00+00:00"


# --- Rotas -------------------------------------------------------------------

def test_rota_somente_cache_responde_409_sem_gastar_nem_contar_pedido(embrapa, auth_ok):
    cliente = TestClient(api.app)
    for _ in range(31):
        r = cliente.get("/interno/agro/zarc?municipio=Palmas&cultura_id=60&somente_cache=true")
        assert r.status_code == 409
    assert r.json()["detail"]["motivo"] == "gastaria_quota" and r.json()["detail"]["custo"] == 3
    assert cliente.get("/interno/agro/culturas?somente_cache=true").status_code == 409
    assert embrapa.pedidos == []


ROTAS = ["/interno/agro/situacao", "/interno/agro/culturas",
         "/interno/agro/zarc?municipio=Palmas&cultura_id=60", "/interno/agro/clima?municipio=Palmas"]


@pytest.mark.parametrize("rota", ROTAS)
def test_rota_exige_login(embrapa, monkeypatch, rota):
    monkeypatch.setattr("src.db.get_client", lambda: object())
    assert TestClient(api.app).get(rota).status_code == 401
    assert embrapa.pedidos == []


@pytest.mark.parametrize("rota", ROTAS)
def test_rota_responde_para_a_equipe(embrapa, auth_ok, rota):
    assert TestClient(api.app).get(rota).status_code == 200


def test_rota_desligada_e_entrada_invalida(embrapa, auth_ok, monkeypatch):
    cliente = TestClient(api.app)
    assert cliente.get("/interno/agro/zarc?municipio=Recife&cultura_id=60").status_code == 422
    assert cliente.get("/interno/agro/zarc?municipio=Palmas&cultura_id=60&plantio=ontem").status_code == 422
    monkeypatch.setenv("EMBRAPA_AGROAPI_ATIVA", "")
    r = cliente.get("/interno/agro/clima?municipio=Palmas")
    assert r.status_code == 503 and r.json()["detail"]["motivo"] == "desligada"
    assert cliente.get("/interno/agro/situacao").json()["ativa"] is False


def test_uma_pessoa_nao_consome_o_orcamento_de_todos(embrapa, auth_ok):
    cliente = TestClient(api.app)
    codigos = [cliente.get("/interno/agro/culturas").status_code for _ in range(31)]
    assert codigos == [200] * 30 + [429]
    assert cliente.get("/interno/agro/situacao").status_code == 200
