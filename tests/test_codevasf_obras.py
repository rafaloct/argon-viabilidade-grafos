"""Obras ligadas à CODEVASF (Obrasgov.br). Dados sintéticos; nenhuma ida à rede."""

import json
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from src import api, copia_local, codevasf_obras as K

CVF = "COMPANHIA DE DESENVOLVIMENTO DOS VALES DO SÃO FRANCISCO E DO PARNAÍBA"
NOMES = ["Palmas", "Ananás", "Wanderlândia", "Porto Nacional", "Peixe", "Santa Maria do Tocantins", "Tabocão"]
CODIGOS = dict(enumerate(NOMES, start=1))


def projeto(i="1.17-00", nome="Obra sintética", desc="", executa=False, **extra):
    return {
        "id_projeto_investimento": i, "desc_nome": nome, "desc_projeto": desc,
        "situacao": "Cadastrada", "organizacao_resp": CVF if executa else "PREFEITURA SINTÉTICA",
        "executores": [], "repassadores": [] if executa else [{"organizacao_repassador": CVF}],
        "eixos_tipos": [], "investimentos_previstos": [{"vl_investimento_previsto": 1000.0}],
        "dt_cadastro": "2026-01-02", "dt_final_prevista": None, **extra,
    }


def ponto(codigo):
    return {"cod_ibge": codigo, "sg_uf": "TO", "no_municipio": "ignorado"}


@pytest.fixture(autouse=True)
def isolado(monkeypatch, tmp_path):
    monkeypatch.setenv("CODEVASF_OBRAS_CACHE_PATH", str(tmp_path / "obras.json"))
    monkeypatch.delenv("CODEVASF_OBRAS_ATIVA", raising=False)
    monkeypatch.setattr(K.copia, "falhou_em", None)
    monkeypatch.setattr(K.copia, "coletando", False)
    monkeypatch.setattr(K, "_transporte", httpx.MockTransport(
        lambda r: (_ for _ in ()).throw(AssertionError(f"rede proibida: {r.url}"))))


def test_desligada_por_padrao_e_sem_rede(monkeypatch):
    monkeypatch.setattr(K.copia, "disparar", lambda: pytest.fail("não pode coletar desligada"))
    assert TestClient(api.app).get("/territorial/codevasf").json() == {"ativa": False}


@pytest.mark.parametrize("nome,desc,pontos,esperado", [
    ("Rua no município de Ananás-TO", "Setor em Wanderlândia", [3], ("divergente", [])),
    ("Ponte em Porto Nacional", "", [4], ("citado", ["Porto Nacional"])),
    ("Ruas de Santa Maria do Tocantins", "", [], ("citado", ["Santa Maria do Tocantins"])),
    ("Poços no estado do Tocantins", "", [1], ("amplo", [])),
    ("Tanques para criar peixe", "", [1], ("ponto", ["Palmas"])),
    ("Vias no município de Peixe", "", [5], ("citado", ["Peixe"])),
    ("Vias do setor novo", "", [], ("sem_local", [])),
])
def test_local_so_entra_no_mapa_quando_a_fonte_nao_se_contradiz(nome, desc, pontos, esperado):
    o = K.montar_obra(projeto(nome=nome, desc=desc), [ponto(c) for c in pontos], [], [], CODIGOS)
    assert (o["local"], o["municipios"]) == esperado


def test_obra_da_propria_codevasf_com_ponto_na_sede_nao_vira_obra_de_palmas():
    o = K.montar_obra(projeto(nome="Qualificação viária", executa=True), [ponto(1)], [], [], CODIGOS)
    assert (o["papel"], o["local"], o["municipios"]) == ("executa", "amplo", [])


def test_tipo_vem_do_nome_depois_da_descricao():
    assert K.classificar_tipos(projeto(nome="Instalação de poços e cisternas")) == ["Poços", "Cisternas"]
    assert K.classificar_tipos(projeto(nome="Etapa 1", desc="Recapeamento de vias")) == ["Pavimentação"]
    assert K.classificar_tipos(projeto(nome="Etapa 1")) == ["Outras"]


def test_valor_simbolico_e_pago_zerado_viram_ausencia():
    p = projeto(investimentos_previstos=[{"vl_investimento_previsto": 0.01}])
    e = {"ug_emitente": 1, "nr_empenho": "A", "valor_empenho": 500.0, "pago": 0.0, "rppago": None}
    o = K.montar_obra(p, [], [], [e, dict(e)], CODIGOS)
    assert (o["previsto"], o["empenhado"], o["pago"]) == (None, 500.0, None)


def test_execucao_fisica_usa_a_medida_mais_nova_e_aceita_zero():
    ex = [{"percentual_execucao_fisica": 0.0, "dt_atualizacao_execucao": "2026-05-01"},
          {"percentual_execucao_fisica": 40.0, "dt_atualizacao_execucao": "2026-01-01"}]
    o = K.montar_obra(projeto(), [], ex, [], CODIGOS)
    assert (o["execucao_fisica"], o["execucao_em"]) == (0.0, "2026-05-01")


def fonte(projetos, total=None):
    def responder(req):
        rec = req.url.path.rsplit("/", 1)[-1]
        if rec == "data-atualizacao":
            return httpx.Response(200, json={"data_ultima_atualizacao": "2026-12-01T00:00:00"})
        if rec == "projeto-investimento":
            assert req.url.params["uf_principal"] == "TO"
            pag = int(req.url.params["pagina"])
            return httpx.Response(200, json={"data": projetos[pag - 1:pag], "total_pages": len(projetos),
                                             "total_items": total or len(projetos)})
        return httpx.Response(200, json={"data": [], "total_pages": 0, "total_items": 0})
    return httpx.MockTransport(responder)


def test_coleta_le_todas_as_paginas_filtra_e_guarda(monkeypatch):
    alheio = projeto("9.17-00", repassadores=[])
    monkeypatch.setattr(K, "_transporte", fonte([projeto("1.17-00"), alheio, projeto("2.17-00")]))
    assert K.copia.atualizar() is True
    monkeypatch.setenv("CODEVASF_OBRAS_ATIVA", "true")
    r = TestClient(api.app).get("/territorial/codevasf").json()
    assert [o["id"] for o in r["obras"]] == ["1.17-00", "2.17-00"]
    assert (r["situacao"], r["data_base"], r["desatualizada"]) == ("pronta", "2026-12-01", False)
    assert r["fonte"]["licenca"] == "ODbL 1.0" and set(r["definicoes"]) >= {"registrada", "executada", "paga"}


def test_lista_pela_metade_nao_e_guardada_e_segura_nova_tentativa(monkeypatch):
    monkeypatch.setattr(K, "_transporte", fonte([projeto()], total=7))
    assert K.copia.atualizar() is False and K.copia.ler() is None
    monkeypatch.setenv("CODEVASF_OBRAS_ATIVA", "true")
    monkeypatch.setattr(copia_local.threading, "Thread", lambda **k: pytest.fail("tentou de novo cedo demais"))
    r = K.consultar()
    assert (r["situacao"], r["obras"]) == ("indisponivel", [])


def test_copia_vencida_continua_na_tela_com_aviso(monkeypatch):
    velha = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    K.copia.gravar({"versao": K.VERSAO_CACHE, "data_base": "2026-01-01", "coletado_em": velha, "obras": [{"id": "x"}]})
    monkeypatch.setattr(K, "_transporte", httpx.MockTransport(lambda r: httpx.Response(503)))
    monkeypatch.setenv("CODEVASF_OBRAS_ATIVA", "true")
    r = K.consultar()
    assert r["desatualizada"] and r["obras"] == [{"id": "x"}]
    for _ in range(100):
        if not K.copia.coletando:
            break
        time.sleep(0.02)
    assert K.copia.ler()["data_base"] == "2026-01-01"


def test_copia_guardada_nao_leva_fornecedor(monkeypatch):
    monkeypatch.setattr(K, "_transporte", fonte([projeto()]))
    K.copia.atualizar()
    texto = json.dumps(K.copia.ler())
    assert "credor" not in texto and "cnpj" not in texto


def test_tela_reusa_camada_lista_e_painel_sem_aba_nova():
    html = open("src/static_index.html", encoding="utf-8").read()
    assert 'data-layer="codevasf" id="camadaCodevasf" aria-pressed="false" hidden' in html
    assert '<details id="codevasfLista" class="lista-autores" hidden>' in html
    assert html.count("data-kpi=") == 6
    assert "${rawHtml(_codevasfNaFicha(nome))}" in html
