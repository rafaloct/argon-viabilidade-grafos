"""Painel de serviços e captação: só mostra o que foi medido, e desligado, velho e falhando têm o nome certo."""

import json
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from src import copia_local, fomento_sources, fontes_oficiais, fontes_saude, opportunities_feed, painel_servicos as painel, r2
from src.api import app
from src.transparencia import leituras

cliente = TestClient(app)
ROTA = "/territorial/fontes/painel"
SEGREDO = "https://interno.exemplo/rota?token=SEGREDO"


def _ha(**k):
    return (datetime.now(timezone.utc) - timedelta(**k)).isoformat(timespec="seconds")


@pytest.fixture(autouse=True)
def limpo(monkeypatch, tmp_path):
    for v in ("FONTES_OFICIAIS", "CAPAG_ATIVA", "CONAB_REFERENCIAS_ATIVA", "TRANSFEREGOV_CONVENIOS_ATIVO", "CAPTACAO_ATIVA",
              "TRANSPARENCIA_MUNICIPAL", "TRANSPARENCIA_ATUALIZAR", "TRANSPARENCIA_COPIA_PATH"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("FONTES_SAUDE_ATIVO", "true")
    monkeypatch.setenv("PAINEL_HISTORICO_PATH", str(tmp_path / "painel.json"))
    monkeypatch.setattr(painel, "_pronto", {"em": 0.0, "dados": None})
    monkeypatch.setattr(painel, "_versao_feed", {})
    monkeypatch.setattr(painel.db, "get_client", lambda: None)
    monkeypatch.setattr(painel.r2, "do_ambiente", lambda: None)
    monkeypatch.setattr(fomento_sources, "_bcb_sicor_cache", {})
    feed(monkeypatch, None)
    return tmp_path


def feed(monkeypatch, partes, reler=0.0, expira=0.0):
    c = opportunities_feed._oportunidades_cache
    monkeypatch.setitem(c, "partes", partes or {})
    monkeypatch.setitem(c, "live_items", [])
    monkeypatch.setitem(c, "fontes", {o: opportunities_feed._st(s, len(i), t) for o, (s, i, t) in partes.items()} if partes else None)
    monkeypatch.setitem(c, "reler_em", time.monotonic() + reler)
    monkeypatch.setitem(c, "expires_at", time.monotonic() + expira)


def ver(monkeypatch=None, novo=True):
    if novo:
        painel._pronto["dados"] = None
    d = cliente.get(ROTA).json()
    return {x["id"]: x for x in d["servicos"] + d["fontes"]}


def test_desligado_por_padrao(monkeypatch):
    monkeypatch.delenv("FONTES_SAUDE_ATIVO")
    r = cliente.get(ROTA)
    assert r.json() == {"ativa": False} and r.headers["cache-control"] == "no-store"


def test_fonte_desligada_aparece_sem_numero_nem_versao():
    d = ver()
    for i in ("bndes", "capag", "conab_custos", "convenios"):
        assert d[i]["estado"] == "desligada"
        assert (d[i]["registros"], d[i]["versao"], d[i]["lida_em"]) == (None, "", None), i


def test_arquivo_gravado_diz_versao_base_e_que_nao_tem_leitura_automatica(monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "todas")
    monkeypatch.setenv("CAPAG_ATIVA", "true")
    d = ver()
    gravado = json.loads((fontes_oficiais.PASTA / "ibama.json").read_text(encoding="utf-8"))
    i = d["ibama"]
    assert (i["lida_em"], i["base"], i["registros"]) == (gravado["lido_em"], gravado["base"], sum(map(bool, gravado["municipios"].values())))
    assert len(i["versao"]) == 12 and i["proxima"] is None and "Sem leitura automática" in i["proxima_texto"]
    # Base que a fonte parou de publicar não ganha selo bom só porque foi lida ontem.
    assert d["incra"]["estado"] == d["ana"]["estado"] == "desatualizada"
    assert d["capag"]["lida_em"] is None and "não a hora da leitura" in d["capag"]["aviso"]


def test_arquivo_vencido_vira_desatualizado(monkeypatch):
    monkeypatch.setenv("FONTES_OFICIAIS", "ibama")
    monkeypatch.setattr(painel, "_agora", lambda: datetime.now(timezone.utc) + timedelta(days=400))
    assert ver()["ibama"]["estado"] == "desatualizada"


def test_radar_em_dia_velho_desligado_e_falhando_com_a_ultima_boa(monkeypatch):
    lida = _ha(hours=2)
    partes = {"transferegov": ("ok", [{"id": 1}], lida), "transferegov_programas": ("ok", [], _ha(hours=40)),
              "portal_transparencia": ("sem_chave", [], _ha(hours=1)), "doe_to": ("falha", [], _ha(minutes=1))}
    feed(monkeypatch, partes, reler=1800, expira=79200)
    d = ver()
    assert [d[i]["estado"] for i in partes] == ["em_dia", "desatualizada", "desligada", "falhando"]
    # Nunca lida: a hora da tentativa que falhou não pode passar por leitura válida.
    assert d["doe_to"]["lida_em"] is None and d["doe_to"]["erro"]
    assert datetime.fromisoformat(d["transferegov"]["proxima"]) > datetime.now(timezone.utc) + timedelta(hours=21)
    boa = d["transferegov"]["versao"]
    feed(monkeypatch, {**partes, "transferegov": ("falha", [], _ha())}, reler=1800)
    f = ver()["transferegov"]
    assert (f["estado"], f["lida_em"]) == ("falhando", lida)
    assert [e["estado"] for e in f["historico"]] == ["falhando", "em_dia"] and f["historico"][1]["versao"] == boa


def test_versao_muda_so_quando_o_conteudo_muda(monkeypatch):
    def com(itens, hora):
        feed(monkeypatch, {"transferegov": ("ok", itens, hora)})
        return ver()["transferegov"]["versao"]
    a = com([{"id": 1}], _ha(hours=3))
    assert com([{"id": 1}], _ha(hours=2)) == a != com([{"id": 2}], _ha(hours=1))


def test_historico_curto_sem_repetir_e_guardado(limpo, monkeypatch):
    for n in range(8):
        feed(monkeypatch, {"transferegov": ("ok", [{"id": n}], _ha(hours=10 - n))})
        ver(), ver()
    h = ver()["transferegov"]["historico"]
    assert len(h) == painel.EVENTOS and len({e["versao"] for e in h}) == painel.EVENTOS
    guardado = json.loads((limpo / "painel.json").read_text(encoding="utf-8"))
    assert guardado["itens"]["transferegov"]["eventos"] == h


def test_historico_ilegivel_recomeca(limpo):
    (limpo / "painel.json").write_text("{quebrado", encoding="utf-8")
    assert len(ver()["app"]["historico"]) == 1


def test_copia_que_falha_mostra_erro_traduzido_e_sem_endereco(monkeypatch):
    monkeypatch.setenv("SINT_ATIVA", "true")
    monkeypatch.setenv("SINT_CAMINHO", str(painel._caminho().with_name("c.json")))
    copias = []
    monkeypatch.setattr(copia_local, "COPIAS", copias)
    monkeypatch.setattr(fontes_saude, "COPIAS", copias)

    def cai():
        raise httpx.HTTPStatusError(SEGREDO, request=None, response=httpx.Response(503))
    c = copia_local.CopiaLocal(nome="obras CODEVASF", var_ativa="SINT_ATIVA", var_caminho="SINT_CAMINHO", arquivo="x", validade_s=3600,
                               espera_s=60, versao=1, coletar=cai)
    c.gravar({"versao": 1, "coletado_em": _ha(hours=2), "obras": [1, 2, 3]})
    assert ver()["obras CODEVASF"]["estado"] == "desatualizada"
    c.atualizar()
    f = ver()["obras CODEVASF"]
    assert (f["estado"], f["registros"], f["erro"]) == ("falhando", 3, "a fonte está com erro (código 503)")
    assert "SEGREDO" not in cliente.get(ROTA).text


@pytest.mark.parametrize("erro,diz", [("HTTP 403", "recusou"), ("HTTP 404", "mudou ou saiu do ar"), ("ReadTimeout", "demorou"),
                                      (SEGREDO, "diferente do esperado"), (None, "não respondeu")])
def test_traducao_nunca_copia_o_erro_tecnico(erro, diz):
    assert diz in painel.traduzir(erro) and "SEGREDO" not in painel.traduzir(erro)


def test_banco_e_bucket_so_no_ar_com_resposta(monkeypatch):
    class Banco:
        def select(self, *a, **k):
            return [{"id": "11111111-2222-3333-4444-555555555555"}]

    class Balde:
        def lista(self, prefixo):
            raise r2.FalhaR2(403, SEGREDO)
    d = ver()
    assert [d[i]["estado"] for i in ("app", "banco", "arquivos", "filas")] == ["no_ar", "desligada", "desligada", "desligada"]
    monkeypatch.setattr(painel.db, "get_client", Banco)
    monkeypatch.setattr(painel.r2, "do_ambiente", Balde)
    d = ver()
    assert d["banco"]["estado"] == "no_ar" and d["banco"]["ms"] is not None
    assert d["arquivos"]["estado"] == "fora" and d["arquivos"]["ms"] is None
    texto = cliente.get(ROTA).text
    assert "SEGREDO" not in texto and "11111111" not in texto


def test_servico_que_trava_vira_fora_dentro_do_prazo(monkeypatch):
    class Lento:
        def select(self, *a, **k):
            time.sleep(0.5)
    monkeypatch.setattr(painel, "PRAZO_S", 0.05)
    monkeypatch.setattr(painel.db, "get_client", Lento)
    inicio = time.monotonic()
    assert ver()["banco"]["estado"] == "fora" and time.monotonic() - inicio < 0.45


def test_fila_ligada_mostra_o_que_o_banco_disse(monkeypatch):
    class Banco:
        def rpc(self, nome):
            assert nome == "captacao_situacao"
            return {"na_fila": 2, "desistiu": 1}
    monkeypatch.setenv("CAPTACAO_ATIVA", "true")
    monkeypatch.setattr(painel.db, "get_service_role_client", lambda: None)
    assert ver()["filas"]["estado"] == "fora"
    monkeypatch.setattr(painel.db, "get_service_role_client", Banco)
    f = ver()["filas"]
    assert f["estado"] == "no_ar" and f["detalhe"] == "2 na fila; 1 pararam depois de cinco falhas."


def test_muita_gente_na_tela_mede_uma_vez_por_minuto(monkeypatch):
    vezes = []

    class Banco:
        def select(self, *a, **k):
            vezes.append(1)
            return []
    monkeypatch.setattr(painel.db, "get_client", Banco)
    ver()
    for _ in range(5):
        ver(novo=False)
    assert len(vezes) == 1


def test_sicor_sem_pedido_nao_diz_que_esta_em_dia():
    assert ver()["sicor"]["estado"] == "sem_pedido"
    fomento_sources._bcb_sicor_cache.update({
        "a": {"payload": {"disponivel": True, "atualizado_em": _ha(hours=1)}}, "b": {"payload": {"disponivel": False, "erro": SEGREDO}}})
    f = ver()["sicor"]
    assert (f["estado"], f["registros"], f["erro"]) == ("falhando", 1, "1 de 2 municípios sem resposta na última leitura")


def test_uma_parte_quebrada_nao_derruba_o_painel_nem_some(monkeypatch):
    def quebra():
        raise RuntimeError(SEGREDO)
    monkeypatch.setattr(painel, "_conab", quebra)
    r = cliente.get(ROTA)
    assert r.status_code == 200 and "SEGREDO" not in r.text
    assert next(f for f in r.json()["fontes"] if f["nome"] == "CONAB")["estado"] == "sem_leitura"


def test_portais_das_prefeituras_mostram_a_rodada_e_a_proxima(monkeypatch, limpo):
    assert ver()["prefeituras"]["estado"] == "desligada"
    monkeypatch.setenv("TRANSPARENCIA_MUNICIPAL", "true")
    rodada = {"valor": None}
    monkeypatch.setattr(leituras, "atual", lambda: rodada["valor"])

    def ler(horas, erros=("", "o portal respondeu com erro (500)")):
        rodada["valor"] = {"lido_em": _ha(hours=horas), "municipios": {"1721000": {"leis": {"total": 3, "erro": erros[0]}},
                                                                       "1713205": {"leis": {"total": None, "erro": erros[1]}}}}
        return ver()["prefeituras"]
    f = ler(1)
    assert (f["estado"], f["registros"], f["unidade"], f["proxima"]) == ("em_dia", 1, "de 2 municípios com dado", None)
    assert f["erro"].startswith("1 município") and f["proxima_texto"] == painel.SEM_AGENDA and len(f["versao"]) == 12
    monkeypatch.setenv("TRANSPARENCIA_ATUALIZAR", "true")
    monkeypatch.setenv("TRANSPARENCIA_COPIA_PATH", str(limpo / "t.json"))
    f = ler(1)
    assert datetime.fromisoformat(f["proxima"]) > datetime.now(timezone.utc) + timedelta(hours=22)
    # A releitura do dia não aconteceu: não pode continuar "em dia".
    assert ler(27)["estado"] == "desatualizada"
    boa = ler(2)["lida_em"]
    f = ler(0, erros=("fora", "fora"))
    assert f["estado"] == "falhando" and f["lida_em"] == boa
