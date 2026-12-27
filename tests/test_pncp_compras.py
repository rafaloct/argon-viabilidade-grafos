"""Compras públicas abertas (PNCP). Dados sintéticos; nenhuma ida à rede."""

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, copia_local, pncp_compras as P

CODIGOS = {"1721000": "Palmas"}


def daqui(horas):
    return (P._agora() + timedelta(hours=horas)).isoformat(timespec="seconds")


def compra(n=1, **extra):
    return {
        "numeroControlePNCP": f"00000000000000-1-{n:06d}/2026", "sequencialCompra": n, "anoCompra": 2026,
        "numeroCompra": str(n), "situacaoCompraId": 1, "modalidadeNome": "Pregão - Eletrônico",
        "orgaoEntidade": {"cnpj": "00000000000000", "razaoSocial": "ÓRGÃO SINTÉTICO"},
        "unidadeOrgao": {"codigoIbge": "1721000", "nomeUnidade": "Unidade sintética"},
        "objetoCompra": "[PORTAL X] - Compra  sintética", "valorTotalEstimado": 1000.0,
        "dataAberturaProposta": daqui(-1), "dataEncerramentoProposta": daqui(48), "usuarioNome": "x", **extra,
    }


def fonte(compras, total=None, pedidos=None):
    def responder(req):
        if pedidos is not None:
            pedidos.append(dict(req.url.params))
        i = int(req.url.params["pagina"]) - 1
        t = int(req.url.params["tamanhoPagina"])
        return httpx.Response(200, json={"data": compras[i * t:(i + 1) * t], "totalPaginas": max(1, -(-len(compras) // t)),
                                         "totalRegistros": total or len(compras)})
    return httpx.MockTransport(responder)


@pytest.fixture(autouse=True)
def isolado(monkeypatch, tmp_path):
    monkeypatch.setenv("PNCP_COMPRAS_CACHE_PATH", str(tmp_path / "compras.json"))
    monkeypatch.delenv("PNCP_COMPRAS_ATIVA", raising=False)
    monkeypatch.setattr(P.copia, "falhou_em", None)
    monkeypatch.setattr(P.copia, "coletando", False)
    monkeypatch.setattr(P, "_transporte", httpx.MockTransport(
        lambda r: (_ for _ in ()).throw(AssertionError(f"rede proibida: {r.url}"))))


def ligar(monkeypatch):
    monkeypatch.setenv("PNCP_COMPRAS_ATIVA", "true")
    return TestClient(api.app).get("/territorial/compras-abertas").json()


def test_desligada_por_padrao_e_sem_rede(monkeypatch):
    monkeypatch.setattr(P.copia, "disparar", lambda: pytest.fail("não pode coletar desligada"))
    assert TestClient(api.app).get("/territorial/compras-abertas").json() == {"ativa": False}


def test_coleta_le_todas_as_paginas_so_do_tocantins(monkeypatch):
    pedidos = []
    monkeypatch.setattr(P, "_transporte", fonte([compra(n) for n in range(1, 121)], pedidos=pedidos))
    assert P.copia.atualizar() is True
    assert [p["pagina"] for p in pedidos] == ["1", "2", "3"] and {p["uf"] for p in pedidos} == {"TO"}
    r = ligar(monkeypatch)
    assert (r["situacao"], len(r["compras"]), r["desatualizada"]) == ("pronta", 120, False)


def test_resposta_204_na_primeira_pagina_e_lista_vazia(monkeypatch):
    monkeypatch.setattr(P, "_transporte", httpx.MockTransport(lambda r: httpx.Response(204)))
    assert P.copia.atualizar() is True
    r = ligar(monkeypatch)
    assert (r["situacao"], r["compras"]) == ("pronta", [])


def test_resposta_204_no_meio_mantem_a_copia_anterior(monkeypatch):
    monkeypatch.setattr(P, "_transporte", fonte([compra(1)]))
    assert P.copia.atualizar() is True
    completa = fonte([compra(n) for n in range(1, 121)])
    monkeypatch.setattr(P, "_transporte", httpx.MockTransport(
        lambda r: httpx.Response(204) if r.url.params["pagina"] == "2" else completa.handler(r)))
    assert P.copia.atualizar() is False
    assert [c["id"] for c in ligar(monkeypatch)["compras"]] == [compra(1)["numeroControlePNCP"]]


def test_compra_repetida_entre_paginas_entra_uma_vez(monkeypatch):
    lista = [compra(n) for n in range(1, 120)] + [compra(1)]
    monkeypatch.setattr(P, "_transporte", fonte(lista))
    assert P.copia.atualizar() is True
    assert len(ligar(monkeypatch)["compras"]) == 119


@pytest.mark.parametrize("situacao", [2, 3, 4])
def test_revogada_anulada_e_suspensa_ficam_fora(situacao):
    assert P.montar_compra(compra(situacaoCompraId=situacao), CODIGOS) is None


def test_municipio_vem_do_codigo_ibge_e_fora_do_estado_nao_entra():
    assert P.montar_compra(compra(), CODIGOS)["municipio"] == "Palmas"
    assert P.montar_compra(compra(unidadeOrgao={"codigoIbge": "5208707"}), CODIGOS) is None


@pytest.mark.parametrize("valor,estimado,conferir", [
    (0, None, False), (None, None, False), (0.01, None, False), (1000.0, 1000.0, False), (26.9e9, 26.9e9, True)])
def test_valor_zerado_vira_ausencia_e_valor_absurdo_pede_conferencia(valor, estimado, conferir):
    c = P.montar_compra(compra(valorTotalEstimado=valor), CODIGOS)
    assert (c["valor_estimado"], c["valor_a_conferir"]) == (estimado, conferir)


def test_objeto_limpo_sem_cpf_e_sem_usuario():
    c = P.montar_compra(compra(objetoCompra="[PORTAL X] - Leiloeiro 000.000.000-00  oficial"), CODIGOS)
    assert c["objeto"] == "Leiloeiro [documento omitido] oficial"
    assert "usuarioNome" not in json.dumps(c)


@pytest.mark.parametrize("numero,esperado", [("7", "7/2026"), ("PE/2026.042-SEMEG", "PE/2026.042-SEMEG")])
def test_numero_nao_repete_o_ano(numero, esperado):
    assert P.montar_compra(compra(numeroCompra=numero), CODIGOS)["numero"] == esperado


@pytest.mark.parametrize("modalidade,tipo", [
    ("Pregão - Eletrônico", "Licitação"), ("Concorrência - Eletrônica", "Licitação"),
    ("Credenciamento", "Credenciamento"), ("Pré-qualificação", "Credenciamento"), ("Dispensa", "Dispensa")])
def test_tipo_pela_modalidade(modalidade, tipo):
    assert P.montar_compra(compra(modalidadeNome=modalidade), CODIGOS)["tipo"] == tipo


def test_prazo_encerrado_sai_da_resposta_mesmo_com_copia_nova(monkeypatch):
    monkeypatch.setattr(P, "_transporte", fonte([compra(1, dataEncerramentoProposta=daqui(-1)), compra(2)]))
    P.copia.atualizar()
    assert [c["numero"] for c in ligar(monkeypatch)["compras"]] == ["2/2026"]


@pytest.mark.parametrize("ruim", [
    lambda: fonte([compra()], total=50),
    lambda: fonte([compra(dataEncerramentoProposta="sem data")]),
    lambda: httpx.MockTransport(lambda r: httpx.Response(503)),
])
def test_coleta_ruim_nao_e_guardada_e_segura_nova_tentativa(monkeypatch, ruim):
    monkeypatch.setattr(P, "_transporte", ruim())
    assert P.copia.atualizar() is False and P.copia.ler() is None
    monkeypatch.setattr(copia_local.threading, "Thread", lambda **k: pytest.fail("tentou de novo cedo demais"))
    r = ligar(monkeypatch)
    assert (r["situacao"], r["compras"]) == ("indisponivel", [])


@pytest.mark.parametrize("horas,mostra", [(7, True), (80, False)])
def test_copia_vencida_avisa_e_muito_velha_nao_aparece(monkeypatch, horas, mostra):
    monkeypatch.setattr(P.copia, "disparar", lambda: None)
    P.copia.gravar({"versao": 1, "coletado_em": (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat(),
                    "compras": [P.montar_compra(compra(), CODIGOS)]})
    r = ligar(monkeypatch)
    assert (bool(r["compras"]), r["desatualizada"]) == (mostra, mostra)


def test_tela_reusa_o_radar_e_a_ficha_sem_aba_nova():
    html = open("src/static_index.html", encoding="utf-8").read()
    assert '<details id="comprasLista" class="lista-autores" hidden>' in html
    assert "${rawHtml(_comprasNaFicha(nome))}" in html
    assert html.count("data-kpi=") == 6 and html.count('onclick="setTerritorialSubView(') == 2
