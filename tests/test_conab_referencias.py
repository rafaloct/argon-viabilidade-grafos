"""CONAB como arquivo versionado: tudo sintético e sem rede."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from src import conab_referencias as conab
from src.api import app

HOJE = datetime(2026, 12, 26, tzinfo=timezone.utc)
PORTO, PALMAS, PEDRO_AFONSO = "1718204", "1721000", "1716505"
PRODUTOR = "PREÇO RECEBIDO P/ PRODUTOR"

REGIAO = "produto;classificao_produto;id_produto;nom_regiao_imediata;cod_ibge;uf;regiao;ano;mes;nivel_comercializacao;vlr_unidade_medida;unidade_medida;vlr_produto_kg"
UF = "produto;classificao_produto;id_produto;uf;regiao;ano;mes;dsc_nivel_comercializacao;valor_produto_kg"
CUSTO = ("empreendimento;ano;mes;ano_mes;produto;id_produto;safra;uf;municipio;cod_ibge;unidade_comercializacao;"
         "vlr_custo_variavel_ha;vlr_custo_variavel_unidade;vlr_custo_fixo_ha;vlr_custo_fixo_unidade;vlr_renda_fator_ha;vlr_renda_fator_unidade")
SAFRA = "ano_agricola;safra;uf;produto;id_produto;id_levantamento;dsc_levantamento;area_plantada_mil_ha;producao_mil_t;produtividade_mil_ha_mil_t"


def regiao(id_produto="4744", mes=11, valor="120.0", unidade="60 kg", kg="2,00", uf="TO", nivel=PRODUTOR, cod="170002"):
    return f"X  ;Y ; {id_produto} ;Porto Nacional  ;{cod};{uf};NO;2026;{mes};{nivel};{valor};{unidade};{kg}"


def arquivos(**trocas):
    base = {
        "PrecosMensalRegiaoImediata.txt": [REGIAO, regiao(mes=10, valor="114.0", kg="1,90"), regiao(),
                                           regiao("6542", valor="2.39", unidade="l", kg="2,32"),
                                           regiao("4744", uf="GO", valor="999.0", kg="16,65")],
        "PrecosMensalUF.txt": [UF, f"X;Y;4744;TO;NO;2026;11;{PRODUTOR};2,05", f"X;Y;4742;TO;NO;2026;11;{PRODUTOR};0,92",
                               "X;Y;4742;TO;NO;2026;11;VAREJO;9,99", f"X;Y;4193;TO;NO;2026;11;{PRODUTOR};0,0"],
        "CustoProducao.txt": [CUSTO,
                              "AGRICULTURA EMPRESARIAL;2025;3;202503;SOJA;4744;TODAS;TO;PEDRO AFONSO-TO;1716505;60 kg;1.0;1.0;1.0;1.0;1.0;1.0",
                              "AGRICULTURA EMPRESARIAL;2026;3;202603;SOJA;4744;TODAS;TO;PEDRO AFONSO-TO;1716505;60 kg;4000.0;80.0;1000.0;20.0;500.0;10.0"],
        "LevantamentoGraos.txt": [SAFRA, "2025/26;1ª SAFRA;TO;MILHO;4742;012;12º LEV;50;300;6",
                                  "2026/27;1ª SAFRA;TO;MILHO;4742;003;3º LEV;100;700;7",
                                  "2026/27;2ª SAFRA;TO;MILHO;4742;003;3º LEV;400;2000;5",
                                  "2026/27;2ª SAFRA;TO;MILHO;4742;002;2º LEV;400;1;5",
                                  "2027;UNICA;TO;MILHO;4742;009;9º LEV;1;1;1",
                                  "2026/27;UNICA;TO;GERGELIM;7084;003;3º LEV;40;20;0.5"],
    }
    base.update(trocas)
    return {n: v if isinstance(v, (bytes, int)) else "\n".join(v).encode("latin-1") for n, v in base.items()}


def cliente(conteudo, pedidos=None, tipo="text/plain; charset=utf-8"):
    def responder(pedido: httpx.Request) -> httpx.Response:
        nome = pedido.url.path.rsplit("/", 1)[-1]
        if pedidos is not None:
            pedidos.append(pedido)
        corpo = conteudo[nome]
        if isinstance(corpo, int):
            return httpx.Response(corpo)
        if pedido.headers.get("if-none-match") == f'"{hash(corpo)}"':
            return httpx.Response(304)
        return httpx.Response(200, content=corpo, headers={"content-type": tipo, "etag": f'"{hash(corpo)}"'})

    return httpx.Client(transport=httpx.MockTransport(responder))


@pytest.fixture(autouse=True)
def _isolado(monkeypatch, tmp_path):
    monkeypatch.setenv("CONAB_REFERENCIAS_ATIVA", "true")
    monkeypatch.setenv("CONAB_REFERENCIAS_PASTA", str(tmp_path / "conab"))

    def proibido(*_a, **_k):
        raise AssertionError("teste não pode usar a rede")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", proibido)


def manifesto():
    return json.loads((conab.pasta() / "manifesto.json").read_text(encoding="utf-8"))


def produto(d, grupo, lista="precos"):
    return next((p for p in d[lista] if p["grupo"] == grupo), None)


# --- chave e rota ------------------------------------------------------------


def test_desligada_por_padrao_nao_le_nem_agenda(monkeypatch):
    conab.atualizar(cliente(arquivos()))
    monkeypatch.delenv("CONAB_REFERENCIAS_ATIVA")
    assert conab.consultar(PORTO) == {"ativa": False}
    assert conab.iniciar_agendamento() is None
    r = TestClient(app).get("/territorial/municipalities/Porto Nacional/conab")
    assert r.json() == {"municipio": "Porto Nacional", "ativa": False}


H6 = 6 * 3600


@pytest.mark.parametrize("ciclos, esperas", [
    (["ok", "ok"], [H6, H6]),
    (["falha", "ok", "ok"], [60, H6, H6]),
    (["falha", "erro", "falha", "ok", "falha"], [60, 300, 900, H6, 60]),
    # Fora do ar por muito tempo: quatro tentativas próximas e volta ao intervalo normal.
    (["falha"] * 6, [60, 300, 900, 1800, H6, 60]),
])
def test_falha_encurta_a_espera_e_nao_vira_insistencia_sem_fim(monkeypatch, ciclos, esperas):
    restantes, dormiu = list(ciclos), []

    def atualizar():
        c = restantes.pop(0)
        if c == "erro":
            raise RuntimeError("inesperado")
        return {"precos_uf": "falhou" if c == "falha" else "nova versão", "custos": "em dia"}
    monkeypatch.setattr(conab, "ativa", lambda: bool(restantes) or not dormiu)
    monkeypatch.setattr(conab, "atualizar", atualizar)
    monkeypatch.setattr(conab.time, "sleep", dormiu.append)
    conab.iniciar_agendamento().join(timeout=5)
    assert dormiu == esperas


def test_nova_tentativa_so_pede_a_fonte_que_falhou():
    bons = arquivos()
    pedidos = []

    def responder(falha):
        c = cliente(bons)
        original = c._transport.handler

        def r(req):
            pedidos.append(str(req.url))
            if falha and "UF" in str(req.url).upper():
                raise httpx.ConnectError("fora")
            return original(req)
        return httpx.Client(transport=httpx.MockTransport(r))
    primeira = conab.atualizar(responder(True))
    assert sorted(set(primeira.values())) == ["falhou", "nova versão"]
    falharam = [n for n, v in primeira.items() if v == "falhou"]
    pedidos.clear()
    segunda = conab.atualizar(responder(False))
    assert [n for n, v in segunda.items() if v == "nova versão"] == falharam
    assert len(pedidos) == len(falharam)


def test_consulta_nunca_baixa_e_municipio_desconhecido_da_404():
    d = conab.consultar(PORTO)
    assert d["situacao"] == "indisponivel" and d["precos"] == [] and d["fontes"] == [] and d["sem_preco"] == []
    c = TestClient(app)
    assert c.get("/territorial/municipalities/Porto Nacional/conab").json()["situacao"] == "indisponivel"
    assert c.get("/territorial/municipalities/Lugar Nenhum/conab").status_code == 404


# --- pipeline ----------------------------------------------------------------


def test_arquivo_aceito_guarda_recorte_hash_data_e_endereco():
    assert set(conab.atualizar(cliente(arquivos())).values()) == {"nova versão"}
    e = manifesto()["fontes"]["precos_regiao"]
    assert e["url"].startswith("https://portaldeinformacoes.conab.gov.br/downloads/arquivos/")
    assert len(e["sha256"]) == 64 and e["data_base"] == "2026-11" and e["registros"] == 3
    assert "GO" not in (conab.pasta() / e["arquivo"]).read_text(encoding="utf-8")


def test_dentro_do_prazo_nao_baixa_e_arquivo_igual_nao_vira_versao():
    conab.atualizar(cliente(arquivos()))
    pedidos = []
    assert set(conab.atualizar(cliente(arquivos(), pedidos)).values()) == {"em dia"} and pedidos == []
    antes = manifesto()["fontes"]["custos"]
    assert set(conab.atualizar(cliente(arquivos(), pedidos), forcar=True).values()) == {"sem mudança"}
    assert len(pedidos) == 4 and manifesto()["fontes"]["custos"]["versoes"] == antes["versoes"]


@pytest.mark.parametrize("ruim, motivo", [
    (503, "HTTPStatusError"),
    (302, "HTTPStatusError"),
    (b"<html>manutencao</html>", "colunas diferentes das conhecidas"),
    ([REGIAO.replace("unidade_medida", "medida"), regiao()], "colunas diferentes das conhecidas"),
    ([REGIAO], "nenhum registro do Tocantins"),
    ([REGIAO, regiao(mes=9)], "arquivo mais antigo que o guardado"),
    ([REGIAO, regiao()], "arquivo perdeu mais da metade dos registros"),
    ([REGIAO, regiao(mes=13), regiao(), regiao()], "data fora do intervalo"),
])
def test_falha_mantem_a_ultima_versao_boa(ruim, motivo):
    conab.atualizar(cliente(arquivos()))
    bom = produto(conab.consultar(PORTO, HOJE), "soja")
    r = conab.atualizar(cliente(arquivos(**{"PrecosMensalRegiaoImediata.txt": ruim})), forcar=True)
    assert r["precos_regiao"] == "falhou" and r["custos"] == "sem mudança"
    assert manifesto()["fontes"]["precos_regiao"]["erro"] == motivo
    assert produto(conab.consultar(PORTO, HOJE), "soja") == bom


def test_pagina_no_lugar_do_arquivo_e_arquivo_enorme_sao_recusados(monkeypatch):
    assert set(conab.atualizar(cliente(arquivos(), tipo="text/html")).values()) == {"falhou"}
    monkeypatch.setattr(conab, "LIMITE_BYTES", 10)
    assert set(conab.atualizar(cliente(arquivos())).values()) == {"falhou"}
    assert conab.consultar(PORTO)["situacao"] == "indisponivel"


def test_dado_vencido_continua_na_tela_com_marca(monkeypatch):
    conab.atualizar(cliente(arquivos()))
    assert conab.consultar(PORTO, HOJE)["vencida"] is False
    monkeypatch.setattr(conab, "_idade_s", lambda _q: 15 * conab.DIA_S)
    d = conab.consultar(PORTO, HOJE)
    assert d["vencida"] is True and d["precos"]
    assert {f["id"]: f["vencida"] for f in d["fontes"]}["custos"] is False


def test_recorte_adulterado_nao_e_usado_e_e_baixado_de_novo():
    conab.atualizar(cliente(arquivos()))
    alvo = conab.pasta() / manifesto()["fontes"]["precos_uf"]["arquivo"]
    alvo.write_text("[]", encoding="utf-8")
    assert produto(conab.consultar(PORTO, HOJE), "milho") is None
    assert conab.atualizar(cliente(arquivos()))["precos_uf"] != "em dia"
    assert produto(conab.consultar(PORTO, HOJE), "milho")["valor"] == 0.92


def test_guarda_poucas_versoes_e_so_um_processo_coleta():
    for i in range(5):
        novo = [REGIAO, regiao(valor=f"{120 + i * 60}.0", kg=f"{2 + i},00"), regiao(), regiao()]
        conab.atualizar(cliente(arquivos(**{"PrecosMensalRegiaoImediata.txt": novo})), forcar=True)
    assert len(list(conab.pasta().glob("precos_regiao-*.json"))) == conab.VERSOES_GUARDADAS
    with conab._trava() as livre:
        assert livre and set(conab.atualizar(cliente(arquivos())).values()) == {"ocupada"}


# --- unidade -----------------------------------------------------------------


@pytest.mark.parametrize("valor, unidade, publicado, esperado", [
    (126.38, "60 kg", 2.11, 2.11),
    (375.25, "15 kg", 25.02, 25.02),
    (6.4, "30,00 kg", 0.21, 0.21),
    (1000.0, "t", 1.0, 1.0),
    (5.18, "kg", None, 5.18),
    (126.38, "60 kg", 3.0, None),  # a conta não bate com o que a CONAB publicou
    (2.39, "l", 2.32, 2.32),       # litro: vale o quilo publicado, sem densidade nossa
    (2.39, "l", None, None),
    (2.39, "l", 5.0, None),
    (3.07, "un", 3.07, None),      # fruto não vira quilo
    (3.07, "1000 un", 3.07, None),
    (3.07, "0 kg", 3.07, None),
])
def test_conversao_de_unidade(valor, unidade, publicado, esperado):
    assert conab.preco_por_quilo(valor, unidade, publicado) == esperado


# --- o que a tela recebe -----------------------------------------------------


def test_preco_da_regiao_vem_antes_da_media_do_estado():
    conab.atualizar(cliente(arquivos()))
    porto, palmas = conab.consultar(PORTO, HOJE), conab.consultar(PALMAS, HOJE)
    soja = produto(porto, "soja")
    assert (soja["praca"], soja["valor"], soja["unidade"], soja["por_kg"], soja["data"]) == (
        "Região de Porto Nacional", 120.0, "saca de 60 kg", 2.0, "2026-11")
    assert produto(palmas, "soja")["praca"] == "Média do Tocantins" and produto(palmas, "soja")["valor"] == 2.05
    assert produto(porto, "milho")["valor"] == 0.92, "varejo não entra"
    assert produto(porto, "boi") is None, "preço zero é ausência"
    assert produto(porto, "leite")["unidade"] == "litro"


def test_nota_do_preco_acompanha_a_unidade_mostrada():
    """Preço por arroba ou litro não pode vir com a nota do preço por quilo, e vice-versa."""
    dados = arquivos()
    dados["PrecosMensalRegiaoImediata.txt"] += b"\n" + regiao("4193", valor="375.25", unidade="15 kg", kg="25,02").encode("latin-1")
    dados["PrecosMensalUF.txt"] += f"\nX;Y;4193;TO;NO;2026;10;{PRODUTOR};25,08\nX;Y;6542;TO;NO;2026;11;{PRODUTOR};2,32".encode("latin-1")
    conab.atualizar(cliente(dados))
    porto, palmas = conab.consultar(PORTO, HOJE), conab.consultar(PALMAS, HOJE)
    vistos = {(m, g): (produto(d, g)["unidade"], produto(d, g)["aviso"])
              for m, d in (("região", porto), ("estado", palmas)) for g in ("boi", "leite")}
    assert vistos["região", "boi"] == ("arroba de 15 kg", "é o preço da arroba, não o da carne desossada.")
    assert vistos["região", "leite"] == ("litro", "")
    assert vistos["estado", "boi"][0] == vistos["estado", "leite"][0] == "quilo"
    assert "por quilo" in vistos["estado", "boi"][1] and "por quilo" in vistos["estado", "leite"][1]
    # No simulador o preço é sempre por quilo, qualquer que seja a praça.
    for d in (porto, palmas):
        assert all("por quilo" in produto(d, g, "sugestoes")["aviso"] for g in ("boi", "leite"))
        assert produto(d, "soja", "sugestoes")["aviso"] == ""


def test_regiao_atrasada_cede_para_a_media_do_estado_e_dado_velho_some():
    conab.atualizar(cliente(arquivos(**{"PrecosMensalRegiaoImediata.txt": [REGIAO, regiao(mes=10)]})))
    assert produto(conab.consultar(PORTO, HOJE), "soja")["abrangencia"] == "estado"
    velho = conab.consultar(PORTO, datetime(2029, 6, 1, tzinfo=timezone.utc))
    assert velho["precos"] == [] and velho["custos"] == [] and velho["sugestoes"] == []


def test_custo_soma_as_parcelas_e_diz_de_onde_e():
    conab.atualizar(cliente(arquivos()))
    c = produto(conab.consultar(PORTO, HOJE), "soja", "custos")
    assert (c["operacional_ha"], c["total_ha"], c["operacional_unidade"], c["total_unidade"]) == (5000.0, 5500.0, 100.0, 110.0)
    assert c["praca"] == "Pedro Afonso" and c["data"] == "2026-03" and c["proprio_municipio"] is False
    assert produto(conab.consultar(PEDRO_AFONSO, HOJE), "soja", "custos")["proprio_municipio"] is True


def test_safra_soma_as_epocas_do_ultimo_levantamento():
    conab.atualizar(cliente(arquivos()))
    d = conab.consultar(PORTO, HOJE)
    m = produto(d, "milho", "safras")
    assert (m["safra"], m["levantamento"], m["area_mil_ha"], m["producao_mil_t"], m["produtividade_kg_ha"]) == (
        "2026/27", "3º levantamento", 500.0, 2700.0, 5400)
    assert (m["safra_anterior"], m["producao_anterior_mil_t"]) == ("2025/26", 300.0)
    assert d["sem_preco"] == ["Gergelim"]


def test_linha_de_safra_repetida_reprova_o_arquivo():
    linha = "2026/27;UNICA;TO;SOJA;4744;003;3º LEV;10;30;3"
    r = conab.atualizar(cliente(arquivos(**{"LevantamentoGraos.txt": [SAFRA, linha, linha]})))
    assert r["safras"] == "falhou" and r["custos"] == "nova versão"


def test_sugestao_so_com_preco_por_quilo_e_com_credito():
    linhas = [REGIAO, regiao(), regiao("8629", valor="150.0", kg="9,00")]
    conab.atualizar(cliente(arquivos(**{"PrecosMensalRegiaoImediata.txt": linhas})))
    d = conab.consultar(PORTO, HOJE)
    assert produto(d, "feijao")["por_kg"] is None and produto(d, "feijao", "sugestoes") is None
    assert all(p["praca"] and p["data"] and p["unidade"] and p["por_kg"] > 0 for p in d["sugestoes"])
    assert "CC BY-ND 3.0" in d["aviso"] and "uso interno" in d["aviso"]
    assert "Conab" in d["credito"] and all(f["url"] and f["data_base"] and f["sha256"] for f in d["fontes"])


def test_todo_municipio_tem_regiao_imediata():
    assert set(conab._MUNICIPIOS) == set(conab._REGIOES) and len(conab._REGIOES) == 139
