"""Número com o nome da CONAB só pode vir do arquivo oficial ou de documento dela aberto e conferido.

Dados sintéticos; nenhum teste usa a rede.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import conab_referencias as conab
from src import cost_reference, precos_base_to, presets_to
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

RAIZ = Path(__file__).resolve().parents[1]
DOCUMENTO_OFICIAL = re.compile(r"^https://www\.gov\.br/conab/.+_(outubro|novembro)_2025(-1)?\.pdf$")
CLIENTE = TestClient(app)


def preco(grupo, produto, valor, unidade, por_kg, abrangencia):
    return {"id": "1", "grupo": grupo, "produto": produto, "valor": valor, "unidade": unidade, "por_kg": por_kg,
            "praca": "Média do Tocantins" if abrangencia == "estado" else "Região de Teste",
            "abrangencia": abrangencia, "data": "2026-11", "aviso": ""}


@pytest.fixture
def ligada(monkeypatch):
    precos = [preco("soja", "Soja em grão", 120.0, "saca de 60 kg", 2.0, "regiao"),
              preco("boi", "Boi gordo", 25.0, "quilo", 25.0, "estado"),
              preco("leite", "Leite de vaca in natura", 2.4, "litro", 2.33, "regiao")]
    fontes = [{"id": i, "url": f"https://exemplo.invalid/{i}.txt", "baixado_em": "2026-12-26T00:00:00+00:00",
               "sha256": "a" * 64, "vencida": False} for i in ("precos_regiao", "precos_uf")]
    pedidos = []
    monkeypatch.setattr(conab, "consultar", lambda codigo, hoje=None: pedidos.append(codigo) or {
        "ativa": True, "precos": precos, "fontes": fontes})
    return pedidos


def test_desligada_nao_sobra_nenhum_valor_da_conab(monkeypatch):
    monkeypatch.delenv("CONAB_REFERENCIAS_ATIVA", raising=False)
    assert cost_reference.referencias_conab() == []
    assert not [r for r in cost_reference.COST_REFERENCE_SNAPSHOT if "CONAB" in f"{r['fonte']} {r['orgao']} {r['indicador']}".upper()]
    assert CLIENTE.get("/costs/references?fonte=CONAB").json()["total"] == 0
    queijo = next(p for p in CLIENTE.get("/presets/to").json()["presets"] if p["id"] == "queijo_coalho")
    leite = next(f for f in queijo["fontes"] if "leite, R$" in f["titulo"])
    assert leite == {"titulo": "Preço do leite, R$ 2,10 por litro: premissa do modelo, sem fonte oficial ligada",
                     "orgao": "", "url": ""}


def test_ligada_o_caso_recebe_valor_com_praca_mes_unidade_e_arquivo(ligada):
    refs = {r["caso_base"]: r for r in CLIENTE.get("/costs/references?fonte=CONAB").json()["references"]}
    soja, boi = refs["caso_2_beneficiamento_graos"], refs["caso_1_frigorifico_charque"]
    assert (soja["valor"], soja["unidade"], soja["periodo"], soja["municipio_ibge"]) == (120.0, "R$/saca de 60 kg", "2026-11", "1718204")
    assert soja["metadata"]["praca"] == "Região de Teste" and len(soja["metadata"]["arquivo_sha256"]) == 64
    assert soja["url"].endswith("precos_regiao.txt") and boi["url"].endswith("precos_uf.txt")
    assert boi["municipio_ibge"] == "17", "média do estado não pode parecer cotação de Palmas"


def test_ligada_o_modelo_cita_o_preco_do_mes_e_nao_muda_a_conta(ligada):
    queijo = next(p for p in CLIENTE.get("/presets/to").json()["presets"] if p["id"] == "queijo_coalho")
    assert {"titulo": "Leite de vaca in natura ao produtor: R$ 2,40 por litro, Região de Teste, 11/2026. "
                      "O modelo usa R$ 2,10 por litro", "orgao": "Conab", "url": conab.PORTAL} in queijo["fontes"]
    assert queijo["inputs"]["preco_materia_prima_kg"] == 2.10
    assert "1702109" in ligada


def test_cadastro_recusa_valor_solto_da_conab():
    corpo = {"custom_records": [{"fonte": "CONAB", "orgao": "CONAB", "tabela": "X", "municipio_ibge": "1721000",
                                 "periodo": "2025-12", "valor": 1.0, "url": "https://exemplo.invalid"}]}
    r = CLIENTE.post("/costs/ingest", json=corpo)
    assert r.status_code == 422 and "arquivo oficial" in r.text


def test_toda_fonte_com_nome_da_conab_aponta_para_documento_dela():
    citadas = [f for p in presets_to.PRESETS_TO for f in p["fontes"]] + [e["fonte"] for e in precos_base_to.PRECOS_BASE_TO]
    da_conab = [f for f in citadas if "conab" in f.get("orgao", "").lower()]
    assert len(da_conab) == 3
    for f in da_conab:
        assert DOCUMENTO_OFICIAL.match(f["url"]), f
        assert re.search(r"(out|nov)/2025", f["titulo"])
    html = (RAIZ / "src" / "static_index.html").read_text(encoding="utf-8")
    assert not re.search(r"orgao: '[^']*CONAB", html)


def test_numeros_da_mandioca_sao_os_do_documento():
    por_id = {e["id"]: e for e in precos_base_to.PRECOS_BASE_TO}
    raiz, farinha = por_id["mandioca_raiz_kg"], por_id["farinha_mandioca_saca_50kg"]
    assert (raiz["faixa_min_rs"], raiz["mediana_rs"], raiz["faixa_max_rs"]) == (0.49, 0.53, 0.93)
    assert (farinha["faixa_min_rs"], farinha["faixa_max_rs"]) == (124.12, 345.83)
    assert farinha["mediana_rs"] == pytest.approx((124.38 + 167.97) / 2, abs=0.01)


def test_racao_do_caso_4_fica_marcada_como_premissa_e_a_conta_nao_muda():
    caso = cost_reference.get_calibrated_base_cases()["caso_4_piscicultura_tambaqui"]
    premissa = caso["premissas_sem_fonte"][0]
    assert caso["inputs_mvps_calibrados"][premissa["campo"]] == premissa["valor"] == 3.75
    assert FinancialViabilityDAG(MinimumViableProjectInputs(**caso["inputs_mvps_calibrados"])).evaluate()


def test_aviso_troca_quando_a_consulta_for_enviada():
    assert conab.CONSULTA_ENVIADA is None, "só o responsável informa data e protocolo"
    antes, depois = conab.aviso_uso(), conab.aviso_uso(("01/01/2027", "000"))
    assert antes.endswith("Falta consultar a Conab sobre estes arquivos.")
    assert depois.endswith("Consulta enviada à Conab em 01/01/2027 (protocolo 000), aguardando resposta.")
    for aviso in (antes, depois):
        assert "uso interno, sem venda nem redistribuição" in aviso
